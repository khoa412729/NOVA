package com.mobilemcp.pro.service

import com.google.gson.*

/** Existing observation and selector matching. */
internal fun jobActualText(n: JsonObject): String? =
    if(jobBool(n,"showing_hint")==true) "" else jobStr(n,"text")
internal fun jobMatching(frame: JsonObject, sel: JsonObject, actionable: String?): List<JsonObject> {
    if(jobBool(frame,"truncated")!=false || jobBool(frame,"sensitive_fields_omitted")!=false) return emptyList()
    if(jobStr(frame,"package")!=jobPackageName(sel)) return emptyList()
    val geo=frame.getAsJsonObject("geometry") ?: return emptyList()
    val display=geo.get("display_id")?.asInt ?: return emptyList()
    if((if(sel.has("display_id")) display!=jobDisplay(sel) else display<=0) ||
        jobBool(geo,"window_bounds_verified")!=true) return emptyList()
    val vid=jobStr(sel,"view_id"); val label=jobStr(sel,"label"); val text=jobStr(sel,"text_equals")
    return frame.getAsJsonArray("nodes").map { it.asJsonObject }.filter { n ->
        (vid==null || jobStr(n,"view_id")==vid) &&
        (label==null || (label==jobStr(n,"text") && jobBool(n,"text_complete")!=false) ||
            (label==jobStr(n,"description") && jobBool(n,"description_complete")!=false)) &&
        (text==null || (jobActualText(n)==text && jobBool(n,"text_complete")!=false &&
            (jobBool(n,"editable")==true || jobBool(n,"text_complete")==true))) &&
        (actionable==null || jobBool(n,"enabled")==true) &&
        (actionable!="click" || jobBool(n,"clickable")==true) &&
        (actionable!="set_text" || jobBool(n,"editable")==true)
    }
}

/** Pre-dispatch rejections of a target that moved or refreshed after it was observed. */
internal const val STALE_RETRY_MARGIN_MS = 250L
private val jobStaleTargetErrors = setOf("Node changed", "Node no longer exists", "Node not in observation",
    "Target observation changed", "Window geometry changed", "Screen changed or incomplete")
internal fun jobStaleTarget(error: String?): Boolean = error in jobStaleTargetErrors
