package com.mobilemcp.pro.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.InputMethod
import android.content.Intent
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import com.mobilemcp.pro.model.CommandRequest
import com.mobilemcp.pro.model.CommandResponse

/** The socket and native job journal outlive individual Android accessibility bindings. */
class MobileAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var instance: MobileAccessibilityService? = null
            private set
        val isRunning get() = instance != null
        @Volatile var generation = 0L
            private set
    }

    @Volatile private var active: AccessibilityRuntime? = null
    // Android may create the input method before delivering onServiceConnected.
    private var pending: AccessibilityRuntime? = null

    @android.annotation.TargetApi(33)
    override fun onCreateInputMethod(): InputMethod {
        val owner = active ?: pending ?: AccessibilityRuntime(this).also { pending = it }
        return owner.createInputMethod()
    }

    internal val cachedSecondaryDisplays get() = active?.observations?.keys?.count { it != 0 } ?: 0

    internal fun owns(runtime: AccessibilityRuntime) = instance === this && active === runtime

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance?.takeIf { it !== this }?.detach()
        val previous = active
        active = null
        previous?.close()
        active = pending ?: AccessibilityRuntime(this)
        pending = null
        generation++
        instance = this
        NativeJobEngine.clock.wake()
        Log.i(ACCESSIBILITY_RUNTIME_TAG, "Accessibility service connected")
        ConnectionForegroundService.resumeIfEnabled(this, "accessibility")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        active?.receiveAccessibilityEvent(event)
    }

    override fun onInterrupt() {
        // Android interrupts feedback without necessarily dropping the binding.
        NativeJobEngine.clock.wake()
    }

    private fun detach() {
        if (instance === this) instance = null
        val previous = active
        active = null
        previous?.close()
        pending?.close()
        pending = null
        NativeJobEngine.clock.wake()
    }

    override fun onUnbind(intent: Intent): Boolean {
        detach()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        detach()
        super.onDestroy()
    }

    fun handleCommand(request: CommandRequest): CommandResponse {
        val owner = active
        if (owner == null || !owns(owner))
            return CommandResponse.error(request.id, "Accessibility temporarily unavailable")
        return owner.routeCommand(request)
    }
}
