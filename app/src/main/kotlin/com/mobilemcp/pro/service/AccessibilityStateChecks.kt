package com.mobilemcp.pro.service

import android.view.accessibility.AccessibilityNodeInfo as Node

/** Observation consistency checks. No dispatch, retries or authorization decisions. */
internal fun observationMismatch(frame:UiFrame,token:String,actual:String,window:Int):String? =
    if(frame.token!=token||frame.pkg!=actual||frame.window!=window) "Target observation changed" else null
internal fun geometryMismatch(frame:UiFrame,geometry:String):String? =
    if(frame.geometry!=geometry) "Window geometry changed" else null
internal fun gestureFrameError(frame:UiFrame,fresh:UiFrame):String? =
    if(!fresh.complete||fresh.sensitive||!frame.complete||fresh.fingerprint!=frame.fingerprint) "Screen changed or incomplete" else null
/** One refresh. Null when current; otherwise the rejection and whether the node only moved. */
internal fun AccessibilityRuntime.nodeStateError(n:Node,target:UiTarget,actual:String):Pair<String,Boolean>? {
    if(!n.refresh()||sensitive(n)||!n.isVisibleToUser||!n.isEnabled||n.packageName?.toString()!=actual)
        return "Node changed" to false
    if(signature(n)==target.signature) return null
    return "Node changed" to (nodeState(n)==target.state)
}
