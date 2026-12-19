package com.mobilemcp.pro.service

import android.content.Context
import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * Lets the enrolled Debian guest ask POCO to re-enable Wireless debugging while
 * the guest has no ADB route. Only after the owner delegates it; otherwise an
 * owner's "off" stays off. Read on the existing guest observation tick over the
 * enrolled guest shell; no listener or scheduler.
 *
 * The guest writes "<id> <created> <mac>" with mac = HMAC-SHA256 over
 * "poco-adb-restore|<id>|<created>" keyed by the API token, the same authority
 * as the explicit connectivity restore. Each request is claimed by rename
 * (single use), checked for replay and age on the guest clock, and answered
 * with a durable acknowledgement file.
 */
internal object GuestAdbRestore {
    const val MAX_AGE_S = 120L
    private const val SKEW_S = 5L
    private const val SEEN_KEEP = 16
    private val line = Regex("""([0-9a-f]{32}) ([0-9]{1,12}) ([0-9]{1,12}) ([0-9a-f]{64})""")

    data class Request(val id: String, val created: Long, val now: Long, val mac: String)

    fun parse(stdout: String?): Request? =
        stdout?.trim()?.let { line.matchEntire(it) }?.destructured?.let { (id, created, now, mac) ->
            Request(id, created.toLong(), now.toLong(), mac)
        }

    fun mac(token: String, id: String, created: Long): String =
        Mac.getInstance("HmacSHA256").run {
            init(SecretKeySpec(token.toByteArray(Charsets.UTF_8), "HmacSHA256"))
            doFinal("poco-adb-restore|$id|$created".toByteArray(Charsets.UTF_8))
        }.joinToString("") { "%02x".format(it.toInt() and 255) }

    fun verdict(request: Request?, token: String?, seen: Collection<String>): String = when {
        request == null -> "malformed"
        token == null || !token.matches(Regex("[0-9a-f]{64}")) -> "unauthenticated"
        !MessageDigest.isEqual(mac(token, request.id, request.created).toByteArray(), request.mac.toByteArray()) ->
            "unauthenticated"
        request.id in seen -> "replayed"
        request.now - request.created !in -SKEW_S..MAX_AGE_S -> "expired"
        else -> "accepted"
    }

    private fun prefs(c: Context) = c.getSharedPreferences("wireless_adb_connection", Context.MODE_PRIVATE)

    private val config = """
        root="${'$'}{XDG_CONFIG_HOME:-${'$'}HOME/.config}"
        cfg="${'$'}root/poco-release"
        if [ ! -d "${'$'}cfg" ]; then cfg="${'$'}root/nova-release"; fi
    """.trimIndent()

    // Claim by rename so that a request is consumed once, whatever its verdict.
    internal val claim = "set -eu\n" + config + "\n" + """
        f="${'$'}cfg/adb-restore.request"
        [ -f "${'$'}f" ] || exit 3
        claim="${'$'}cfg/adb-restore.claim.${'$'}${'$'}"
        mv "${'$'}f" "${'$'}claim"
        id=; created=; mac=
        read -r id created mac < "${'$'}claim" || true
        rm -f "${'$'}claim"
        printf '%s %s %s %s\n' "${'$'}id" "${'$'}created" "${'$'}(date +%s)" "${'$'}mac"
    """.trimIndent()

    // Only validated hex and fixed verdict words are interpolated.
    internal fun ack(id: String, result: String): String {
        require(id.matches(Regex("[0-9a-f]{32}|-")) && result.matches(Regex("[a-z_]{1,32}")))
        return "set -eu\n" + config + "\n" + """
            umask 077
            tmp="${'$'}(mktemp "${'$'}cfg/adb-restore.ack.XXXXXX")"
            printf 'id=%s\nresult=%s\nnow=%s\n' '$id' '$result' "${'$'}(date +%s)" > "${'$'}tmp"
            mv "${'$'}tmp" "${'$'}cfg/adb-restore.ack"
        """.trimIndent()
    }

    private fun exec(c: Context, command: String) = runCatching {
        RequestDeadline.run(System.currentTimeMillis() + 12000) {
            EmbeddedRdc.handle(c, NativeCapabilities.objectOf("action" to "exec", "command" to command))
        }
    }.getOrNull()

    fun observe(c: Context) {
        if (!Connectivity.guestRestoreDelegated(c) || !Connectivity.guestRestoreApplies(c)) return
        val claimed = exec(c, claim) ?: return
        if (claimed.get("exit_code")?.asInt != 0) return
        val request = parse(claimed.get("stdout")?.takeUnless { it.isJsonNull }?.asString)
        val p = prefs(c)
        val seen = p.getString("guest_restore_seen", "").orEmpty().split(',').filter { it.isNotEmpty() }
        val token = c.getSharedPreferences("local_pilot", Context.MODE_PRIVATE).getString("token", null)
        var result = verdict(request, token, seen)
        if (result == "accepted") {
            p.edit().putString("guest_restore_seen", (seen + request!!.id).takeLast(SEEN_KEEP).joinToString(","))
                .commit()
            result = Connectivity.handle(c, NativeCapabilities.objectOf("action" to "restore"))
                .get("last_restore")?.asString?.takeIf { it.matches(Regex("[a-z_]{1,32}")) } ?: "requested"
        }
        val id = request?.id ?: "-"
        p.edit().putString("guest_restore_last", "$id $result").apply()
        exec(c, ack(id, result))
    }
}
