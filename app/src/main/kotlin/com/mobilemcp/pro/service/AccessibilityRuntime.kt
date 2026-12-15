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

internal const val ACCESSIBILITY_RUNTIME_TAG = "MobileAccessibility"

/** A per-service runtime. Android lifecycle remains owned by the framework service. */
internal class AccessibilityRuntime(val service: MobileAccessibilityService) : ContextWrapper(service) {
    internal val gson = Gson()
    internal val nativeEventClock = NativeJobEngine.clock
    internal val nativeCapabilities by lazy { NativeCapabilities.get(service) }
    internal val nativeJobs by lazy { NativeJobEngine.get(service) }
    internal val uiChange = java.lang.Object()
    @Volatile internal var uiEpoch = 0L
    internal val serviceScope = CoroutineScope(Dispatchers.Main + SupervisorJob())

    // Observe lifecycle without recording user text or selections.
    internal val inputGeneration = java.util.concurrent.atomic.AtomicLong(0)
    internal val inputStarts = java.util.concurrent.atomic.AtomicLong(0)
    internal val inputFinishes = java.util.concurrent.atomic.AtomicLong(0)
    internal val inputSignal=java.lang.Object()
    internal val inputSelections=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativeNullReads=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativeMismatchReads=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativeRebindRequests=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativeRecovered=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativePreflightFailures=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativeDispatches=java.util.concurrent.atomic.AtomicLong(0)
    internal val nativePostReadFailures=java.util.concurrent.atomic.AtomicLong(0)
    internal fun signalInput() { synchronized(inputSignal){inputSignal.notifyAll()} }
    internal fun awaitInputSignal(generation:Long,millis:Long) {
        synchronized(inputSignal) {
            if(inputGeneration.get()==generation)inputSignal.wait(millis)
        }
    }

    @android.annotation.TargetApi(33)
    internal fun createInputMethod(): android.accessibilityservice.InputMethod =
        object : android.accessibilityservice.InputMethod(service) {
            override fun onStartInput(attribute:android.view.inputmethod.EditorInfo, restarting:Boolean) {
                super.onStartInput(attribute,restarting)
                inputStarts.incrementAndGet();inputGeneration.incrementAndGet();signalInput()
            }
            override fun onFinishInput() {
                super.onFinishInput()
                inputFinishes.incrementAndGet();inputGeneration.incrementAndGet();signalInput()
            }
            override fun onUpdateSelection(oldSelStart:Int,oldSelEnd:Int,newSelStart:Int,newSelEnd:Int,candidatesStart:Int,candidatesEnd:Int){
                super.onUpdateSelection(oldSelStart,oldSelEnd,newSelStart,newSelEnd,candidatesStart,candidatesEnd)
                inputSelections.incrementAndGet();signalInput()
            }
        }

    internal var uiFrame: UiFrame?=null
    internal var uiObservation: JsonObject?=null
    internal val virtualObservations=mutableMapOf<Int,JsonObject>()
    internal val virtualEditorFrames=mutableMapOf<Int,UiFrame>()

    internal fun receiveAccessibilityEvent(event: AccessibilityEvent?) {
        nativeEventClock.signal(event?.packageName?.toString())
        if (event != null) {
            synchronized(uiChange) {
                uiEpoch++
                uiChange.notifyAll()
            }
        }
    }

    internal fun close() {
        serviceScope.cancel()
    }
}
