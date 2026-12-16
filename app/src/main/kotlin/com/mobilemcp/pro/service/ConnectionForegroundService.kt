package com.mobilemcp.pro.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.Context
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.mobilemcp.pro.MainActivity
import com.mobilemcp.pro.R
import com.mobilemcp.pro.server.WebSocketCommandServer
import android.os.Handler
import android.os.Looper

internal data class ResumePolicy(val enabled: Boolean, val manuallyStopped: Boolean) {
    val allowed get() = enabled && !manuallyStopped
}

class ConnectionForegroundService : Service() {

    companion object {
        private const val ENABLED = "resume_server_on_open"
        private const val STOPPED = "server_stopped_by_user"
        private const val SOURCE = "resume_source"
        private const val REFRESH = "com.mobilemcp.pro.REFRESH_RESUME"
        @Volatile var startSource = "none"
            private set

        private fun preferences(c: Context) = c.getSharedPreferences("local_pilot", Context.MODE_PRIVATE)
        internal fun policy(c: Context) = preferences(c).let {
            ResumePolicy(it.getBoolean(ENABLED, false), it.getBoolean(STOPPED, false))
        }

        internal fun setResume(c: Context, enabled: Boolean) {
            preferences(c).edit().putBoolean(ENABLED, enabled).apply {
                if (enabled) remove(STOPPED)
            }.apply()
            if (state == "RUNNING" || state == "STARTING") {
                // Update Android's sticky restart mode without rebinding the socket.
                c.startService(Intent(c, ConnectionForegroundService::class.java).setAction(REFRESH))
            } else if (enabled) resumeIfEnabled(c, "preference")
        }

        internal fun manualStop(c: Context) {
            preferences(c).edit().putBoolean(STOPPED, true).apply()
            c.stopService(Intent(c, ConnectionForegroundService::class.java))
        }

        internal fun resumeIfEnabled(context: Context, source: String) {
            if (state == "STARTING" || state == "RUNNING") return
            val prefs = preferences(context)
            if (!policy(context).allowed) return
            val token = prefs.getString("token", null) ?: return
            if (!token.matches(Regex("[0-9a-f]{64}"))) return
            try {
                androidx.core.content.ContextCompat.startForegroundService(context,
                    Intent(context, ConnectionForegroundService::class.java).putExtra(SOURCE, source))
            } catch (e: Exception) {
                android.util.Log.w("DroidPilotServer", "Lifecycle resume unavailable: " + e.javaClass.simpleName)
            }
        }
        const val CHANNEL_ID = "mcp_server_channel"
        const val NOTIFICATION_ID = 1001
        const val EXTRA_PORT = "extra_port"
        const val EXTRA_TOKEN = "extra_token"
        private const val ACTION_STOP = "com.mobilemcp.pro.STOP_LOCAL"
        @Volatile var state = "STOPPED"
            private set
        @Volatile var connections = 0
            private set
    }

    private var server: WebSocketCommandServer? = null
    private val main = Handler(Looper.getMainLooper())

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        NativeNetworkClock.start(this)
        WirelessAdb.startRecovery(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val prefs = preferences(this)
        if (intent?.action == ACTION_STOP) {
            prefs.edit().putBoolean(STOPPED, true).apply()
            stopSelf()
            return START_NOT_STICKY
        }
        val port = intent?.getIntExtra(EXTRA_PORT, 8765) ?: 8765
        val provided = intent?.getStringExtra(EXTRA_TOKEN)
        val policy = policy(this)
        if (provided == null && intent?.action != REFRESH && !policy.allowed) {
            if (server == null && !retryPending) stopSelf()
            return START_NOT_STICKY
        }
        val token = provided ?: prefs.getString("token", null)
        if (port != 8765 || token == null || !token.matches(Regex("[0-9a-f]{64}"))) {
            state = "ERROR"
            stopSelf()
            return START_NOT_STICKY
        }
        if (provided != null) prefs.edit().remove(STOPPED).apply()
        val restartMode = if (policy.enabled) START_STICKY else START_NOT_STICKY
        if (server != null || retryPending) return restartMode
        if (intent?.action == REFRESH && !policy.allowed) {
            stopSelf()
            return START_NOT_STICKY
        }
        startSource = if (provided != null) "manual" else intent?.getStringExtra(SOURCE) ?: "sticky"
        state = "STARTING"
        val stopIntent = PendingIntent.getService(this, 1,
            Intent(this, ConnectionForegroundService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

        val pendingIntent = PendingIntent.getActivity(
            this,
            0,
            Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle(getString(R.string.notification_title))
            .setContentText(getString(R.string.notification_text, port))
            .setSmallIcon(android.R.drawable.ic_menu_share)
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Stop", stopIntent)
            .build()

        startForeground(NOTIFICATION_ID, notification)
        EmbeddedRdc.attach(this)
        openServer(port,token)
        return restartMode
    }

    private var retryPending = false
    private var generation = 0
    private var delayMs = 1000L

    private fun openServer(port:Int, token:String) {
        val id = ++generation
        retryPending = false
        fun recover() {
            if (id != generation || retryPending) return
            retryPending = true
            state = "STARTING"
            val previous = server
            server = null
            connections = 0
            previous?.let { Thread({ it.shutdown() }, "ws-recovery-close").start() }
            main.postDelayed({ if (id == generation) openServer(port,token) },delayMs)
            delayMs = minOf(30000L,delayMs*2)
        }
        try {
            server = WebSocketCommandServer(
                port = port, authToken = token, context = this,
                onLog = { android.util.Log.d("DroidPilotServer",it) },
                onConnectionChange = { count -> main.post { if (id == generation && !retryPending) connections = count } },
                onStarted = { main.post { if(id == generation && !retryPending) { state = "RUNNING"; delayMs = 1000L } } },
                onFatal = { main.post { recover() } }
            )
            server?.start()
        } catch (e: Exception) {
            android.util.Log.e("DroidPilotServer","Listener startup failed",e)
            recover()
        }
    }

    override fun onDestroy() {
        ++generation
        main.removeCallbacksAndMessages(null)
        EmbeddedRdc.detach(this)
        WirelessAdb.stopRecovery()
        NativeNetworkClock.stop(this)
        server?.let { Thread({ it.shutdown() }, "ws-service-close").start() }
        server = null
        connections = 0
        if (state != "ERROR") state = "STOPPED"
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }

    private fun createNotificationChannel() {
        val channel = NotificationChannel(
            CHANNEL_ID,
            getString(R.string.notification_channel_name),
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = getString(R.string.notification_channel_description)
        }
        val notificationManager = getSystemService(NotificationManager::class.java)
        notificationManager.createNotificationChannel(channel)
    }
}
