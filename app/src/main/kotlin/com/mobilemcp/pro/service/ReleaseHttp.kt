package com.mobilemcp.pro.service
import java.net.HttpURLConnection
import java.net.URL
import com.google.gson.*

internal object ReleaseHttp {
    private const val CONNECT_MS=15000
    private const val READ_MS=60000
    private const val RETRIES=2
    private const val BACKOFF_MS=250
    fun request(address: String): HttpURLConnection {
        val url = URL(address)
        require(url.protocol == "https" || url.protocol == "http")
        return (url.openConnection() as HttpURLConnection).apply {
            connectTimeout = RequestDeadline.timeout(CONNECT_MS)
            readTimeout = RequestDeadline.timeout(READ_MS)
            setRequestProperty("User-Agent", "DroidPilot-ApplicationLifecycle")
            instanceFollowRedirects = true
        }
    }
    fun json(address: String): JsonElement {
        var attempt=0
        while(true){
            val conn=request(address)
            try{
                return conn.inputStream.bufferedReader().use{JsonParser.parseReader(it)}
            }catch(e:java.io.IOException){
                val transient=e is java.net.SocketTimeoutException || e is java.net.ConnectException || e is java.net.SocketException
                if(!transient || attempt>=RETRIES || Thread.currentThread().isInterrupted)throw e
                attempt++
            }finally{conn.disconnect()}
            Thread.sleep(RequestDeadline.timeout(BACKOFF_MS*attempt).toLong())
        }
    }
}
