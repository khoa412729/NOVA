package com.mobilemcp.pro.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Path
import android.os.Build
import android.util.Base64
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.google.gson.Gson
import com.google.gson.JsonObject
import com.mobilemcp.pro.model.CommandRequest
import com.mobilemcp.pro.model.CommandResponse
import com.mobilemcp.pro.model.ExecutionStatus
import com.mobilemcp.pro.model.UINode
import com.mobilemcp.pro.server.WebSocketCommandServer
import kotlinx.coroutines.*
import java.io.ByteArrayOutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

import android.accessibilityservice.AccessibilityService.*
import android.content.ContextWrapper

// General UI primitives. No unattended loops, no password fields, no lock-screen bypass.
internal data class UiTarget(val path: List<Int>,val signature: String)
// Caller-selected observation budgets. Defaults retain the existing latency
// profile. They are not application admission or authorization decisions.
internal data class ObservationBudget(val maxDepth:Int=96,val maxVisited:Int=6000,
    val maxTargets:Int=500,val maxMillis:Long=3000L,val editorUnits:Int=2000)
internal fun AccessibilityRuntime.observationBudget(p:JsonObject):ObservationBudget {
    val raw=p.get("observation_budget") ?: return ObservationBudget()
    require(raw.isJsonObject){"Invalid observation budget"}
    val b=raw.asJsonObject
    require(b.keySet().all{it in setOf("max_depth","max_visited","max_targets","max_millis","editor_units")}){"Unknown observation budget field"}
    fun number(k:String,default:Long):Long {
        val v=b.get(k) ?: return default
        require(v.isJsonPrimitive && v.asJsonPrimitive.isNumber && v.asString.matches(Regex("[1-9][0-9]*"))){"Invalid observation budget"}
        return v.asString.toLong()
    }
    fun count(k:String,default:Int):Int {
        val v=number(k,default.toLong())
        require(v<=Int.MAX_VALUE){"Observation count exceeds integer range"}
        return v.toInt()
    }
    val ms=number("max_millis",3000L)
    // Session client has an 18-second response deadline. Leave time for
    // serialization and identity verification instead of hanging the channel.

    val units=count("editor_units",2000)
    // Conservative per-edit IPC budget, not a claim that every app accepts this length.

    return ObservationBudget(count("max_depth",96),count("max_visited",6000),count("max_targets",500),ms,units)
}
internal data class UiFrame(val token: String,val pkg: String,val window: Int,val created: Long,
    val targets: Map<String,UiTarget>,val fingerprint: String,val geometry: String,val complete:Boolean,val sensitive:Boolean,val budget:ObservationBudget)
internal fun AccessibilityRuntime.virtualEditorRoot(expected:String,displayId:Int):AccessibilityNodeInfo? {
    if(Build.VERSION.SDK_INT<30 || displayId<=0 ||
        getSystemService(android.app.KeyguardManager::class.java)?.isDeviceLocked==true)return null
    if(expected in setOf("com.android.systemui","com.android.permissioncontroller",
        "com.google.android.permissioncontroller","com.android.packageinstaller","com.google.android.packageinstaller"))return null
    val all=service.windowsOnAllDisplays
    val matches=mutableListOf<AccessibilityNodeInfo>()
    try {
        for(w in all.get(displayId).orEmpty()){
            if(w.displayId!=displayId || w.type!=android.view.accessibility.AccessibilityWindowInfo.TYPE_APPLICATION)continue
            val root=w.root ?: continue
            if(root.packageName?.toString()==expected && root.isVisibleToUser)matches.add(root) else root.recycle()
        }
        if(matches.size==1)return matches[0]
        matches.forEach{it.recycle()};return null
    }finally{for(i in 0 until all.size())all.valueAt(i).forEach{it.recycle()}}
}
internal fun AccessibilityRuntime.hashUi(s:String):String = java.security.MessageDigest.getInstance("SHA-256")
    .digest(s.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it.toInt() and 255) }
internal fun AccessibilityRuntime.sensitive(n:AccessibilityNodeInfo):Boolean {
    if(n.isPassword) return true
    val labels=(n.viewIdResourceName.orEmpty()+" "+n.hintText?.toString().orEmpty()).lowercase()
    return labels.contains("password") || labels.contains("passcode") || labels.contains("pin_code") ||
        labels.contains("otp_code") || labels.contains("verification_code")
}
// Obtain actual Android window geometry; never infer the origin from visible children.
internal fun AccessibilityRuntime.windowGeometry(root:AccessibilityNodeInfo,explicitDisplay:Int?=null):JsonObject {
    val rb=android.graphics.Rect();root.getBoundsInScreen(rb)
    val wb=android.graphics.Rect()
    var displayId=android.view.Display.DEFAULT_DISPLAY
    var found=false
    val ws=if(explicitDisplay==null)service.windows else {
        val all=service.windowsOnAllDisplays
        val selected=all.get(explicitDisplay).orEmpty()
        for(i in 0 until all.size())if(all.keyAt(i)!=explicitDisplay)all.valueAt(i).forEach{it.recycle()}
        selected
    }
    try {
        val w=ws.firstOrNull { it.id==root.windowId }
        if(w!=null) {
            w.getBoundsInScreen(wb);found=!wb.isEmpty
            if(Build.VERSION.SDK_INT>=30) displayId=w.displayId
        }
    } finally { ws.forEach { it.recycle() } }
    val dm=getSystemService(android.hardware.display.DisplayManager::class.java)
    val display=dm?.getDisplay(displayId)
    val size=android.graphics.Point()
    display?.getRealSize(size)
    return JsonObject().apply {
        add("root_bounds",gson.toJsonTree(listOf(rb.left,rb.top,rb.right,rb.bottom)))
        if(found)add("window_bounds",gson.toJsonTree(listOf(wb.left,wb.top,wb.right,wb.bottom)))
        addProperty("window_bounds_verified",found)
        addProperty("display_id",displayId)
        addProperty("rotation",display?.rotation ?: -1)
        add("display_size",gson.toJsonTree(listOf(size.x,size.y)))
    }
}
internal fun AccessibilityRuntime.signature(n:AccessibilityNodeInfo):String {
    val b=android.graphics.Rect();n.getBoundsInScreen(b)
    return hashUi(listOf(n.className,n.viewIdResourceName,n.text,n.contentDescription,n.hintText,
        b.flattenToString(),n.isEnabled,n.isVisibleToUser,n.isChecked,n.isSelected).joinToString("|"))
}
internal fun AccessibilityRuntime.snapshot(root:AccessibilityNodeInfo,includeText:Boolean,budget:ObservationBudget=ObservationBudget(),explicitDisplay:Int?=null):Pair<JsonObject,UiFrame> {
    val pkg=root.packageName.toString(); val nodes=com.google.gson.JsonArray()
    val targets=linkedMapOf<String,UiTarget>();val signatures=mutableListOf<String>()
    // Keep the complete bounded traversal: no invisible-parent pruning or hidden-node actions.
    // Larger budgets cover dense UI trees; stop immediately on exhaustion and fail closed.
    val started=android.os.SystemClock.elapsedRealtime()
    val maxDepth=budget.maxDepth;val maxVisited=budget.maxVisited;val maxTargets=budget.maxTargets;val maxMillis=budget.maxMillis
    var visited=0;var truncated=false;var secret=false;var deepest=0
    var truncationReason=""
    fun visit(n:AccessibilityNodeInfo,path:List<Int>,depth:Int):Boolean {
        if(truncated)return false
        val reason=when {
            depth>maxDepth->"depth"
            visited>=maxVisited->"visited"
            targets.size>=maxTargets->"targets"
            android.os.SystemClock.elapsedRealtime()-started>=maxMillis->"time"
            else->""
        }
        if(reason.isNotEmpty()){truncated=true;truncationReason=reason;return false}
        visited++;deepest=maxOf(deepest,depth)
        if(sensitive(n)){secret=true;return false}
        if(n.isVisibleToUser && n.packageName?.toString()==pkg) {
            val b=android.graphics.Rect();n.getBoundsInScreen(b)
            val text=n.text?.toString().orEmpty()
            val desc=n.contentDescription?.toString().orEmpty()
            val hint=n.hintText?.toString().orEmpty()
            if(text.isNotBlank() || desc.isNotBlank() || hint.isNotBlank() || n.isClickable || n.isEditable || n.isScrollable || n.isLongClickable) {
                val id="n"+targets.size
                val sig=signature(n);targets[id]=UiTarget(path,sig);signatures.add(path.joinToString(".")+sig)
                nodes.add(JsonObject().apply {
                    addProperty("id",id);addProperty("class",n.className?.toString().orEmpty())
                    if(includeText) {
                        val exactEditor=n.isEditable && n.isFocused
                        val textCap=budget.editorUnits
                        addProperty("text",text.take(textCap));addProperty("description",desc.take(textCap));addProperty("hint",hint.take(textCap));addProperty("text_complete",text.length<=textCap);addProperty("description_complete",desc.length<=textCap);addProperty("hint_complete",hint.length<=textCap)
                        if(exactEditor) {
                            addProperty("edit_readback_capacity",textCap)
                            addProperty("text_length_utf16",text.length)
                            addProperty("text_complete",text.length<=textCap)
                        }
                    }
                    addProperty("clickable",n.isClickable);addProperty("long_clickable",n.isLongClickable)
                    addProperty("editable",n.isEditable);addProperty("scrollable",n.isScrollable)
                    addProperty("focused",n.isFocused);addProperty("enabled",n.isEnabled)
                    addProperty("selected",n.isSelected);addProperty("checked",n.isChecked)
                    addProperty("checkable",n.isCheckable);addProperty("view_id",n.viewIdResourceName.orEmpty())
                    if(n.isEditable){
                        addProperty("showing_hint",n.isShowingHintText)
                        addProperty("selection_start",n.textSelectionStart)
                        addProperty("selection_end",n.textSelectionEnd)
                        add("input_actions",gson.toJsonTree(n.actionList.map{it.id}))
                    }
                    add("bounds",gson.toJsonTree(listOf(b.left,b.top,b.right,b.bottom)))
                })
            }
        }
        return true
    }
    data class Cursor(val node:AccessibilityNodeInfo,val path:List<Int>,var next:Int=0)
    val stack=java.util.ArrayDeque<Cursor>()
    try {
        if(visit(root,emptyList(),0))stack.addLast(Cursor(root,emptyList()))
        while(stack.isNotEmpty() && !truncated) {
            RequestDeadline.checkTime()
            val cursor=stack.peekLast()
            if(cursor.next>=cursor.node.childCount) {
                stack.removeLast()
                if(cursor.node!==root)cursor.node.recycle()
                continue
            }
            if(android.os.SystemClock.elapsedRealtime()-started>=maxMillis) {
                truncated=true;truncationReason="time";break
            }
            val i=cursor.next++
            val child=cursor.node.getChild(i) ?: continue
            var retained=false
            try {
                val path=cursor.path+i
                if(visit(child,path,path.size)){stack.addLast(Cursor(child,path));retained=true}
            } finally { if(!retained)child.recycle() }
        }
    } finally {
        while(stack.isNotEmpty()) {
            val cursor=stack.removeLast()
            if(cursor.node!==root)cursor.node.recycle()
        }
    }
    val token=java.util.UUID.randomUUID().toString()
    val geometry=windowGeometry(root,explicitDisplay)
    val frame=UiFrame(token,pkg,root.windowId,android.os.SystemClock.elapsedRealtime(),targets,hashUi(signatures.joinToString("|")),geometry.toString(),!truncated,secret,budget)
    return Pair(JsonObject().apply {
        addProperty("package",pkg);addProperty("window",root.windowId);addProperty("snapshot",token)
        addProperty("truncated",truncated);addProperty("sensitive_fields_omitted",secret)
        add("observation_stats",JsonObject().apply{
            addProperty("revision",3);add("budget",gson.toJsonTree(mapOf("max_depth" to maxDepth,"max_visited" to maxVisited,"max_targets" to maxTargets,"max_millis" to maxMillis,"editor_units" to budget.editorUnits)));addProperty("visited",visited);addProperty("visible_targets",targets.size)
            addProperty("max_depth_seen",deepest);addProperty("truncation_reason",truncationReason)
            addProperty("elapsed_ms",android.os.SystemClock.elapsedRealtime()-started)
        })
        add("geometry",geometry)
        add("nodes",nodes)
    },frame)
}
internal fun AccessibilityRuntime.targetAt(root:AccessibilityNodeInfo,path:List<Int>):AccessibilityNodeInfo? {
    var n=AccessibilityNodeInfo.obtain(root)
    for(i in path) {
        val c=n.getChild(i);n.recycle();if(c==null)return null;n=c
    }
    return n
}

// Page the existing immutable observation, preserving the original node IDs.
internal fun AccessibilityRuntime.observationPage(id:String?,data:JsonObject,p:JsonObject):CommandResponse {
    val all=data.getAsJsonArray("nodes")
    val offset=p.get("page_offset")?.asInt ?: 0
    val count=p.get("page_size")?.asInt ?: Int.MAX_VALUE
    if(offset<0 || offset>all.size() || count<=0)return CommandResponse.error(id,"Invalid page range")
    val page=JsonObject()
    for((key,value) in data.entrySet())if(key!="nodes")page.add(key,value)
    val nodes=com.google.gson.JsonArray()
    page.add("nodes",nodes)
    var bytes=gson.toJson(page).toByteArray(Charsets.UTF_8).size
    var next=offset
    while(next<all.size() && nodes.size()<count){
        RequestDeadline.checkTime()
        val node=all[next]
        val n=gson.toJson(node).toByteArray(Charsets.UTF_8).size+1
        // Match the existing 2 MiB client frame envelope, allowing JSON metadata overhead.
        if(bytes+n>1900000 && nodes.size()>0)break
        if(bytes+n>1900000)return CommandResponse.error(id,"Single observation node exceeds transport capacity")
        nodes.add(node);bytes+=n;next++
    }
    page.addProperty("page_offset",offset);page.addProperty("total_nodes",all.size())
    page.addProperty("has_more",next<all.size())
    if(next<all.size())page.addProperty("next_offset",next)
    val partial=data.get("truncated").asBoolean || next<all.size() || offset>0
    return CommandResponse.success(id,page,if(partial) ExecutionStatus.PARTIAL else ExecutionStatus.COMPLETED)
}
