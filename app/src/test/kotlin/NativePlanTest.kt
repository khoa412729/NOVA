package com.mobilemcp.pro.service

import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test

class NativePlanTest {
    private fun obj(s:String) = JsonParser.parseString(s).asJsonObject

    @Test fun onlyObjectOrderIsIrrelevantToIdentity() {
        val plan=obj("""{"job_id":"a","steps":[{"b":2,"a":1},{"a":2}]}""")
        val equivalent=obj("""{"steps":[{"a":1,"b":2},{"a":2}],"job_id":"a"}""")
        val reordered=obj("""{"steps":[{"a":2},{"a":1,"b":2}],"job_id":"a"}""")
        assertEquals(jobDigest(plan),jobDigest(equivalent))
        assertNotEquals(jobDigest(plan),jobDigest(reordered))
        assertNotEquals(jobDigest(plan,true),jobDigest(equivalent,true))
    }

    @Test fun aTruncatedLabelCannotAuthorizeAnExactClick() {
        val frame=obj("""{"package":"example.app","truncated":false,"sensitive_fields_omitted":false,
            "geometry":{"window_bounds_verified":true,"display_id":42},"nodes":[
              {"text":"Open","text_complete":false,"enabled":true,"clickable":true}
            ]}""")
        val selector=obj("""{"package":"example.app","label":"Open","display_id":42}""")
        assertTrue(jobMatching(frame,selector,"click").isEmpty())
        frame.getAsJsonArray("nodes")[0].asJsonObject.addProperty("text_complete",true)
        assertEquals(1,jobMatching(frame,selector,"click").size)
        selector.addProperty("display_id",0)
        assertTrue(jobMatching(frame,selector,"click").isEmpty())
    }

    @Test fun managedTargetIsDistinctFromPhysicalReadback() {
        val plan=obj("""{"job_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","steps":[
            {"action":"set_text","text":"T","expected_before":"",
             "target":{"package":"example.app","view_id":"example.app:id/text"},
             "post":{"package":"example.app","view_id":"example.app:id/text","text_equals":"T","display_id":0}}
        ]}""")
        assertThrows(IllegalArgumentException::class.java) { jobValidate(plan) }
        plan.getAsJsonArray("steps")[0].asJsonObject.getAsJsonObject("post").remove("display_id")
        assertEquals(1,jobValidate(plan).size)
    }

    @Test fun onlyAMovedTargetIsReobservedBeforeDispatch() {
        for (moved in listOf("Node changed", "Node no longer exists", "Node not in observation",
                "Target observation changed", "Window geometry changed", "Screen changed or incomplete"))
            assertTrue(moved, jobStaleTarget(moved))
        for (final in listOf(null, "Editable target required", "Focused editor required",
                "No isolated display session", "Requested window unavailable", "Confirmation required"))
            assertFalse(final.toString(), jobStaleTarget(final))
    }
}
