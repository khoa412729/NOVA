package com.mobilemcp.pro.service

import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.provider.Settings
import com.google.gson.JsonObject

/** Runs on the existing recovery worker. No second scheduler or network listener. */
internal object Connectivity {
    private const val WIFI_ADB = "adb_wifi_enabled"
    private fun prefs(c: Context) = c.getSharedPreferences("wireless_adb_connection", Context.MODE_PRIVATE)
    private fun boot(c: Context) = Settings.Global.getInt(c.contentResolver, Settings.Global.BOOT_COUNT, -1)
    private fun canWrite(c: Context) = c.checkSelfPermission(android.Manifest.permission.WRITE_SECURE_SETTINGS) ==
        PackageManager.PERMISSION_GRANTED
    internal fun wireless(c: Context): Boolean? = runCatching {
        Settings.Global.getInt(c.contentResolver, WIFI_ADB) == 1
    }.getOrNull()

    @Suppress("DEPRECATION")
    private fun wifi(c: Context): Boolean {
        val cm = c.getSystemService(ConnectivityManager::class.java) ?: return false
        return cm.allNetworks.any {
            cm.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
    }
    private fun phase(c: Context) = prefs(c).getString("restore_phase", null) ?: "none"
    private fun record(c: Context, phase: String) {
        prefs(c).edit().putString("restore_phase", phase).apply()
    }
    private fun request(c: Context, value: Int, success: String): String = try {
        if (Settings.Global.putInt(c.contentResolver, WIFI_ADB, value)) success else "rejected"
    } catch (_: SecurityException) { "denied" }

    @Synchronized fun configure(c: Context, enabled: Boolean) {
        prefs(c).edit().putBoolean("autonomous", enabled).remove("restore_phase").putInt("handled_boot", boot(c))
            .putBoolean("was_wireless", wireless(c) == true).putBoolean("wifi_return", false).apply()
    }

    private fun policy(c: Context): ConnectivityPolicy {
        val p = prefs(c)
        return ConnectivityPolicy(p.getBoolean("autonomous", false), p.getBoolean("reconnect", false),
            wifi(c), wireless(c), p.getBoolean("wifi_return", false) || p.getInt("handled_boot", -1) != boot(c) || phase(c) == "rearming",
            EmbeddedShell.status()["connected"].asBoolean)
    }

    @Synchronized fun prepare(c: Context, explicit: Boolean = false): ConnectivityPolicy {
        val p = prefs(c)
        val state = policy(c)
        if (!state.enabled || !state.pairedReconnect) return state
        if (!state.wifi) {
            if (p.getBoolean("was_wireless", false) && !p.getBoolean("wifi_return", false))
                p.edit().putBoolean("wifi_return", true).apply()
            return state
        }
        if (state.wireless == null) return state
        val previous = phase(c)
        val rearming = previous == "rearming"
        if (state.restore || (explicit && !state.wireless)) {
            // Android still owns pairing and Wi-Fi trust. Never approve a network or alter keys.
            if (!explicit && previous == "denied" && !canWrite(c)) return state
            val result = request(c, 1, if (rearming) "refresh_requested" else "requested")
            record(c, result)
            if (result == "denied") return state
        } else if (state.wireless && (explicit || rearming)) {
            record(c, if (rearming) "refresh_requested" else "requested")
        } else if (!state.wireless && previous in setOf("requested", "refresh_requested", "verified")) {
            record(c, "off")
        }
        if (state.pending || state.wireless != p.getBoolean("was_wireless", false)) {
            p.edit().putInt("handled_boot", boot(c)).putBoolean("wifi_return", false)
                .putBoolean("was_wireless", wireless(c) == true).apply()
        }
        return state
    }

    // Called with the ADB lock held, never during a borrowed stream. A setting
    // write is asynchronous. Give the OS until the next tick to finish stopping
    // the listener. Persist the second half in case POCO itself is replaced.
    @Synchronized fun discoveryTimedOut(c: Context) {
        if (!canWrite(c)) return
        val native = WirelessAdb.status(c)["connected"].asBoolean
        if (!policy(c).shouldRefresh(phase(c), native)) return
        if (!prefs(c).edit().putString("restore_phase", "rearming").commit()) return
        val result = request(c, 0, "rearming")
        if (result != "rearming") record(c, result)
    }

    // Owner delegation for GuestAdbRestore; off by default.
    fun guestRestoreDelegated(c: Context) = prefs(c).getBoolean("guest_restore", false)
    fun guestRestoreApplies(c: Context): Boolean {
        val state = policy(c)
        return state.enabled && state.pairedReconnect && state.wifi && state.wireless == false
    }

    @Synchronized fun connected(c: Context) {
        if (phase(c) in setOf("requested", "refresh_requested")) record(c, "verified")
    }

    @Synchronized fun disconnected(c: Context) {
        record(c, "disconnected")
    }

    fun handle(c: Context, args: JsonObject): JsonObject {
        when (args.get("action")?.asString ?: "status") {
            "configure" -> {
                require(args.get("enabled")?.let { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean } == true)
                configure(c, args["enabled"].asBoolean)
            }
            "restore" -> prepare(c, explicit = true)
            "guest_restore" -> {
                require(args.get("enabled")?.let { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean } == true)
                // Same monitor as GuestAdbRestore's final decision, so a revocation is never overtaken.
                synchronized(this) {
                    check(prefs(c).edit().putBoolean("guest_restore", args["enabled"].asBoolean).commit())
                }
            }
            "status" -> Unit
            else -> throw IllegalArgumentException("Unknown connectivity action")
        }
        return status(c)
    }

    fun status(c: Context): JsonObject {
        val state = policy(c)
        val pilot = c.getSharedPreferences("local_pilot", Context.MODE_PRIVATE)
        return NativeCapabilities.objectOf(
            "autonomous" to state.enabled, "wifi" to state.wifi, "wireless_debugging" to state.wireless,
            "write_secure_settings" to canWrite(c), "restore_pending" to (state.enabled && state.pairedReconnect && (state.pending || phase(c) in setOf("requested", "refresh_requested"))),
            "last_restore" to phase(c), "auto_reconnect" to state.pairedReconnect,
            "embedded_shell" to state.shell, "native_adb" to WirelessAdb.status(c)["connected"].asBoolean,
            "boot_count" to boot(c),
            "guest_restore" to guestRestoreDelegated(c),
            "guest_restore_last" to prefs(c).getString("guest_restore_last", null),
            "bootstrap_event" to pilot.getString("last_bootstrap_event", "unknown"),
            "bootstrap_ms" to pilot.getLong("last_bootstrap_ms", 0))
    }
}
