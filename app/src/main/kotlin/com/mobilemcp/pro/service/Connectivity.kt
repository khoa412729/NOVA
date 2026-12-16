package com.mobilemcp.pro.service

import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.SystemClock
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
    @Volatile private var companionAt = 0L
    @Volatile private var remoteProcess = false
    @Volatile private var termuxAdb = false
    @Volatile private var lastRestore = "none"

    @Synchronized fun configure(c: Context, enabled: Boolean) {
        prefs(c).edit().putBoolean("autonomous", enabled).putInt("handled_boot", boot(c))
            .putBoolean("was_wireless", wireless(c) == true).putBoolean("wifi_return", false).apply()
    }

    private fun policy(c: Context): ConnectivityPolicy {
        val p = prefs(c)
        return ConnectivityPolicy(p.getBoolean("autonomous", false), p.getBoolean("reconnect", false),
            wifi(c), wireless(c), p.getBoolean("wifi_return", false) || p.getInt("handled_boot", -1) != boot(c),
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
        if (state.wireless == true && !state.pending && p.getBoolean("was_wireless", false)) return state
        if (state.wireless == null) return state
        if (state.restore || (explicit && !state.wireless)) {
            // Android still owns pairing and Wi-Fi trust. Never approve a network or alter keys.
            if (!explicit && lastRestore == "denied" && !canWrite(c)) return state
            lastRestore = try {
                if (Settings.Global.putInt(c.contentResolver, WIFI_ADB, 1)) "requested" else "rejected"
            } catch (_: SecurityException) { "denied" }
            if (lastRestore == "denied") return state
        }
        if (state.pending || state.wireless != p.getBoolean("was_wireless", false)) {
            p.edit().putInt("handled_boot", boot(c)).putBoolean("wifi_return", false)
                .putBoolean("was_wireless", state.wireless).apply()
        }
        return state
    }

    fun handle(c: Context, args: JsonObject): JsonObject {
        when (args.get("action")?.asString ?: "status") {
            "configure" -> {
                require(args.get("enabled")?.let { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean } == true)
                configure(c, args["enabled"].asBoolean)
            }
            "restore" -> prepare(c, explicit = true)
            "companion" -> {
                remoteProcess = args["rdc_process"].asBoolean
                termuxAdb = args["termux_adb"].asBoolean
                companionAt = SystemClock.elapsedRealtime()
            }
            "status" -> Unit
            else -> throw IllegalArgumentException("Unknown connectivity action")
        }
        return status(c)
    }

    fun status(c: Context): JsonObject {
        val state = policy(c)
        val pilot = c.getSharedPreferences("local_pilot", Context.MODE_PRIVATE)
        val seen = companionAt
        return NativeCapabilities.objectOf(
            "autonomous" to state.enabled, "wifi" to state.wifi, "wireless_debugging" to state.wireless,
            "write_secure_settings" to canWrite(c), "restore_pending" to (state.enabled && state.pending),
            "last_restore" to lastRestore, "auto_reconnect" to state.pairedReconnect,
            "embedded_shell" to state.shell, "native_adb" to WirelessAdb.status(c)["connected"].asBoolean,
            "boot_count" to boot(c),
            "bootstrap_event" to pilot.getString("last_bootstrap_event", "unknown"),
            "bootstrap_ms" to pilot.getLong("last_bootstrap_ms", 0),
            "companion_age_ms" to if (seen == 0L) -1L else SystemClock.elapsedRealtime() - seen,
            "rdc_process_seen" to remoteProcess, "termux_adb_seen" to termuxAdb)
    }
}
