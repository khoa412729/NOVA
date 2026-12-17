package com.mobilemcp.pro.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Credentials live in the user's normal unlocked storage. */
class PackageUpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val source = when (intent.action) {
            Intent.ACTION_MY_PACKAGE_REPLACED -> "package_update"
            Intent.ACTION_BOOT_COMPLETED -> "boot"
            else -> return
        }
        context.getSharedPreferences("local_pilot", Context.MODE_PRIVATE).edit()
            .putString("last_bootstrap_event", source)
            .putLong("last_bootstrap_ms", System.currentTimeMillis()).apply()
        ConnectionForegroundService.resumeIfEnabled(context, source)
    }
}
