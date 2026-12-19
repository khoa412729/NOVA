package com.mobilemcp.pro.service

import org.junit.Assert.*
import org.junit.Test

class GuestAdbRestoreTest {
    private val token = "ab".repeat(32)
    private val id = "0123456789abcdef0123456789abcdef"
    private val created = 1797655200L
    // Shared with runtime/tests/test_guest_restore.py; checked against openssl dgst -hmac.
    private val vector = "9eaeca418737827d0e25462e666e38adc3b12144e394f7a1ee6e30e1343c3a29"

    private fun request(now: Long = created + 3, mac: String = vector, rid: String = id) =
        GuestAdbRestore.Request(rid, created, now, mac)

    @Test fun macMatchesTheGuestSigner() {
        assertEquals(vector, GuestAdbRestore.mac(token, id, created))
    }

    @Test fun onlyTheExactGuestLineParses() {
        assertEquals(request(), GuestAdbRestore.parse("$id $created ${created + 3} $vector\n"))
        for (bad in listOf(null, "", "  $created ${created + 3} $vector", "$id $created ${created + 3}",
                "${id.uppercase()} $created ${created + 3} $vector", "$id $created ${created + 3} $vector extra",
                "$id -1 ${created + 3} $vector"))
            assertNull(bad.toString(), GuestAdbRestore.parse(bad))
    }

    @Test fun verdictRequiresSignatureFreshnessAndFirstUse() {
        assertEquals("accepted", GuestAdbRestore.verdict(request(), token, emptyList()))
        assertEquals("accepted", GuestAdbRestore.verdict(request(now = created - 5), token, emptyList()))
        assertEquals("accepted", GuestAdbRestore.verdict(request(now = created + GuestAdbRestore.MAX_AGE_S), token, emptyList()))
        assertEquals("malformed", GuestAdbRestore.verdict(null, token, emptyList()))
        assertEquals("unauthenticated", GuestAdbRestore.verdict(request(), null, emptyList()))
        assertEquals("unauthenticated", GuestAdbRestore.verdict(request(), "cd".repeat(32), emptyList()))
        assertEquals("unauthenticated", GuestAdbRestore.verdict(request(mac = "0".repeat(64)), token, emptyList()))
        assertEquals("replayed", GuestAdbRestore.verdict(request(), token, listOf(id)))
        assertEquals("expired", GuestAdbRestore.verdict(request(now = created + GuestAdbRestore.MAX_AGE_S + 1), token, emptyList()))
        assertEquals("expired", GuestAdbRestore.verdict(request(now = created - 6), token, emptyList()))
    }

    @Test fun acknowledgementInterpolatesOnlyValidatedWords() {
        assertTrue(GuestAdbRestore.ack(id, "requested").contains("'$id' 'requested'"))
        assertTrue(GuestAdbRestore.ack("-", "malformed").contains("'-' 'malformed'"))
        for ((rid, result) in listOf("x'; rm -rf ~; '" to "requested", id to "Requested", id to "a b", "" to "expired"))
            assertThrows(IllegalArgumentException::class.java) { GuestAdbRestore.ack(rid, result) }
    }

    @Test fun acceptedIdsOutliveTheirValidityWindow() {
        val now = created + 1000
        // Appended in acceptance order, newest last, 10 s apart.
        val seen = (0 until 70).map { "%032x".format(it) to now - 10L * (69 - it) }
        assertEquals(seen.drop(6), GuestAdbRestore.retainSeen(seen, now))
        // Beyond the newest 64, an ID is kept only while it could still pass the age check.
        val burst = (0 until 80).map { "%032x".format(it) to now - 1L }
        assertEquals(burst, GuestAdbRestore.retainSeen(burst, now))
        val kept = GuestAdbRestore.retainSeen(seen, now)
        assertEquals(kept, GuestAdbRestore.decodeSeen(kept.joinToString(",") { "${it.first}:${it.second}" }))
        assertEquals(listOf(id to created), GuestAdbRestore.decodeSeen("bad,$id:$created,${id}x:1,:"))
        assertTrue(GuestAdbRestore.decodeSeen(null).isEmpty())
    }
}
