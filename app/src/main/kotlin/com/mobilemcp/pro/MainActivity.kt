package com.mobilemcp.pro

import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Context
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.provider.Settings
import android.view.accessibility.AccessibilityManager
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.mobilemcp.pro.databinding.ActivityMainBinding
import com.mobilemcp.pro.service.ConnectionForegroundService
import com.mobilemcp.pro.service.MobileAccessibilityService
import java.text.SimpleDateFormat
import java.util.*

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private var isServerRunning = false
    private var resumeAttempted = false
    private val localPrefs get() = getSharedPreferences("local_pilot", MODE_PRIVATE)
    private val folderPicker=registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()){ result ->
        val data=result.data
        if(result.resultCode==RESULT_OK && data?.data!=null){
            try{com.mobilemcp.pro.service.NativeCapabilities.rememberTree(this,data.data!!,data.flags);appendLog("Shared folder selected")}
            catch(_:Exception){appendLog("Folder permission not available")}
            syncServiceState()
        }
    }
    private val refresh = android.os.Handler(android.os.Looper.getMainLooper())
    private val refreshStatus = object : Runnable {
        override fun run() { syncServiceState(); refresh.postDelayed(this, 750) }
    }
    private val dateFormat = SimpleDateFormat("HH:mm:ss", Locale.getDefault())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        setupUI()
        updateAccessibilityStatus()
    }

    private fun showInstallerConnection() {
        val status=com.mobilemcp.pro.service.InstallerConnection.status(this)
        androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle("Installer connection")
            .setMessage(status.toString( ))
            .setPositiveButton("Connect embedded shell"){_,_->
                Thread {
                    val result=com.mobilemcp.pro.service.EmbeddedShell.probe(this)
                    runOnUiThread{appendLog(result.toString())}
                }.start()
            }
            .setNegativeButton("Close",null).show()
    }
    override fun onResume() {
        super.onResume()
        if(ConnectionForegroundService.state=="STOPPED" || ConnectionForegroundService.state=="ERROR")resumeAttempted=false
        updateAccessibilityStatus()
        updateIPAddress()
        refresh.removeCallbacks(refreshStatus)
        refresh.post(refreshStatus)
        resumeServerIfEnabled()
    }

    override fun onPause() {
        refresh.removeCallbacks(refreshStatus)
        super.onPause()
    }

    private fun setupUI() {
        binding.switchResumeServer.isChecked = localPrefs.getBoolean("resume_server_on_open", false)
        binding.switchResumeServer.setOnCheckedChangeListener { _, enabled ->
            localPrefs.edit().putBoolean("resume_server_on_open", enabled).apply()
            resumeAttempted = false
            if (enabled) resumeServerIfEnabled()
        }
        binding.btnToggleServer.setOnClickListener {
            if (isServerRunning) stopServer() else startServer()
        }

        binding.tvAppVersion.text = "DroidPilot " + packageManager.getPackageInfo(packageName,0).versionName
        binding.btnWirelessAdb.setOnClickListener { startActivity(Intent(this,WirelessAdbActivity::class.java)) }
        binding.btnDiagnostics.setOnClickListener {
            androidx.appcompat.app.AlertDialog.Builder(this)
                .setTitle("Input diagnostics")
                .setItems(arrayOf("Gesture Lab","Native Input Lab","Virtual Input Lab","Install APK","Installer connection","Wireless ADB")) { _, which ->
                    if(which==5){startActivity(Intent(this,WirelessAdbActivity::class.java));return@setItems}
                    if(which==4){showInstallerConnection();return@setItems}
                    val intent=when(which){
                        0->Intent(this,TestActivity::class.java).putExtra("gesture_lab",true)
                        1->Intent(this,NativeInputTestActivity::class.java)
                        2->Intent(this,VirtualInputLabActivity::class.java)
                        else->Intent(this,ApkInstallerActivity::class.java)
                    }
                    startActivity(intent)
                }
                .setNegativeButton("Close", null)
                .show()
        }
        binding.btnFolder.setOnClickListener {
            folderPicker.launch(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION or Intent.FLAG_GRANT_PREFIX_URI_PERMISSION))
        }
        binding.btnNotificationAccess.setOnClickListener { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }
        binding.btnJobs.setOnClickListener {
            val service=MobileAccessibilityService.instance
            if(service==null){appendLog("Accessibility service unavailable");return@setOnClickListener}
            Thread {
                val req=com.mobilemcp.pro.model.CommandRequest(null,"capability",com.google.gson.JsonObject().apply{addProperty("op","jobs")})
                val data=service.handleCommand(req)
                runOnUiThread {
                    if(!isFinishing) androidx.appcompat.app.AlertDialog.Builder(this).setTitle("Native job journal")
                        .setMessage(data.data?.toString()?:data.error?:"Unavailable").setPositiveButton("Close",null).show()
                }
            }.start()
        }
        binding.btnOpenAccessibility.setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }

        updateIPAddress()
        binding.etPort.setText("8765")
        binding.etPort.isEnabled = false
    }

    private fun resumeServerIfEnabled() {
        if (resumeAttempted || isServerRunning || !localPrefs.getBoolean("resume_server_on_open", false)) return
        val token = localPrefs.getString("token", null) ?: return
        if (!token.matches(Regex("[0-9a-f]{64}"))) return
        resumeAttempted = true
        startServerWithToken(token)
    }

    private fun startServer() {
        val saved = localPrefs.getString("token", null)
        if (saved != null && saved.matches(Regex("[0-9a-f]{64}"))) {
            resumeAttempted = true
            startServerWithToken(saved)
            return
        }
        val input = android.widget.EditText(this).apply {
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            hint = "64-character local token"
            setText(getSharedPreferences("local_pilot", MODE_PRIVATE).getString("token", ""))
        }
        androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle("Local pilot authentication")
            .setView(input)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Start") { _, _ ->
                val token = input.text.toString().trim()
                if (!token.matches(Regex("[0-9a-f]{64}"))) {
                    appendLog("Invalid token format")
                } else {
                    startServerWithToken(token)
                }
            }.create().apply {
                window?.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
                show()
            }
    }

    private fun startServerWithToken(token: String) {
        if (!MobileAccessibilityService.isRunning) appendLog("UI commands waiting for Accessibility")

        getSharedPreferences("local_pilot", MODE_PRIVATE).edit().putString("token", token).apply()
        try {
            val intent = Intent(this, ConnectionForegroundService::class.java)
                .putExtra(ConnectionForegroundService.EXTRA_PORT, 8765)
                .putExtra(ConnectionForegroundService.EXTRA_TOKEN, token)
            ContextCompat.startForegroundService(this, intent)
            appendLog("Requested local service start")
        } catch (e: Exception) {
            appendLog("Service start failed")
        }
    }

    private fun stopServer() {
        localPrefs.edit().putBoolean("resume_server_on_open", false).apply()
        resumeAttempted = true
        binding.switchResumeServer.isChecked = false
        stopService(Intent(this, ConnectionForegroundService::class.java))
        syncServiceState()
    }

    private fun syncServiceState() {
        val state = ConnectionForegroundService.state
        isServerRunning = state == "STARTING" || state == "RUNNING"
        val resumeEnabled = localPrefs.getBoolean("resume_server_on_open", false)
        if (binding.switchResumeServer.isChecked != resumeEnabled) binding.switchResumeServer.isChecked = resumeEnabled
        binding.btnToggleServer.text = getString(if(isServerRunning) R.string.btn_stop_server else R.string.btn_start_server)
        binding.tvStatus.text = state
        setStatusColor(when(state){
            "RUNNING" -> R.color.status_connected
            "STARTING" -> R.color.status_waiting
            else -> R.color.status_disconnected
        })
        binding.tvConnections.text = ConnectionForegroundService.connections.toString()
        val folder=if(com.mobilemcp.pro.service.NativeCapabilities.treeUri(this)!=null) "Granted" else "Not selected"
        val notify=if(com.mobilemcp.pro.service.NativeCapabilities.accessGranted(this)) "Granted" else "Not granted"
        binding.tvCapabilities.text="Native jobs • File bridge • Device • Native OCR\nShared folder: "+folder+"\nNotification / media: "+notify
        binding.etPort.isEnabled = false
    }

    private fun updateAccessibilityStatus() {
        val isEnabled = isAccessibilityServiceEnabled()
        val indicator = GradientDrawable().apply { shape = GradientDrawable.OVAL }
        binding.accessibilityIndicator.background = indicator
        if (isEnabled) {
            indicator.setColor(ContextCompat.getColor(this, R.color.status_connected))
            binding.tvAccessibilityStatus.text = "Accessibility Service: ON"
        } else {
            indicator.setColor(ContextCompat.getColor(this, R.color.status_disconnected))
            binding.tvAccessibilityStatus.text = "Accessibility Service: OFF"
        }
    }

    private fun isAccessibilityServiceEnabled(): Boolean {
        val am = getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager
        val enabledServices = am.getEnabledAccessibilityServiceList(
            AccessibilityServiceInfo.FEEDBACK_GENERIC
        )
        return enabledServices.any {
            it.resolveInfo.serviceInfo.packageName == packageName
        }
    }

    private fun setStatusColor(colorRes: Int) {
        val color = ContextCompat.getColor(this, colorRes)
        val indicator = GradientDrawable().apply { shape = GradientDrawable.OVAL }
        binding.statusIndicator.background = indicator
        indicator.setColor(color)
    }

    private fun updateIPAddress() {
        binding.tvIpAddress.text = "127.0.0.1 (local only)"
    }

    private fun appendLog(message: String) {
        val timestamp = dateFormat.format(Date())
        val logLine = "[$timestamp] $message\n"
        binding.tvLog.append(logLine)

        // Auto-scroll
        binding.logScrollView.post {
            binding.logScrollView.fullScroll(android.view.View.FOCUS_DOWN)
        }

        // Keep log size reasonable
        val text = binding.tvLog.text.toString()
        if (text.length > 10000) {
            binding.tvLog.text = text.substring(text.length - 5000)
        }
    }

    override fun onDestroy() {
        refresh.removeCallbacks(refreshStatus)
        super.onDestroy()
    }
}
