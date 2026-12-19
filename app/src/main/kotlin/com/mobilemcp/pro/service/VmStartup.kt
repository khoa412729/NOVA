package com.mobilemcp.pro.service

import android.content.Context
import android.content.Intent
import com.google.gson.JsonObject

/** System Terminal owns the VM. POCO owns its isolated display for the connection lifetime. */
internal object VmStartup {
    const val ACTION = "android.virtualization.VM_TERMINAL"
    const val PACKAGE = "com.android.virtualization.terminal"
    @Volatile private var stage = "idle"
    private var launchAt = 0L
    @Volatile private var syncedAdbEndpoint: String? = null
    @Volatile private var stuckTabRecoveries = 0
    @Volatile private var lastRecovery = ""
    private const val DISPLAY_KEY = "debian"
    private fun prefs(c: Context) = c.getSharedPreferences("embedded_runtime",Context.MODE_PRIVATE)
    fun setResume(c: Context,enabled: Boolean) {
        prefs(c).edit().putBoolean("vm_resume",enabled).apply()
    }
    fun intent() = Intent(ACTION).setPackage(PACKAGE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    fun status(c: Context) = NativeCapabilities.objectOf("available" to (intent().resolveActivity(c.packageManager)!=null),
        "resume" to prefs(c).getBoolean("vm_resume",false),"launch" to stage,
        "display_id" to ManagedSecondaryDisplay.peekId(c,DISPLAY_KEY), "backend" to "managed_secondary", "stuck_tab_recoveries" to stuckTabRecoveries,
        "last_recovery" to lastRecovery,
        "adb_endpoint_synced" to (syncedAdbEndpoint != null))

    fun resume(c: Context) {
        if (ConnectionForegroundService.policy(c).allowed && prefs(c).getBoolean("vm_resume",false)) {
            try { start(c) } catch (e: Exception) { stage = e.javaClass.simpleName }
        }
    }

    // Avoid launching another Terminal when SSH is already usable or the peer
    // explicitly failed authentication. The guest may need time to forward.
    @Synchronized fun start(c: Context, foreground: Boolean = false, prepareDisplay: Boolean = false): JsonObject {
        if (!ConnectionForegroundService.policy(c).allowed) return status(c)
        // The release command is already running inside this guest. Recreate
        // only its display so it can move the original Terminal task back.
        if (prepareDisplay) {
            require(!foreground)
            ManagedSecondaryDisplay.ensure(c, DISPLAY_KEY)
            return status(c)
        }
        val probe = NativeCapabilities.objectOf("action" to "probe")
        val previous = EmbeddedRdc.handle(c,probe)
        val error = previous.get("error")?.asString
        if (error == null || error !in setOf("ECONNREFUSED","ECONNRESET","ETIMEDOUT","EPIPE","EHOSTUNREACH","ENETUNREACH","GUEST_ROUTE_UNAVAILABLE")) {
            stage = error ?: if (previous.get("exit_code")?.asInt == 0) "ready" else "probe_failed"
            return previous
        }
        if (!ConnectionForegroundService.policy(c).allowed) return status(c)
        // An SSH outage is not evidence that Android has stopped its VM.
        // A second ACTION_START_VM while VmLauncherService owns it can crash Terminal.
        if (vmLauncherActive(c) || (error == "GUEST_ROUTE_UNAVAILABLE" && hasGuestLink())) {
            stage = "guest_service_active"
            return status(c)
        }
        stage = try {
            if (foreground) {
                c.startActivity(intent())
                "foreground_requested"
            } else {
                val now=android.os.SystemClock.elapsedRealtime()
                if (stage == "background_requested" && ManagedSecondaryDisplay.id(c,DISPLAY_KEY)!=null &&
                    now-launchAt < 30000) return status(c)
                val display=ManagedSecondaryDisplay.id(c,DISPLAY_KEY)
                if (display != null && recoverStuckTab(display)) {
                    stuckTabRecoveries++
                    lastRecovery="terminal_error_tab_closed"
                }
                ManagedSecondaryDisplay.launch(c,DISPLAY_KEY,PACKAGE,listOf("--activity-exclude-from-recents","-a",ACTION,"-p",PACKAGE))
                launchAt=android.os.SystemClock.elapsedRealtime()
                "background_requested"
            }
        } catch (e:Exception) { e.javaClass.simpleName }
        return status(c)
    }
    internal fun isVmLauncherActive(raw: String): Boolean {
        val service = raw.lineSequence().dropWhile {
            !(it.contains("ServiceRecord{") && it.contains("$PACKAGE/.VmLauncherService "))
        }.drop(1).takeWhile { !it.contains("ServiceRecord{") }.toList()
        // After Android trims an excluded task it can leave a newly created,
        // started service record with no foreground lifetime and no VM.
        // Missing counter fields on older builds remain inconclusive.
        val foreground = service.any { it.trimStart().startsWith("isForeground=true") }
        val neverStarted = service.any { it.trim() == "startForegroundCount=0" }
        return (foreground || !neverStarted) &&
            service.any { it.trimStart().startsWith("app=ProcessRecord{") } &&
            service.any { it.trimStart().startsWith("startRequested=true") }
    }

    private fun hasGuestLink(): Boolean = runCatching {
        java.net.NetworkInterface.getNetworkInterfaces().asSequence().any {
            it.name.startsWith("avf_tap") && it.isUp
        }
    }.getOrDefault(false)

    private fun vmLauncherActive(c: Context): Boolean = runCatching {
        isVmLauncherActive(ManagedSecondaryDisplay.shell(c,listOf(
            "/system/bin/dumpsys","activity","services","$PACKAGE/.VmLauncherService")))
    }.getOrDefault(false)

    // Recover only the actual Terminal error tab on our own display. Do not
    // close a healthy terminal, another tab, or an Android consent dialog.
    internal fun isTerminalErrorTitle(title: String): Boolean =
        title.trim().lowercase(java.util.Locale.ROOT) in setOf(
            "web page not available","webpage not available","trang web hiện không khả dụng")
    private fun recoverStuckTab(display: Int): Boolean {
        val runtime=MobileAccessibilityService.runtime ?: return false
        val root=runtime.virtualEditorRoot(PACKAGE,display) ?: return false
        return try {
            val titles=root.findAccessibilityNodeInfosByViewId("$PACKAGE:id/tab_title")
            val closes=root.findAccessibilityNodeInfosByViewId("$PACKAGE:id/tab_close_button")
            try {
                val title=titles.singleOrNull()
                val close=closes.singleOrNull()
                title != null && close != null && title.isVisibleToUser &&
                    isTerminalErrorTitle(title.text?.toString().orEmpty()) &&
                    close.isVisibleToUser && close.isEnabled && close.isClickable &&
                    close.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK)
            } finally {
                titles.forEach { it.recycle() }
                closes.forEach { it.recycle() }
            }
        } finally { root.recycle() }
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
            if (before.get("error")?.asString in setOf("ECONNREFUSED","GUEST_ROUTE_UNAVAILABLE","EHOSTUNREACH","ENETUNREACH")) {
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
                if (call("probe").get("error")?.asString in setOf("ECONNREFUSED","GUEST_ROUTE_UNAVAILABLE","EHOSTUNREACH","ENETUNREACH","ETIMEDOUT")) {
                    stage = "poweroff_ssh_closed"
                    return stage
                }
            }
            stage = "poweroff_not_verified"
            stage
        } catch (e: Exception) { stage = e.javaClass.simpleName; stage }
    }
    // Reuse the enrolled guest SSH transport and its existing ADB key.
    // The native client discovers Android's rotating TLS port; Debian mDNS may see nothing.
    private fun syncAdbEndpoint(c: Context) {
        val adb = WirelessAdb.status(c)
        if (!adb["connected"].asBoolean || !adb["auto_reconnect"].asBoolean) {
            syncedAdbEndpoint = null
            return
        }
        val endpoint = adb.get("local_endpoint")?.takeUnless { it.isJsonNull }?.asString ?: return
        if (endpoint == syncedAdbEndpoint) return
        syncedAdbEndpoint = null
        if (!Regex("""(?:[0-9.]+|\[[0-9A-Za-z:.%_-]+\]):[0-9]{1,5}""").matches(endpoint)) return
        val command = """
            set -eu
            root="${'$'}{XDG_CONFIG_HOME:-${'$'}HOME/.config}"
            cfg="${'$'}root/poco-release"
            if [ ! -d "${'$'}cfg" ]; then cfg="${'$'}root/nova-release"; fi
            test -s "${'$'}cfg/device.serial"
            target='$endpoint'
            if [ "${'$'}(adb -s "${'$'}target" get-state 2>/dev/null || true)" != device ]; then
                timeout 5 adb connect "${'$'}target" >/dev/null
            fi
            test "${'$'}(adb -s "${'$'}target" get-state)" = device
            test "${'$'}(adb -s "${'$'}target" shell getprop ro.serialno | tr -d '\r\n')" = "${'$'}(cat "${'$'}cfg/device.serial")"
            if [ "${'$'}(cat "${'$'}cfg/device.endpoint" 2>/dev/null || true)" = "${'$'}target" ]; then exit 0; fi
            umask 077
            tmp="${'$'}(mktemp "${'$'}cfg/device.endpoint.XXXXXX")"
            printf '%s\n' "${'$'}target" > "${'$'}tmp"
            mv "${'$'}tmp" "${'$'}cfg/device.endpoint"
        """.trimIndent()
        val result = runCatching {
            RequestDeadline.run(System.currentTimeMillis()+12000) {
                EmbeddedRdc.handle(c, NativeCapabilities.objectOf("action" to "exec", "command" to command))
            }
        }.getOrNull()
        if (result?.get("exit_code")?.asInt == 0) syncedAdbEndpoint = endpoint
    }

    @Synchronized fun observe(c: Context) {
        if (!ConnectionForegroundService.policy(c).allowed) return
        EmbeddedRdc.observeShutdownReceipt(c)
        val result = try {
            RequestDeadline.run(System.currentTimeMillis()+10000) {
                EmbeddedRdc.handle(c, NativeCapabilities.objectOf("action" to "probe"))
            }
        } catch(e:Exception) { NativeCapabilities.objectOf("error" to e.javaClass.simpleName) }
        if (ConnectionForegroundService.policy(c).allowed) {
            val error=result.get("error")?.asString
            if(result.get("exit_code")?.asInt==0) {
                stage="ready"
                syncAdbEndpoint(c)
                GuestAdbRestore.observe(c)
                // Closing the last error tab may stop the live VM. Keep the
                // healthy guest and its jobs alive; recover the owned tab only
                // through start() once the system launcher is no longer active.
            }
            else {
                syncedAdbEndpoint = null
                if(error in setOf("ECONNREFUSED","ECONNRESET","ETIMEDOUT","EPIPE","EHOSTUNREACH","ENETUNREACH","GUEST_ROUTE_UNAVAILABLE") &&
                    prefs(c).getBoolean("vm_resume",false)) start(c)
                else stage=error ?: "probe_failed"
            }
        }
    }
    fun close(wait:Boolean=true) {
        ManagedSecondaryDisplay.close(DISPLAY_KEY,wait)
        syncedAdbEndpoint = null
        launchAt=0
        stage = "idle"
    }
}
