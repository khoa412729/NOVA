package com.mobilemcp.pro.service

import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.security.MessageDigest
import java.nio.file.Files

internal object BridgeStreams {
    fun copy(input:InputStream, output:OutputStream?=null):String {
        val digest=MessageDigest.getInstance("SHA-256")
        val buffer=ByteArray(65536)
        while(true) {
            RequestDeadline.checkTime()
            val n=input.read(buffer)
            RequestDeadline.checkTime()
            if(n<0) break
            digest.update(buffer,0,n)
            output?.write(buffer,0,n)
        }
        return digest.digest().joinToString(""){"%02x".format(it.toInt() and 255)}
    }

    fun hash(file:File)=file.inputStream().use { copy(it) }

    data class Part(val file:File,val digest:String,val reused:Boolean)

    fun part(input:InputStream,root:File,name:String?,expectedSize:Long):Part {
        val temp=File.createTempFile("unpack-", ".part",root.parentFile)
        try {
            val digest=temp.outputStream().use { copy(input,it) }
            require(expectedSize<0 || temp.length()==expectedSize){"Incomplete archive entry"}
            val target=File(root,name?:"install-$digest.apk")
            if(target.exists()){
                require(target.isFile && target.length()==temp.length() && hash(target)==digest){"Output content differs"}
                return Part(target,digest,true)
            }
            RequestDeadline.checkTime()
            Files.move(temp.toPath(),target.toPath())
            return Part(target,digest,false)
        } finally {temp.delete()}
    }
}
