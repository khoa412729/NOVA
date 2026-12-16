package com.mobilemcp.pro.service

import com.google.gson.Gson
import org.junit.Assert.*
import org.junit.Test

class WindowGeometryTest {
    private val display = 61
    private val screen = listOf(0, 0, 720, 1280)
    private val stable = WindowGeometry(display, 42, 42, screen, screen, 720, 1280, 0)

    @Test fun missingWindowCannotCreateSecondaryFrame() {
        val missing = stable.copy(windowId = null, windowBounds = null)
        val geometry = missing.json(Gson())
        assertEquals(display, geometry["display_id"].asInt)
        assertFalse(geometry["window_bounds_verified"].asBoolean)
        assertFalse(geometry.has("window_bounds"))
        assertNull(stableObservation(display, missing, { fail("traversed missing window") }, { stable }))
    }

    @Test fun sameWindowIdOnAnotherDisplayIsNotAReplacement() {
        val physical = stable.copy(displayId = 0)
        assertFalse(physical.validFor(display))
        assertNull(stableObservation(display, stable, { "old frame" }, { physical }))
    }

    @Test fun wrongRootIdentityCannotBeVerified() {
        val stale = stable.copy(rootWindowId = 43)
        assertFalse(stale.validFor(display))
        assertFalse(stale.json(Gson())["window_bounds_verified"].asBoolean)
    }

    @Test fun emptyBoundsRemovedDisplayAndUnresolvedRotationAreTransient() {
        for (candidate in listOf(
            stable.copy(windowBounds = listOf(1, 2, 1, 3)),
            stable.copy(rootBounds = listOf(2, 2, 1, 3)),
            stable.copy(rootBounds = listOf(740, 0, 1420, 1200)),
            stable.copy(width = 0), stable.copy(height = 0), stable.copy(rotation = -1)
        )) assertFalse(candidate.validFor(display))
    }

    @Test fun partialAndFloatingWindowsUseTheirActualBounds() {
        val floating = stable.copy(windowBounds = listOf(10, 20, 650, 900),
            rootBounds = listOf(-1, 10, 540, 880))
        assertTrue(floating.validFor(display))
        val frame = stableObservation(display, floating, { floating.json(Gson()) }, { floating.copy() })
        assertEquals(display, frame!!["display_id"].asInt)
        assertTrue(frame["window_bounds_verified"].asBoolean)
        assertEquals(10, frame["window_bounds"].asJsonArray[0].asInt)
    }

    @Test fun disappearanceDuringTraversalDiscardsSample() {
        assertNull(stableObservation(display, stable, { "old frame" }, { null }))
    }

    @Test fun transitionCannotSpliceNewGeometryOntoOldNodes() {
        for (next in listOf(
            stable.copy(windowId = 43, rootWindowId = 43),
            stable.copy(windowBounds = listOf(0, 1, 720, 1280)),
            stable.copy(rootBounds = listOf(1, 0, 720, 1280)),
            stable.copy(rotation = 1), stable.copy(width = 1280, height = 720)
        )) {
            assertNull(stableObservation(display, stable, { "old nodes" }, { next }))
            assertEquals("new nodes", stableObservation(display, next, { "new nodes" }, { next }))
        }
    }

    @Test fun physicalRootOnlyReadsRemainAvailable() {
        val active = stable.copy(displayId = 0, windowId = null, windowBounds = null)
        val result = stableObservation(0, active, { "physical" }, { error("unexpected resample") })
        assertEquals("physical", result)
        assertFalse(active.json(Gson())["window_bounds_verified"].asBoolean)
    }
}
