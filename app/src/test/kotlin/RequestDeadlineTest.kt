package com.mobilemcp.pro.service
import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.TimeoutException

class RequestDeadlineTest {
 @Test fun noDeadlinePreservesWait()=assertEquals(5555L,RequestDeadline.remaining(5555L))
 @Test fun shorterWaitWins()=RequestDeadline.run(System.currentTimeMillis()+3000){
     assertEquals(10L,RequestDeadline.remaining(10))
 }
 @Test fun expiredWaitDoesNotBlock()=RequestDeadline.run(System.currentTimeMillis()+100){
     Thread.sleep(130)
     assertEquals(0L,RequestDeadline.remaining(5000))
 }
 @Test fun defaultTimeout()=assertEquals(15000,RequestDeadline.timeout(15000))
 @Test fun shortBudget()=RequestDeadline.run(System.currentTimeMillis()+3000){
     assertTrue(RequestDeadline.timeout(60000) in 1..3000)
 }
 @Test fun cannotExtend() {
     val t=System.currentTimeMillis()+5000
     RequestDeadline.run(t){RequestDeadline.run(t+9000){assertEquals(t,RequestDeadline.value())}}
     assertNull(RequestDeadline.value())
 }
 @Test fun expiresInFlight() {
     try {
         RequestDeadline.run(System.currentTimeMillis()+40){
             Thread.sleep(80)
             RequestDeadline.checkTime()
             fail("expired operation continued")
         }
     }catch(e:TimeoutException){assertNull(RequestDeadline.value())}
 }
 @Test fun noLeakAfterException() {
     runCatching { RequestDeadline.run(Long.MAX_VALUE){ error("failed") } }
     assertNull(RequestDeadline.value())
 }
}
