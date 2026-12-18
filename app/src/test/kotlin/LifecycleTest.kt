package com.mobilemcp.pro.service

import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

class LifecycleTest {
    @Test fun interruptedWorkerReceiptUsesObservedProcessAbsenceWithoutInventingExit() {
        val receipt=com.google.gson.JsonParser.parseString(
            """{"state":"requested","worker_pid":10,"requested_at_ms":100,"processes":[{"pid":20,"exit_code":null,"signal":null,"local_exit_observed":false,"remote_effect":"not_verified"}]}"""
        ).asJsonObject
        assertNull(reconcileShutdownReceipt(receipt,200){it==20})
        val partial=reconcileShutdownReceipt(receipt,200){it==10}!!
        assertEquals("partial",partial["state"].asString)
        val complete=reconcileShutdownReceipt(partial,250){true}!!
        assertEquals("completed",complete["state"].asString)
        assertEquals(250L,complete["completed_at_ms"].asLong)
        val row=complete.getAsJsonArray("processes")[0].asJsonObject
        assertTrue(row["local_process_absent"].asBoolean)
        assertFalse(row["local_exit_observed"].asBoolean)
        assertTrue(row["exit_code"].isJsonNull)
        assertEquals("not_verified",row["remote_effect"].asString)
        assertEquals("requested",receipt["state"].asString)
    }

    @Test fun receiptRebootAndPidReuseUseIdentityNotExitCode() {
        val receipt=com.google.gson.JsonParser.parseString(
            """{"state":"partial","boot_id":"old","worker_pid":10,"worker_start_ticks":"111","processes":[{"pid":20,"start_ticks":"222","local_exit_observed":false,"remote_effect":"not_verified"}]}"""
        ).asJsonObject
        val reboot=reconcileShutdownReceipt(receipt,300,"new",startTicks={null}){false}!!
        assertEquals("completed",reboot["state"].asString)
        assertEquals("android_boot_identity_changed",reboot["verification"].asString)
        assertFalse(reboot.getAsJsonArray("processes")[0].asJsonObject["local_exit_observed"].asBoolean)
        val reused=reconcileShutdownReceipt(receipt,300,"old",startTicks={"999"}){false}!!
        assertEquals("completed",reused["state"].asString)
        assertNull(reconcileShutdownReceipt(receipt,300,"old",startTicks={if(it==10)"111" else "222"}){false})
        assertEquals("19",procStartTicks("5 (name with ) paren) "+(0..25).joinToString(" ")))
    }

    @Test fun moduleDiagnosticRecordsPackageNotPrivatePath() {
        assertEquals("@modelcontextprotocol/sdk/server/index.js",missingModuleName("Cannot find module '@modelcontextprotocol/sdk/server/index.js'"))
        assertEquals("optional-module",missingModuleName("Cannot find package 'optional-module'"))
        assertNull(missingModuleName("Cannot find module '/data/user/0/private/file.js'"))
        assertNull(missingModuleName("Cannot find module '../private'"))
        assertNull(missingModuleName("Cannot find module 'https://example.com/token'"))
    }

    @Test fun rdcDiagnosticsDistinguishToolDataFromNodeErrors() {
        val examples=listOf(
            """🔧 Received tool call abc: start_process {"command":"grep MODULE_NOT_FOUND"} metadata: {}""",
            """[DEBUG] Calling MCP tool: start_process args: {"command":"echo ERR_MODULE_NOT_FOUND"}""",
            """2026-12-17T01:51:41.729Z | start_process        | Arguments: {"command":"grep MODULE_NOT_FOUND"}""",
            """{"content":[{"text":"Cannot find module 'example'"}]}""",
            """✅ Tool call start_process completed:"""
        )
        examples.forEach { assertTrue(it,rdcToolTrafficLine(it)); assertFalse(it,isMissingModuleDiagnostic(it)) }
        assertFalse(isMissingModuleDiagnostic("grep MODULE_NOT_FOUND"))
        assertTrue(isMissingModuleDiagnostic("Error: Cannot find module '@modelcontextprotocol/sdk/server/index.js'"))
        assertTrue(isMissingModuleDiagnostic("Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'example'"))
        assertTrue(isMissingModuleDiagnostic("code: 'MODULE_NOT_FOUND',"))
        assertTrue(isMissingModuleDiagnostic("Error: Cannot find module '/private/example.js'"))
        assertNull(missingModuleName("Error: Cannot find module '/private/example.js'"))
    }

    @Test fun dnsDiagnosticIgnoresTimestampedToolTrafficAndRecognizesRealErrors() {
        val traffic=listOf(
            """[02:00:00] 🔧 Received tool call abc: start_process {"command":"echo ENOTFOUND"} metadata: {}""",
            """[02:00:00] [DEBUG] Calling MCP tool: start_process args: {"command":"echo Session restored"}""",
            """[02:00:00] {"content":[{"text":"Error: getaddrinfo ENOTFOUND example.com"}]}""",
            """[02:00:00] ✅ Tool call start_process completed:"""
        )
        traffic.forEach { assertTrue(it,rdcToolTrafficLine(it)); assertFalse(it,isRdcDnsDiagnostic(it)); assertNull(it,rdcConnectionPhase(it)) }
        assertFalse(isRdcDnsDiagnostic("grep ENOTFOUND"))
        assertFalse(isRdcDnsDiagnostic("echo Error: getaddrinfo ENOTFOUND example.com"))
        assertTrue(isRdcDnsDiagnostic("[02:00:00] Error: getaddrinfo ENOTFOUND example.com"))
        assertTrue(isRdcDnsDiagnostic("[02:00:00] - ❌ Device startup failed: getaddrinfo EAI_AGAIN example.com"))
        assertTrue(isRdcDnsDiagnostic("code: 'ENOTFOUND',"))
        assertTrue(isMissingModuleDiagnostic("[02:00:00] Error: Cannot find module 'example'"))
        assertEquals("authenticated",rdcConnectionPhase("[02:00:00]    - ✅ Session restored"))
        assertEquals("connected",rdcConnectionPhase("[02:00:01] ✅ Channel subscribed (recovered after 2 attempts)"))
        assertEquals("connected",rdcConnectionPhase("[02:00:01] ✅ Device ready:"))
        assertEquals("connected",rdcConnectionPhase("[02:00:01]    Status: Online"))
        assertEquals("reconnecting",rdcConnectionPhase("[02:00:00] ⚠️ Channel closed — state"))
        assertNull(rdcConnectionPhase("echo Status: Online"))
    }

    @Test fun terminalRecoveryMatchesObservedErrorTitlesNotHealthyTabs() {
        assertTrue(VmStartup.isTerminalErrorTitle("Trang web hiện không khả dụng"))
        assertTrue(VmStartup.isTerminalErrorTitle("Web page not available"))
        assertFalse(VmStartup.isTerminalErrorTitle("droid@localhost: ~"))
        assertFalse(VmStartup.isTerminalErrorTitle("18765 (sshd)"))
    }

    @Test fun terminalLauncherStateIsIndependentOfSshReachability() {
        val active = """
            ACTIVITY MANAGER SERVICES (dumpsys activity services)
              * ServiceRecord{9930f01 u0 com.android.virtualization.terminal/.VmLauncherService c:com.android.virtualization.terminal}
                app=ProcessRecord{e1b1440 10238:com.android.virtualization.terminal/u0a275}
                isForeground=true foregroundId=198736546
                startRequested=true delayedStop=false stopIfKilled=true callStart=true lastStartId=1
        """.trimIndent()
        assertTrue(VmStartup.isVmLauncherActive(active))
        val stale = active.replace("isForeground=true foregroundId=198736546","startForegroundCount=0")
        assertFalse(VmStartup.isVmLauncherActive(stale))
        assertTrue(VmStartup.isVmLauncherActive(stale.replace("startForegroundCount=0","startForegroundCount=1")))
        assertTrue(VmStartup.isVmLauncherActive(active.replace("isForeground=true","startForegroundCount=0\n    isForeground=true")))
        assertFalse(VmStartup.isVmLauncherActive(active.replace("startRequested=true","startRequested=false")))
        assertFalse(VmStartup.isVmLauncherActive(active.replace("app=ProcessRecord{","app=null #")))
        assertFalse(VmStartup.isVmLauncherActive("ACTIVITY MANAGER SERVICES (dumpsys activity services)"))
        assertFalse(VmStartup.isVmLauncherActive(active.replace(".VmLauncherService",".OtherService")))
    }

    @Test fun forceStopIsNotTaskRemovalOrPackageUpdate() {
        val pkg = "com.mobilemcp.pro"
        val requested = android.app.ApplicationExitInfo.REASON_USER_REQUESTED
        assertTrue(explicitForceStop(requested,"stop $pkg due to from process:25562",pkg))
        assertTrue(explicitForceStop(requested,"Force stop",pkg))
        assertFalse(explicitForceStop(requested,"remove task",pkg))
        assertFalse(explicitForceStop(android.app.ApplicationExitInfo.REASON_PACKAGE_UPDATED,"stop $pkg due to installPackageLI",pkg))
        assertFalse(explicitForceStop(requested,null,pkg))
    }

    @Test fun explicitStopWinsUntilANewStart() {
        assertTrue(ResumePolicy(true, false).allowed)
        assertFalse(ResumePolicy(true, true).allowed)
        assertFalse(ResumePolicy(false, false).allowed)
        assertFalse(ResumePolicy(false, true).allowed)
    }

    @Test fun rateLimitDoesNotConsumeCallbackRecovery() {
        assertEquals(CaptureFailure.INTERVAL, captureFailure(3))
        assertEquals(CaptureFailure.TIMEOUT, captureFailure(null))
        assertEquals(CaptureFailure.INTERNAL, captureFailure(1))
    }

    @Test fun unrelatedCaptureErrorsAreTerminal() {
        // Access denied, invalid display/window, protected content and unknown errors.
        for (code in listOf(2, 4, 5, 6, 999)) assertNull(captureFailure(code))
    }

    @Test fun successfulTransferHasOneOwner() {
        val released = mutableListOf<Int>()
        val capture = PendingCallback<Int> { released.add(it) }
        capture.deliver(1)
        capture.deliver(2)
        assertEquals(1, capture.take(0))
        capture.close()
        capture.deliver(3)
        assertEquals(listOf(2, 3), released)
    }

    @Test fun lateBufferIsReleasedAfterTimeout() {
        val released = mutableListOf<Int>()
        val capture = PendingCallback<Int> { released.add(it) }
        assertNull(capture.take(0))
        capture.deliver(42)
        assertEquals(listOf(42), released)
    }

    @Test fun unbindClosesReceivedButUnclaimedBufferExactlyOnce() {
        val released = mutableListOf<Int>()
        val capture = PendingCallback<Int> { released.add(it) }
        capture.deliver(42)
        capture.close()
        capture.close()
        assertNull(capture.take(0))
        assertEquals(listOf(42), released)
    }

    @Test fun unbindWakesBlockedWorker() {
        val capture = PendingCallback<Int> { fail() }
        val done = CountDownLatch(1)
        val worker = thread {
            assertNull(capture.take(30000))
            done.countDown()
        }
        capture.close()
        assertTrue(done.await(2, TimeUnit.SECONDS))
        worker.join()
    }

    @Test fun interruptedWorkerDoesNotLeakNewCallback() {
        val released = mutableListOf<Int>()
        val capture = PendingCallback<Int> { released.add(it) }
        val interrupted = CountDownLatch(1)
        val worker = thread {
            Thread.currentThread().interrupt()
            try { capture.take(1000) } catch (_: InterruptedException) { interrupted.countDown() }
        }
        worker.join()
        assertEquals(0L, interrupted.count)
        capture.deliver(1)
        assertEquals(listOf(1), released)
    }
}
