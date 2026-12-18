package com.mobilemcp.pro.service

import org.junit.Assert.*
import org.junit.Test

class InputObservationTest {
    @Test fun partialObservationDoesNotSplitASurrogatePair() {
        val text = "Việt😀語"
        assertEquals("Việt", text.observationPrefix(5))
        assertEquals("Việt😀", text.observationPrefix(6))
        assertEquals(text, text.observationPrefix(Int.MAX_VALUE))
        assertEquals("", "😀".observationPrefix(1))
    }

    @Test fun rejectSelectionsInsideUnicodeScalars() {
        val text = "A😀B"
        assertTrue(text.isEditorBoundary(0))
        assertTrue(text.isEditorBoundary(1))
        assertFalse(text.isEditorBoundary(2))
        assertTrue(text.isEditorBoundary(3))
        assertTrue(text.isEditorBoundary(text.length))
        assertFalse(text.isEditorBoundary(-1))
        assertFalse(text.isEditorBoundary(5))
    }

    @Test fun reportedBudgetUsesTheAppliedValues() {
        val budget = ObservationBudget(maxVisited=401, maxMillis=9123L, editorUnits=4097)
        assertEquals(401, budget.fields().getValue("max_visited"))
        assertEquals(9123L, budget.fields().getValue("max_millis"))
        assertEquals(4097, budget.fields().getValue("editor_units"))
    }
}
