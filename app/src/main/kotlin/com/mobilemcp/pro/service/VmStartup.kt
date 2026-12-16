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
        if (ConnectionForegroundService.policy(c).allowed && prefs(c).getBoolean("vm_resume",false)) {
            try { start(c) } catch (e: Exception) { stage = e.javaClass.simpleName }
        }
    }

    // Avoid launching another Terminal when SSH is already usable or the peer
    // explicitly failed authentication. The guest may need time to forward.
    @Synchronized fun start(c: Context, foreground: Boolean = false): JsonObject {
        if (!ConnectionForegroundService.policy(c).allowed) return status(c)
        val probe = NativeCapabilities.objectOf("action" to "probe")
        val previous = EmbeddedRdc.handle(c,probe)
        val error = previous.get("error")?.asString
        if (error == null || error !in setOf("ECONNREFUSED","ECONNRESET","ETIMEDOUT","EPIPE")) {
            stage = error ?: if (previous.get("exit_code")?.asInt == 0) "ready" else "probe_failed"
            return previous
        }
        if (!ConnectionForegroundService.policy(c).allowed) return status(c)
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
    @Synchronized fun shutdown(c: Context, host: NodePayload): String {
        val profile = java.io.File(c.noBackupFilesDir,"computing/home/.nova-debian/profile.json")
        if (!profile.isFile) return "not_configured"
        stage = "shutting_down"
        fun call(action: String, command: String? = null): JsonObject =
            RequestDeadline.run(System.currentTimeMillis()+12000) {
                host.invoke(NativeCapabilities.objectOf("action" to action,"command" to command))
            }
        return try {
            val before = call("probe")
            if (before.get("error")?.asString == "ECONNREFUSED") {
                stage = "ssh_unavailable"
                return stage
            }
            if (before.get("exit_code")?.asInt != 0) {
                stage = before.get("error")?.asString ?: "probe_failed"
                return stage
            }
            val result = call("exec","sudo -n systemctl poweroff --no-block")
            val error = result.get("error")?.asString
            if (result.get("exit_code")?.asInt != 0 && error !in setOf("COMMAND_OUTCOME_UNKNOWN","ECONNRESET","EPIPE")) {
                stage = error ?: "poweroff_failed"
                return stage
            }
            val deadline = android.os.SystemClock.elapsedRealtime()+30000
            while (android.os.SystemClock.elapsedRealtime() < deadline) {
                Thread.sleep(1000)
                if (call("probe").get("error")?.asString == "ECONNREFUSED") {
                    stage = "poweroff_ssh_closed"
                    return stage
                }
            }
            stage = "poweroff_not_verified"
            stage
        } catch (e: Exception) { stage = e.javaClass.simpleName; stage }
    }
    @Synchronized fun observe(c: Context) {
        if (!ConnectionForegroundService.policy(c).allowed) return
        val result = try {
            RequestDeadline.run(System.currentTimeMillis()+10000) {
                EmbeddedRdc.handle(c, NativeCapabilities.objectOf("action" to "probe"))
            }
        } catch(e:Exception) { NativeCapabilities.objectOf("error" to e.javaClass.simpleName) }
        if (ConnectionForegroundService.policy(c).allowed)
            stage = if (result.get("exit_code")?.asInt == 0) "ready" else result.get("error")?.asString ?: "probe_failed"
    }
    fun close() { stage = "idle" }
}
