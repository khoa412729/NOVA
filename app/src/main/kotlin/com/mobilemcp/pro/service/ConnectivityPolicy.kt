package com.mobilemcp.pro.service

/** Restore once per boot or Wi-Fi return. A manual off on a live network stays off. */
internal data class ConnectivityPolicy(
    val enabled: Boolean, val pairedReconnect: Boolean, val wifi: Boolean,
    val wireless: Boolean?, val pending: Boolean, val shell: Boolean
) {
    val restore get() = enabled && pairedReconnect && wifi && wireless == false && pending
    // One corrective cycle per recovery episode, including a previously verified connection.
    fun shouldRefresh(phase: String, native: Boolean, companion: Boolean) =
        phase in setOf("requested", "verified") && enabled && pairedReconnect && wifi && wireless == true &&
            !shell && !native && !companion

    val warmShell get() = enabled && pairedReconnect && !shell
}
