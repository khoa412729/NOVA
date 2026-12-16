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

    @Test fun existingBinderDoesNotNeedAnotherActivation() {
        assertTrue(cold.warmShell)
        assertFalse(cold.copy(shell = true).warmShell)
    }
}
