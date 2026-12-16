package com.mobilemcp.pro.service

import com.google.gson.Gson
import com.google.gson.JsonObject

/** Immutable values copied before Android recycles the window and its root. */
internal data class WindowGeometry(
    val displayId: Int,
    val windowId: Int?,
    val rootWindowId: Int,
    val windowBounds: List<Int>?,
    val rootBounds: List<Int>,
    val width: Int,
    val height: Int,
    val rotation: Int
) {
    private fun List<Int>.nonEmpty() = size == 4 && this[0] < this[2] && this[1] < this[3]
    private val verified get() = windowId == rootWindowId && rootWindowId >= 0 &&
        windowBounds?.nonEmpty() == true

    fun validFor(requested: Int): Boolean {
        if (displayId != requested) return false
        // Physical accessibility can still expose an active root without a window list.
        if (requested == 0) return true
        if (!verified || width <= 0 || height <= 0 || rotation < 0 || !rootBounds.nonEmpty()) return false
        val w = windowBounds ?: return false
        // A moving window need not fill the screen. A completely off-screen root
        // is not a usable secondary observation during an activity transition.
        return maxOf(0, w[0], rootBounds[0]) < minOf(width, w[2], rootBounds[2]) &&
            maxOf(0, w[1], rootBounds[1]) < minOf(height, w[3], rootBounds[3])
    }

    fun json(gson: Gson) = JsonObject().apply {
        add("root_bounds", gson.toJsonTree(rootBounds))
        if (verified) add("window_bounds", gson.toJsonTree(windowBounds))
        addProperty("window_bounds_verified", verified)
        addProperty("display_id", displayId)
        addProperty("rotation", rotation)
        add("display_size", gson.toJsonTree(listOf(width, height)))
    }
}

/** A recheck may reject the sample but must never supply replacement geometry. */
internal fun <T> stableObservation(
    display: Int,
    before: WindowGeometry,
    read: () -> T,
    recheck: () -> WindowGeometry?
): T? {
    if (!before.validFor(display)) return null
    val sample = read()
    if (display != 0 && before != recheck()) return null
    return sample
}
