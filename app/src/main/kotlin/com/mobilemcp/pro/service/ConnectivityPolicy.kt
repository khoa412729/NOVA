package com.mobilemcp.pro.service

/** Restore once per boot or Wi-Fi return. A manual off on a live network stays off. */
internal data class ConnectivityPolicy(
    val enabled: Boolean, val pairedReconnect: Boolean, val wifi: Boolean,
    val wireless: Boolean?, val pending: Boolean, val shell: Boolean
) {
    val restore get() = enabled && pairedReconnect && wifi && wireless == false && pending
    // Only one corrective cycle after a full discovery timeout on our own request.
    fun shouldRefresh(phase: String, native: Boolean, companion: Boolean) =
        phase == "requested" && enabled && pairedReconnect && wifi && wireless == true &&
            !shell && !native && !companion

    val warmShell get() = enabled && pairedReconnect && !shell
}
