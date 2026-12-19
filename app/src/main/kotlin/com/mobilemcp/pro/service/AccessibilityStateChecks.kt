package com.mobilemcp.pro.service

import android.view.accessibility.AccessibilityNodeInfo as Node

/** Observation consistency checks. No dispatch, retries or authorization decisions. */
internal fun observationMismatch(frame:UiFrame,token:String,actual:String,window:Int):String? =
    if(frame.token!=token||frame.pkg!=actual||frame.window!=window) "Target observation changed" else null
internal fun geometryMismatch(frame:UiFrame,geometry:String):String? =
    if(frame.geometry!=geometry) "Window geometry changed" else null
internal fun gestureFrameError(frame:UiFrame,fresh:UiFrame):String? =
    if(!fresh.complete||fresh.sensitive||!frame.complete||fresh.fingerprint!=frame.fingerprint) "Screen changed or incomplete" else null
internal fun AccessibilityRuntime.nodeStateError(n:Node,target:UiTarget,actual:String):String? =
    if(!n.refresh()||sensitive(n)||!n.isVisibleToUser||!n.isEnabled||n.packageName?.toString()!=actual||signature(n)!=target.signature) "Node changed" else null
/** Only movement: the same visible, enabled, non-sensitive node whose signature changed. */
internal fun AccessibilityRuntime.nodeMoved(n:Node,target:UiTarget,actual:String):Boolean =
    n.refresh()&&!sensitive(n)&&n.isVisibleToUser&&n.isEnabled&&n.packageName?.toString()==actual&&signature(n)!=target.signature
