package com.mobilemcp.pro.service

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** A result has exactly one owner, even if its callback races timeout or unbind. */
internal class PendingCallback<T : Any>(private val release: (T) -> Unit) : AutoCloseable {
    private val ready = CountDownLatch(1)
    private var closed = false
    private var value: T? = null

    fun deliver(result: T) {
        val accepted = synchronized(this) {
            if (closed || value != null) false else {
                value = result
                ready.countDown()
                true
            }
        }
        if (!accepted) release(result)
    }

    fun take(millis: Long): T? {
        try {
            if (!ready.await(millis, TimeUnit.MILLISECONDS)) return null
            return synchronized(this) {
                closed = true
                value.also { value = null }
            }
        } finally {
            close()
        }
    }

    override fun close() {
        val discarded = synchronized(this) {
            closed = true
            ready.countDown()
            value.also { value = null }
        }
        if (discarded != null) release(discarded)
    }
}
