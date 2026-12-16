package com.mobilemcp.pro.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Path
import android.os.Build
import android.util.Base64
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.google.gson.Gson
import com.google.gson.JsonObject
import com.mobilemcp.pro.model.CommandRequest
import com.mobilemcp.pro.model.CommandResponse
import com.mobilemcp.pro.model.UINode
import com.mobilemcp.pro.server.WebSocketCommandServer
import kotlinx.coroutines.*
import java.io.ByteArrayOutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

import android.accessibilityservice.AccessibilityService.*
import android.content.ContextWrapper

@android.annotation.TargetApi(34)
internal fun AccessibilityRuntime.captureAppWindow(window:Int,pkg:String,id:String?,expectedGeometry:String,display:Int=0):CommandResponse {
    val latch=CountDownLatch(1)
    val lock=Any()
    var expired=false
    var result:Bitmap?=null
    var failure=-1
    RequestDeadline.checkTime()
    service.takeScreenshotOfWindow(window,mainExecutor,object:TakeScreenshotCallback{
        override fun onSuccess(s:ScreenshotResult){
            var copy:Bitmap?=null
            try{
                val b=Bitmap.wrapHardwareBuffer(s.hardwareBuffer,s.colorSpace)
                copy=b?.copy(Bitmap.Config.ARGB_8888,false);b?.recycle()
            }finally{
                s.hardwareBuffer.close()
                synchronized(lock){if(expired)copy?.recycle() else result=copy}
                latch.countDown()
            }
        }
        override fun onFailure(errorCode:Int){synchronized(lock){failure=errorCode};latch.countDown()}
    })
    if(!latch.await(RequestDeadline.remaining(5000),TimeUnit.MILLISECONDS)){
        synchronized(lock){expired=true;result?.recycle();result=null}
        return CommandResponse.error(id,"Screenshot timeout")
    }
    val b=synchronized(lock){result} ?: return CommandResponse.error(id,"Window screenshot unavailable (code "+failure+")")
    try{
        val current=currentGeometry(pkg,display) ?: return CommandResponse.error(id,"App changed")
        if (current.rootWindowId != window || !current.validFor(display))
            return CommandResponse.error(id,"Window geometry changed; observe again")
        val geo=current.json(gson)
        if(geo.toString()!=expectedGeometry)return CommandResponse.error(id,"Window geometry changed; observe again")
        val out=ByteArrayOutputStream()
        for(quality in listOf(65,55,45,35,25,15)) {
            RequestDeadline.checkTime()
            out.reset()
            if(!b.compress(Bitmap.CompressFormat.JPEG,quality,out))return CommandResponse.error(id,"Screenshot encoding failed")
            if(out.size()<=1400000)break
        }
        if(out.size()>1400000)return CommandResponse.error(id,"Screenshot too large")
        return CommandResponse.success(id,JsonObject().apply{
            addProperty("image",Base64.encodeToString(out.toByteArray(),Base64.NO_WRAP))
            addProperty("width",b.width);addProperty("height",b.height);addProperty("format","jpeg")
            add("geometry",geo)
            // Android's window capture is mapped only when its dimensions agree with the actual bounds.
            val wb=geo.getAsJsonArray("window_bounds")
            val mapped=wb!=null && b.width==wb[2].asInt-wb[0].asInt && b.height==wb[3].asInt-wb[1].asInt
            addProperty("coordinate_mapping_verified",mapped)
            if(mapped)add("image_bounds_screen",wb)

        })
    }finally{b.recycle()}
}
