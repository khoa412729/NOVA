package com.mobilemcp.pro.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Resume the already enabled paired server after this application's own update. */
class PackageUpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            ConnectionForegroundService.resumeIfEnabled(context, "package_update")
        }
    }
}
