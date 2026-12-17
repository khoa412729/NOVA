package com.mobilemcp.pro.service

import com.mobilemcp.pro.model.ExecutionStatus
import org.junit.Assert.*
import org.junit.Test

class BindingTest {
    @Test fun enabledButUnboundNeverAsksForSettings() {
        val r=RuntimeHealth.bindingFailure("transition",true)
        assertEquals("transition",r.id)
        assertFalse(r.success)
        assertEquals(ExecutionStatus.FAILED,r.status)
        assertEquals("Accessibility temporarily unavailable",r.error)
        val data = requireNotNull(r.data)
        assertEquals("ACCESSIBILITY_UNBOUND",data["code"].asString)
        assertTrue(data["enabled"].asBoolean)
        assertFalse(data["bound"].asBoolean)
        assertFalse(data["action_dispatched"].asBoolean)
    }

    @Test fun disabledIsExplicitAndUndispatched() {
        val r=RuntimeHealth.bindingFailure("off",false)
        assertEquals("off",r.id)
        assertFalse(r.success)
        assertTrue(r.error!!.contains("Settings"))
        val data = requireNotNull(r.data)
        assertEquals("ACCESSIBILITY_DISABLED",data["code"].asString)
        assertFalse(data["enabled"].asBoolean)
        assertFalse(data["bound"].asBoolean)
        assertFalse(data["action_dispatched"].asBoolean)
    }
}
