package com.mobilemcp.pro.service
import com.mobilemcp.pro.model.ExecutionStatus.*
import org.junit.Assert.*
import org.junit.Test
class ExecutionOutcomeTest {
 @Test fun absent()=assertEquals(FAILED,jobExecutionStatus("NOT_FOUND",0))
 @Test fun restarted()=assertEquals(PARTIAL,jobExecutionStatus("INTERRUPTED",2))
 @Test fun cancelled()=assertEquals(FAILED,jobExecutionStatus("CANCELLED",0))
 @Test fun uncertain()=assertEquals(PENDING,jobExecutionStatus("OUTCOME_UNCERTAIN",1))
 @Test fun completed()=assertEquals(COMPLETED,jobExecutionStatus("DONE",1))
 @Test fun unverified()=assertEquals(PENDING,installExecutionStatus("SUCCESS",false))
 @Test fun missingReply()=assertEquals(PENDING,installExecutionStatus("UNKNOWN",false))
 @Test fun missingEvidence()=assertEquals(PENDING,installExecutionStatus("SUCCESS",null))
 @Test fun verified()=assertEquals(COMPLETED,installExecutionStatus("SUCCESS",true))
}
