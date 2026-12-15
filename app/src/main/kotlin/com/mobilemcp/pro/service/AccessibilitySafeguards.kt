package com.mobilemcp.pro.service

/** Existing UI authorization and privacy predicates, independent of dispatch. */
internal fun isNavigationAction(action:String)=action in setOf("back","home","recents","notifications","quick_settings")
private fun systemUiNavigation(actual:String,action:String,effect:String)=
    actual=="com.android.systemui" && action=="click" && effect=="navigate"
internal fun platformInteractionError(actual:String,action:String,effect:String,capture:Boolean):String? {
    val platformSurface=actual in setOf("com.android.systemui","com.android.permissioncontroller","com.google.android.permissioncontroller","com.android.packageinstaller","com.google.android.packageinstaller")
    val semanticScroll=action in setOf("scroll_forward","scroll_backward","scroll_up","scroll_down","scroll_left","scroll_right")
    return if(platformSurface && (capture || !(isNavigationAction(action) || semanticScroll || systemUiNavigation(actual,action,effect))))
        "Protected platform interaction: use the Android authorization flow" else null
}
internal fun sensitiveFrameError(frame:UiFrame):String? =
    if(frame.sensitive) "Sensitive window" else null
internal fun captureFrameError(fresh:UiFrame):String? =
    if(fresh.sensitive||!fresh.complete) "Cannot verify non-sensitive capture" else null
internal fun actionAuthorizationError(effect:String,confirmed:()->Boolean):String? =
    if(effect in setOf("send","delete","purchase")&&!confirmed()) "Explicit action authorization required" else null
internal fun coordinateIntentError(effect:String):String? =
    if(effect!="navigate") "Coordinate gesture requires navigation intent" else null
internal fun systemUiTargetError(actual:String,action:String,effect:String,resourceId:String?):String? =
    if(systemUiNavigation(actual,action,effect) && resourceId !in setOf("com.android.systemui:id/settings_button","com.android.systemui:id/qs_expand_button"))
        "Protected SystemUI target: use Android authorization flow" else null
internal fun actionEffectError(action:String,effect:String,label:String):String? =
    if(action in setOf("click","long_click")&&effect !in setOf("send","delete","purchase")&&
        Regex("""(^|\s)(gửi|send|xóa|xoá|delete|empty trash|dọn sạch|mua|buy|pay|thanh toán|chuyển tiền)(\s|$|[,.:])""").containsMatchIn(label)) "Explicit effect required" else null
