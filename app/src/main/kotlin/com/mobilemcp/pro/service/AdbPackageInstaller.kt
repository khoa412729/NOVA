package com.mobilemcp.pro.service

import android.content.Context
import android.content.pm.PackageManager
import com.google.gson.JsonObject
import com.google.gson.JsonArray
import java.io.File
import java.io.DataInputStream
import java.io.OutputStream
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID
import io.github.muntashirakon.adb.AbsAdbConnectionManager

internal object AdbPackageInstaller {
    private data class ShellResult(val stdout:String,val stderr:String,val exit:Int){
        val message:String get()=listOf(stdout,stderr).filter{it.isNotBlank()}.joinToString("\n")
    }
    // Shell protocol v2 has an explicit EXIT frame: no dependence on legacy EOF.
    private fun shell(m:AbsAdbConnectionManager,command:String):ShellResult =
        m.openStream("shell,v2,raw:$command").use{stream->
            val input=DataInputStream(stream.openInputStream())
            val stdout=ByteArrayOutputStream()
            val stderr=ByteArrayOutputStream()
            val head=ByteArray(5)
            while(true){
                input.readFully(head)
                val id=head[0].toInt() and 255
                val size=ByteBuffer.wrap(head,1,4).order(ByteOrder.LITTLE_ENDIAN).int
                check(size>=0){"Invalid ADB shell packet length"}
                val data=ByteArray(size)
                input.readFully(data)
                when(id){
                    1->stdout.write(data)
                    2->stderr.write(data)
                    3->{
                        check(size==1){"Invalid ADB exit packet"}
                        return ShellResult(stdout.toString("UTF-8").trim(),stderr.toString("UTF-8").trim(),data[0].toInt() and 255)
                    }
                    else->error("Unexpected ADB shell packet: $id")
                }
            }
            @Suppress("UNREACHABLE_CODE")
            error("Missing exit frame")
        }
    // For the read-only identity probe, wait for an explicit success marker.
    // Keep the peer open until this reader closes so a fast exit cannot discard queued data.
    internal fun probeIdentity(m:AbsAdbConnectionManager):String {
        val marker="DP_"+UUID.randomUUID().toString()
        val command="id && echo $marker; read -t 2 reply"
        return m.openStream("shell,v2,raw:$command").use { stream ->
            val input=DataInputStream(stream.openInputStream())
            val stdout=ByteArrayOutputStream()
            while(true) {
                RequestDeadline.checkTime()
                val channel=input.readUnsignedByte()
                val size=Integer.reverseBytes(input.readInt())
                require(size>=0)
                val payload=ByteArray(size)
                input.readFully(payload)
                when(channel) {
                    1 -> {
                        stdout.write(payload)
                        val lines=stdout.toString("UTF-8").trimEnd().lines()
                        if(lines.last()==marker) return@use lines.dropLast(1).joinToString("\n")
                    }
                    2 -> error("Identity probe reported an error")
                    3 -> throw java.io.EOFException("Missing identity marker")
                    else -> error("Unexpected identity frame")
                }
            }
            @Suppress("UNREACHABLE_CODE")
            error("Missing identity")
        }
    }

    internal fun runShell(m:AbsAdbConnectionManager,command:String):String {
        val r=shell(m,command);check(r.exit==0){r.message};return r.stdout
    }
    private fun header(out:OutputStream,command:String,n:Int){
        out.write(command.toByteArray(Charsets.US_ASCII))
        out.write(ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(n).array())
    }
    private fun push(m:AbsAdbConnectionManager,file:File,path:String){
        m.openStream("sync:").use{stream->
            val out=stream.openOutputStream()
            val name="$path,33152".toByteArray(Charsets.UTF_8)
            header(out,"SEND",name.size);out.write(name)
            file.inputStream().use{input->
                val buffer=ByteArray(16384)
                while(true){RequestDeadline.checkTime();val n=input.read(buffer);if(n<0)break;header(out,"DATA",n);out.write(buffer,0,n)}
            }
            header(out,"DONE",(System.currentTimeMillis()/1000).toInt());out.flush()
            val input=DataInputStream(stream.openInputStream())
            val id=ByteArray(4);input.readFully(id)
            val len=ByteArray(4);input.readFully(len)
            val length=ByteBuffer.wrap(len).order(ByteOrder.LITTLE_ENDIAN).int
            if(String(id,Charsets.US_ASCII)!="OKAY"){
                val error=ByteArray(length);input.readFully(error);error("ADB sync: "+String(error))
            }
        }
    }
    fun install(c:Context,files:List<File>,pkg:String):JsonObject=WirelessAdb.withConnection(c){m->
        require(files.isNotEmpty())
        val apk=c.packageManager.getPackageArchiveInfo(files.first().absolutePath,0)?:error("Invalid APK")
        require(apk.packageName==pkg){"APK package mismatch"}
        fun observed()=try{c.packageManager.getPackageInfo(pkg,0).longVersionCode}catch(_:PackageManager.NameNotFoundException){null}
        val before=observed()
        fun updated()=try{c.packageManager.getPackageInfo(pkg,0).lastUpdateTime}catch(_:PackageManager.NameNotFoundException){null}
        val previousTime=updated()
        var commitSent=false
        val start=android.os.SystemClock.elapsedRealtime()
        val result=JsonObject().apply{
            addProperty("backend","adb");addProperty("transport","native_adb_sync_shell_v2")
            addProperty("package",pkg);addProperty("version_code",apk.longVersionCode)
            addProperty("previous_version_code",before)
            addProperty("apk_count",files.size);addProperty("outcome_verified",false)
        }
        var session:Int?=null
        var committed=false
        val paths=mutableListOf<String>()
        try{
            RequestDeadline.checkTime()
            val create=shell(m,"pm install-create -r --user "+(android.os.Process.myUid()/100000)+" -S "+files.sumOf{it.length()})
            check(create.exit==0){create.message}
            session=Regex("\\[(\\d+)\\]").find(create.stdout)?.groupValues?.get(1)?.toInt()?:error(create.message)
            result.addProperty("session_id",session)
            for((i,f) in files.withIndex()){
                val path="/data/local/tmp/poco-install-"+UUID.randomUUID()+".apk"
                paths.add(path);push(m,f,path)
                val name=if(i==0)"base.apk" else "split_${i}.apk"
                RequestDeadline.checkTime()
                val write=shell(m,"pm install-write -S ${f.length()} $session $name $path")
                check(write.exit==0 && write.stdout.startsWith("Success")){write.message}
                // PackageInstaller owns its copy now. Self-update may kill this
                // process during commit, before the normal finally cleanup.
                runCatching { if(shell(m,"rm -f $path").exit==0) paths.remove(path) }
            }
            RequestDeadline.checkTime()
            commitSent=true
            val commit=shell(m,"pm install-commit $session")
            result.addProperty("message",commit.message)
            result.addProperty("exit_code",commit.exit)
            committed=commit.exit==0 && commit.stdout.startsWith("Success")
            val actual=observed()
            result.addProperty("observed_version_code",actual)
            result.addProperty("install_state",if(committed)"SUCCESS" else "FAILED")
            result.addProperty("outcome_verified",committed && actual==apk.longVersionCode)
        }catch(e:Exception){
            result.addProperty("install_state","FAILED")
            result.addProperty("message",e.message?:e.javaClass.simpleName)
            val actual=observed()
            result.addProperty("observed_version_code",actual)
            if(commitSent)result.addProperty("install_state","UNKNOWN")
            if(confirmedReplacement(commitSent,before,actual,apk.longVersionCode,previousTime,updated())){
                committed=true
                result.addProperty("install_state","SUCCESS")
                result.addProperty("outcome_verified",true)
                result.addProperty("commit_response_lost",true)
            }
        }finally{
            result.addProperty("cleanup_complete",false)
            com.mobilemcp.pro.NativePackageInstall.recordBackend(c,result)
            val errors=JsonArray()
            if(!committed && (!commitSent || result.has("exit_code")))session?.let{
                try{val r=shell(m,"pm install-abandon $it");if(r.exit!=0)errors.add(r.message)}
                catch(e:Exception){errors.add(e.message?:e.javaClass.simpleName)}
            }
            for(path in paths){
                try{val r=shell(m,"rm -f $path");if(r.exit!=0)errors.add(r.message)}
                catch(e:Exception){errors.add(e.message?:e.javaClass.simpleName)}
            }
            result.addProperty("cleanup_complete",errors.size()==0)
            result.add("cleanup_errors",errors)
            result.addProperty("elapsed_ms",android.os.SystemClock.elapsedRealtime()-start)
            com.mobilemcp.pro.NativePackageInstall.recordBackend(c,result)
        }
        result
    }
}
