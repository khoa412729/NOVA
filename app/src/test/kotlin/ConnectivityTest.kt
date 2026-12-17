package com.mobilemcp.pro.service

import org.junit.Assert.*
import org.junit.Test

class ConnectivityTest {
    private val cold = ConnectivityPolicy(true, true, true, false, true, false)

    @Test fun restoresPairedColdStartOnce() {
        assertTrue(cold.restore)
        assertFalse(cold.copy(pending = false).restore)
        assertFalse(cold.copy(wireless = true).restore)
        assertFalse(cold.copy(wireless = null).restore)
        assertFalse(cold.copy(wifi = false).restore)
    }

    @Test fun explicitOptOutWins() {
        for (policy in listOf(cold.copy(enabled = false), cold.copy(pairedReconnect = false))) {
            assertFalse(policy.restore)
            assertFalse(policy.warmShell)
        }
    }

    @Test fun onlyRefreshAnOutstandingColdRequestOnce() {
        val stale = cold.copy(wireless = true, pending = false)
        assertTrue(stale.shouldRefresh("requested", false, false))
        assertTrue(stale.shouldRefresh("verified", false, false))
        assertFalse(stale.shouldRefresh("verified", true, false))
        assertFalse(stale.shouldRefresh("verified", false, true))
        for (phase in listOf("none", "off", "rearming", "refresh_requested", "denied"))
            assertFalse(stale.shouldRefresh(phase, false, false))
        for (policy in listOf(cold, stale.copy(wireless = null), stale.copy(wifi = false),
                stale.copy(enabled = false), stale.copy(pairedReconnect = false), stale.copy(shell = true)))
            assertFalse(policy.shouldRefresh("requested", false, false))
        assertFalse(stale.shouldRefresh("requested", true, false))
        assertFalse(stale.shouldRefresh("requested", false, true))
    }

    @Test fun existingBinderDoesNotNeedAnotherActivation() {
        assertTrue(cold.warmShell)
        assertFalse(cold.copy(shell = true).warmShell)
    }
}
