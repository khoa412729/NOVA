package com.mobilemcp.pro.service
import org.junit.Test
import org.junit.Assert.assertEquals
class JournalRecoveryTest {
 @Test fun beforeDispatch()=assertEquals("INTERRUPTED",recoveredJobState("PREPARED",1,2,1))
 @Test fun dispatching()=assertEquals("OUTCOME_UNCERTAIN",recoveredJobState("DISPATCHING",0,1,0))
 @Test fun awaiting()=assertEquals("OUTCOME_UNCERTAIN",recoveredJobState("AWAITING_POST",1,2,1))
 @Test fun complete()=assertEquals("DONE",recoveredJobState("VERIFIED",2,2,2))
 @Test fun missingReceipt()=assertEquals("INTERRUPTED",recoveredJobState("VERIFIED",2,2,1))
 @Test fun incomplete()=assertEquals("INTERRUPTED",recoveredJobState("VERIFIED",1,2,1))
}
