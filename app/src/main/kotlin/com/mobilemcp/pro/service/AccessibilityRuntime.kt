package com.mobilemcp.pro.service

import android.content.ContextWrapper
import android.hardware.display.DisplayManager
import android.view.accessibility.AccessibilityEvent
import com.google.gson.Gson
import com.google.gson.JsonObject
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.*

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
            if(attached && inputGeneration.get()==generation && millis>0)inputSignal.wait(millis)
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

    // Publish the frame and its pages together. Removed displays must not retain
    // UI data for the rest of a long-running service's lifetime.
    internal val observations = ConcurrentHashMap<Int, Pair<UiFrame, JsonObject>>()
    private val displays = getSystemService(DisplayManager::class.java)
    private val displayListener = object : DisplayManager.DisplayListener {
        override fun onDisplayAdded(displayId: Int) {}
        override fun onDisplayChanged(displayId: Int) {}
        override fun onDisplayRemoved(displayId: Int) { observations.remove(displayId) }
    }

    init {
        displays?.registerDisplayListener(displayListener, android.os.Handler(mainLooper))
    }

    internal fun publish(display: Int, frame: UiFrame, data: JsonObject): Boolean {
        observations[display] = frame to data
        if (attached && (display == 0 || displays?.getDisplay(display)?.isValid == true)) return true
        observations.remove(display)
        return false
    }

    internal fun receiveAccessibilityEvent(event: AccessibilityEvent?) {
        nativeEventClock.signal(event?.packageName?.toString())
        if (event != null) {
            synchronized(uiChange) {
                uiEpoch++
                uiChange.notifyAll()
            }
        }
    }

    internal val callbacks = ConcurrentHashMap.newKeySet<PendingCallback<*>>()
    internal val attached get() = service.owns(this)

    internal fun close() {
        displays?.unregisterDisplayListener(displayListener)
        observations.clear()
        callbacks.forEach { it.close() }
        synchronized(uiChange) {
            uiEpoch++
            uiChange.notifyAll()
        }
        inputGeneration.incrementAndGet()
        signalInput()
        serviceScope.cancel()
    }
}
