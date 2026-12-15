package com.mobilemcp.pro.service

import java.util.concurrent.TimeoutException

/** Scope only the current operation. Scheduled work has no inherited client deadline. */
internal object RequestDeadline {
    private val current = ThreadLocal<Long?>()
    fun value() = current.get()
    fun <T> run(end:Long?, block:()->T):T {
        val prior = value()
        current.set(listOfNotNull(end,prior).minOrNull())
        try { checkTime(); return block() }
        finally { if (prior == null) current.remove() else current.set(prior) }
    }
    fun checkTime() {
        if (Thread.currentThread().isInterrupted) throw InterruptedException()
        if (System.currentTimeMillis() >= (value() ?: Long.MAX_VALUE))
            throw TimeoutException("Request expired")
    }
    fun remaining(defaultMs:Long):Long {
        val end=value() ?: return defaultMs
        return (end-System.currentTimeMillis()).coerceIn(0L,defaultMs)
    }
    fun timeout(defaultMs:Int):Int {
        checkTime()
        val end=value() ?: return defaultMs
        return (end-System.currentTimeMillis()).coerceIn(1L,defaultMs.toLong()).toInt()
    }
}
