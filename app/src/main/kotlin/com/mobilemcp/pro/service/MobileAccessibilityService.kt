package com.mobilemcp.pro.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.InputMethod
import android.content.Intent
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import com.mobilemcp.pro.model.CommandRequest
import com.mobilemcp.pro.model.CommandResponse

/** Android entry point. All command execution belongs to a per-instance runtime. */
class MobileAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var instance: MobileAccessibilityService? = null
            private set
        @Volatile var isRunning = false
            private set
    }

    private val runtime by lazy { AccessibilityRuntime(this) }

    @android.annotation.TargetApi(33)
    override fun onCreateInputMethod(): InputMethod = runtime.createInputMethod()

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        isRunning = true
        NativeJobEngine.clock.wake()
        Log.i(ACCESSIBILITY_RUNTIME_TAG, "Accessibility service connected")
        ConnectionForegroundService.resumeIfEnabled(this)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        runtime.receiveAccessibilityEvent(event)
    }

    override fun onInterrupt() {
        Log.w(ACCESSIBILITY_RUNTIME_TAG, "Accessibility service interrupted")
    }

    override fun onDestroy() {
        super.onDestroy()
        if (instance === this) { instance = null; isRunning = false }
        runtime.close()
        // Keep authenticated non-UI commands available during Android rebind.
        Log.i(ACCESSIBILITY_RUNTIME_TAG, "Accessibility service destroyed")
    }


    fun handleCommand(request: CommandRequest): CommandResponse =
        runtime.routeCommand(request)
}
