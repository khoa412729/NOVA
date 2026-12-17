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

@android.annotation.TargetApi(33)
internal data class InputBinding(
    val generation:Long,
    val connection:android.accessibilityservice.InputMethod.AccessibilityInputConnection,
    val imeOptions:Int,
    val actionId:Int
)
@android.annotation.TargetApi(33)
internal fun AccessibilityRuntime.inputBinding(expected:String):InputBinding? {
    // Lifecycle callbacks are delivered on the service main looper. Read
    // the binding there; do potentially blocking IPC only on the worker.
    val task=java.util.concurrent.FutureTask<InputBinding?> {
        if (!attached) return@FutureTask null
        val im=service.inputMethod ?: return@FutureTask null
        val info=im.currentInputEditorInfo ?: return@FutureTask null
        if(!im.currentInputStarted || info.packageName!=expected)return@FutureTask null
        val kind=info.inputType and android.text.InputType.TYPE_MASK_CLASS
        val variation=info.inputType and android.text.InputType.TYPE_MASK_VARIATION
        if(kind!=android.text.InputType.TYPE_CLASS_TEXT ||
            variation in setOf(android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD,
                android.text.InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD,
                android.text.InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD))return@FutureTask null
        val ic=im.currentInputConnection ?: return@FutureTask null
        InputBinding(inputGeneration.get(),ic,info.imeOptions,info.actionId)
    }
    if(android.os.Looper.myLooper()==mainLooper)task.run() else mainExecutor.execute(task)
    return try{task.get(1200,TimeUnit.MILLISECONDS)}catch(e:Exception){task.cancel(false);null}
}

@android.annotation.TargetApi(33)
internal fun AccessibilityRuntime.nativeStateMatches(s:android.view.inputmethod.SurroundingText,original:String,start:Int,end:Int):Boolean =
    s.offset==0 && s.text.toString()==original && s.selectionStart==start && s.selectionEnd==end

@android.annotation.TargetApi(33)
internal fun AccessibilityRuntime.awaitVerifiedBinding(expected:String,original:String,start:Int,end:Int,
                                 stillValid:()->Boolean):Pair<InputBinding?,String> {
    // Reacquire the binding on every read-only attempt. Only the private
    // fixture may request a restart; no third-party editor is touched.
    val recovered=false
    val restartGeneration:Long?=null
    var sawMismatch=false
    var sawBinding=false
    val deadline=android.os.SystemClock.elapsedRealtime()+4800
    for(attempt in 0..5){
        if(android.os.SystemClock.elapsedRealtime()>deadline || !stillValid())break
        val binding=inputBinding(expected)
        if(binding!=null){
            sawBinding=true
            if(restartGeneration==null || binding.generation!=restartGeneration){
                val read=binding.connection.getSurroundingText(maxOf(2048,start),maxOf(2048,original.length-end),0)
                if(read==null)nativeNullReads.incrementAndGet()
                else if(!nativeStateMatches(read,original,start,end)){
                    nativeMismatchReads.incrementAndGet();sawMismatch=true
                }else if(inputGeneration.get()==binding.generation && stillValid()){
                    if(recovered || attempt>0)nativeRecovered.incrementAndGet()
                    return Pair(binding,"VERIFIED")
                }
            }
        }
        if(attempt<5)awaitInputSignal(inputGeneration.get(),if(restartGeneration!=null)360 else 180)
    }
    nativePreflightFailures.incrementAndGet()
    return Pair(null,when{
        sawMismatch->"Native input and Accessibility disagree; no dispatch"
        !sawBinding->"Input connection unavailable; no dispatch"
        else->"Native input readback unavailable; no dispatch"
    })
}
