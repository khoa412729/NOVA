package com.mobilemcp.pro.service

import android.content.Context
import com.google.gson.JsonObject

internal object InstallerConnection {
    fun status(c:Context)=JsonObject().apply {
        val adb=WirelessAdb.status(c)
        val shell=EmbeddedShell.status()
        addProperty("installer_backend","stock")
        add("adb_connection",adb)
        add("embedded_shell",shell)
        addProperty("adb_installer_available",adb.get("connected").asBoolean)
        addProperty("embedded_installer_available",shell.get("connected").asBoolean || adb.get("connected").asBoolean)
        addProperty("privileged_installer_implemented",true)
        addProperty("shizuku_manager_installed",try{c.packageManager.getPackageInfo("moe.shizuku.privileged.api",0);true}catch(_:Exception){false})
        addProperty("external_shizuku_required",false)
        addProperty("legacy_shizuku_backend_alias","embedded")
    }
}
