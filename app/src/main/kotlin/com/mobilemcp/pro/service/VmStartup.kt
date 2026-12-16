package com.mobilemcp.pro.service

import android.app.ActivityOptions
import android.content.Context
import android.content.Intent
import com.google.gson.JsonObject

/** Only the system Terminal owns the VM. The exported intent starts its normal task. */
internal object VmStartup {
    const val ACTION = "android.virtualization.VM_TERMINAL"
    const val PACKAGE = "com.android.virtualization.terminal"
    @Volatile private var stage = "idle"
    private fun prefs(c: Context) = c.getSharedPreferences("embedded_runtime",Context.MODE_PRIVATE)
    fun setResume(c: Context,enabled: Boolean) {
        prefs(c).edit().putBoolean("vm_resume",enabled).apply()
    }
    fun intent() = Intent(ACTION).setPackage(PACKAGE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    fun status(c: Context) = NativeCapabilities.objectOf("available" to (intent().resolveActivity(c.packageManager)!=null),
        "resume" to prefs(c).getBoolean("vm_resume",false),"launch" to stage)

    fun resume(c: Context) {
        if (prefs(c).getBoolean("vm_resume",false)) {
            try { start(c) } catch (e: Exception) { stage = e.javaClass.simpleName }
        }
    }

    // Avoid launching another Terminal when SSH is already usable or the peer
    // explicitly failed authentication. The guest may need time to forward.
    @Synchronized fun start(c: Context, foreground: Boolean = false): JsonObject {
        val probe = NativeCapabilities.objectOf("action" to "probe")
        val previous = EmbeddedRdc.handle(c,probe)
        val error = previous.get("error")?.asString
        if (error == null || error !in setOf("ECONNREFUSED","ECONNRESET","ETIMEDOUT","EPIPE")) {
            stage = error ?: if (previous.get("exit_code")?.asInt == 0) "ready" else "probe_failed"
            return previous
        }
        stage = try {
            if (foreground) {
                c.startActivity(intent())
                "foreground_requested"
            } else {
                // Android requires NEW_DOCUMENT for makeTaskLaunchBehind. Use the
                // system task stack. An app-private virtual display was denied on POCO.
                val task = intent().addFlags(Intent.FLAG_ACTIVITY_NEW_DOCUMENT)
                c.startActivity(task, ActivityOptions.makeTaskLaunchBehind().toBundle())
                "background_requested"
            }
        } catch (e:Exception) { e.javaClass.simpleName }
        return status(c)
    }
    fun close() { stage = "idle" }
}
