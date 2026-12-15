package com.mobilemcp.pro.service
import org.junit.Test
import org.junit.Assert.*
class InstallEvidenceTest {
 @Test fun fresh()=assertTrue(confirmedReplacement(true,null,6,6,null,10))
 @Test fun sameVersionUpdated()=assertTrue(confirmedReplacement(true,6,6,6,9,10))
 @Test fun unchanged()=assertFalse(confirmedReplacement(true,6,6,6,10,10))
 @Test fun wrongVersion()=assertFalse(confirmedReplacement(true,5,5,6,9,10))
 @Test fun neverSubmitted()=assertFalse(confirmedReplacement(false,5,6,6,9,10))
 @Test fun missingTimestamp()=assertFalse(confirmedReplacement(true,6,6,6,null,10))
}
