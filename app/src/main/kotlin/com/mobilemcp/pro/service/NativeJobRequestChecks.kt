package com.mobilemcp.pro.service

import com.google.gson.*

/** Existing request schema and authorization validation. */
internal fun jobStr(o: JsonObject, k: String): String? =
    o.get(k)?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isString }?.asString
internal fun jobBool(o: JsonObject, k: String): Boolean? =
    o.get(k)?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean }?.asBoolean
internal fun jobNumber(o: JsonObject, k: String, default: Long): Long {
    val e=o.get(k) ?: return default
    require(e.isJsonPrimitive && e.asJsonPrimitive.isNumber)
    return e.asString.toLong().also { require(it > 0 && it < Long.MAX_VALUE / 2) }
}
internal fun jobChild(o: JsonObject, k: String): JsonObject =
    o.get(k)?.takeIf { it.isJsonObject }?.asJsonObject ?: throw IllegalArgumentException(k)
internal fun jobId(p: JsonObject): String =
    jobStr(p, "job_id")?.takeIf { it.matches(Regex("[a-f0-9]{32}")) }
        ?: throw IllegalArgumentException("job_id")
internal fun jobPackageName(o: JsonObject): String =
    jobStr(o,"package")?.takeIf { it.matches(Regex("[A-Za-z0-9_.]{3,160}")) }
        ?: throw IllegalArgumentException("package")
internal fun jobDisplay(o: JsonObject): Int {
    if (!o.has("display_id")) return 0
    val v=o.get("display_id")
    require(v.isJsonPrimitive && v.asJsonPrimitive.isNumber)
    return v.asString.toInt().also { require(it>=0) }
}
internal fun jobSelector(o: JsonObject) {
    jobPackageName(o); jobDisplay(o)
    val vid=jobStr(o,"view_id"); val label=jobStr(o,"label")
    require(!vid.isNullOrBlank() || !label.isNullOrBlank())
    if(o.has("text_equals")) require(jobStr(o,"text_equals")!=null)
}
internal val jobActions = setOf("open","click","set_text","assert")
internal fun jobValidate(p: JsonObject): List<JsonObject> {
    jobId(p); jobNumber(p,"budget_ms",60000)
    val arr=p.getAsJsonArray("steps") ?: throw IllegalArgumentException("steps")
    require(arr.size()>0)
    val steps=arr.map { it.asJsonObject }
    for(s in steps) {
        val kind=jobStr(s,"action")
        require(kind in jobActions)
        jobNumber(s,"timeout_ms",5000)
        val post=jobChild(s,"post"); jobSelector(post)
        when(kind) {
            "open" -> { jobPackageName(s); jobDisplay(s) }
            "click","set_text" -> {
                val target=jobChild(s,"target");jobSelector(target)
                if(kind=="click") {
                    val effect=jobStr(s,"effect")
                    require(effect in setOf("navigate","edit","copy","send","delete","purchase"))
                    if(effect in setOf("send","delete","purchase")) require(jobBool(s,"confirmed")==true)
                } else {
                    require(jobStr(s,"expected_before")!=null && jobStr(s,"text")!=null)
                    require(jobPackageName(target)==jobPackageName(post) && jobDisplay(target)==jobDisplay(post))
                    require(jobStr(target,"view_id")==jobStr(post,"view_id") && jobStr(target,"label")==jobStr(post,"label"))
                    require(jobStr(post,"text_equals")==jobStr(s,"text"))
                }
            }
        }
    }
    return steps
}
