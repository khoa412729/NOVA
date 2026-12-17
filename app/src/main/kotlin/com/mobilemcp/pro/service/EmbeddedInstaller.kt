package com.mobilemcp.pro.service
import android.content.Context
import android.content.pm.PackageManager
import android.os.ParcelFileDescriptor
import com.google.gson.JsonObject
import java.io.File

/** Package session installer using the embedded Binder process transport. */
internal object EmbeddedInstaller {
    private val lock=Any()
    private fun pm(c:Context,args:List<String>,file:File?=null):Pair<Int,String> {
        return EmbeddedShell.spawn(c,listOf("/system/bin/pm")+args).use { process ->
            val output=java.util.concurrent.FutureTask<String>{
                ParcelFileDescriptor.AutoCloseInputStream(process.stdout).bufferedReader().use{it.readText()}
            }
            Thread(output,"embedded-pm-output").start()
            try {
                ParcelFileDescriptor.AutoCloseOutputStream(process.stdin).use{out->file?.inputStream()?.use{it.copyTo(out)}}
                process.waitFor() to output.get()
            }finally{
                if(process.status().getBoolean("alive"))process.terminate()
            }
        }
    }
    private fun installSession(c:Context,files:List<File>):JsonObject {
        val result=JsonObject().apply{
            addProperty("transport","embedded_shell_binder")
        }
        var id:Int?=null
        try {
            val user=android.os.Process.myUid()/100000
            val create=pm(c,listOf("install-create","-r","--user",user.toString(),"-S",files.sumOf{it.length()}.toString()))
            check(create.first==0){create.second}
            id=Regex("\\[(\\d+)\\]").find(create.second)?.groupValues?.get(1)?.toInt()?:error("Missing package session ID: "+create.second)
            result.addProperty("session_id",id)
            for((i,f) in files.withIndex()){
                val name=if(i==0)"base.apk" else "split_${i}.apk"
                val write=pm(c,listOf("install-write","-S",f.length().toString(),id.toString(),name,"-"),f)
                check(write.first==0){write.second}
            }
            val commit=pm(c,listOf("install-commit",id.toString()))
            result.addProperty("message",commit.second.trim())
            result.addProperty("exit_code",commit.first)
            val success=commit.first==0 && commit.second.contains("Success")
            result.addProperty("install_state",if(success)"SUCCESS" else "FAILED")
            if(!success)try{pm(c,listOf("install-abandon",id.toString()))}catch(_:Exception){}
        } catch(e:Exception) {
            id?.let{try{pm(c,listOf("install-abandon",it.toString()))}catch(_:Exception){}}
            result.addProperty("install_state","FAILED")
            result.addProperty("message",(e.cause?:e).let{it.message?:it.javaClass.simpleName})
        }
        return result
    }

    fun install(c:Context,files:List<File>,pkg:String):JsonObject=synchronized(lock){
        require(files.isNotEmpty())
        val archive=c.packageManager.getPackageArchiveInfo(files.first().absolutePath,0)?:error("Invalid base APK")
        require(archive.packageName==pkg){"APK package mismatch"}
        val r=installSession(c,files)
        val actual=try{c.packageManager.getPackageInfo(pkg,0).longVersionCode}catch(_:PackageManager.NameNotFoundException){null}
        r.addProperty("backend","embedded")
        r.addProperty("package",pkg)
        r.addProperty("version_code",archive.longVersionCode)
        r.addProperty("observed_version_code",actual)
        r.addProperty("apk_count",files.size)
        r.addProperty("outcome_verified",r.get("install_state").asString=="SUCCESS" && actual==archive.longVersionCode)
        com.mobilemcp.pro.NativePackageInstall.recordBackend(c,r)
        r
    }
}
