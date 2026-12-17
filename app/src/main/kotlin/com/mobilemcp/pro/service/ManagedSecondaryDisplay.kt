package com.mobilemcp.pro.service

import android.content.Context
import android.hardware.display.DisplayManager
import android.os.ParcelFileDescriptor
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Lifecycle owner of the existing isolated-display backend. No physical-display fallback. */
internal object ManagedSecondaryDisplay {
    private data class Session(val id: Int, val process: EmbeddedShell.RemoteProcess)
    private val sessions = java.util.concurrent.ConcurrentHashMap<String,Session>()
    private val generation = java.util.concurrent.atomic.AtomicLong(0)
    private val ownership=Any()
    const val ANDROID = "android"
    // Notification/status reads must never wait on a starting display or a closing Binder.
    fun peekId(c:Context,key:String):Int? = sessions[key]?.id?.takeIf {
        c.getSystemService(DisplayManager::class.java).getDisplay(it)!=null
    }
    internal fun requestedDisplay(explicit:Int?,managed:Int?):Int? = explicit ?: managed
    internal fun primaryPackage(raw:String):String? {
        var main=false
        for(line in raw.lineSequence()) {
            if(line.trimStart().startsWith("Display #")) main=line.trimStart().startsWith("Display #0 ")
            if(main && line.contains("topResumedActivity="))
                return Regex("""\bu\d+ ([\w.]+)/""").find(line)?.groupValues?.get(1)
        }
        return null
    }
    internal fun shell(c:Context,args:List<String>):String = EmbeddedShell.spawn(c,args).use { p ->
        p.stdin.close()
        val output=ParcelFileDescriptor.AutoCloseInputStream(p.stdout).bufferedReader().use { it.readText() }
        check(p.waitFor()==0) { "Android rejected display operation" }
        output
    }
    internal fun parseId(line:String):Int? = Regex("^DISPLAY_ID=(\\d+)$").matchEntire(line)
        ?.groupValues?.get(1)?.toIntOrNull()?.takeIf { it>0 }
    private fun alive(c:Context,s:Session) = runCatching {
        s.process.status().getBoolean("alive") &&
            c.getSystemService(DisplayManager::class.java).getDisplay(s.id)!=null
    }.getOrDefault(false)
    private fun release(s:Session) {
        runCatching { s.process.stdin.close() }
        runCatching {
            val end = android.os.SystemClock.elapsedRealtime()+4000
            while(s.process.status().getBoolean("alive") && android.os.SystemClock.elapsedRealtime()<end)
                Thread.sleep(50)
            if(s.process.status().getBoolean("alive")) s.process.terminate()
        }
        runCatching { s.process.close() }
    }
    @Synchronized fun id(c:Context,key:String):Int? {
        val s=sessions[key] ?: return null
        if(alive(c,s)) return s.id
        sessions.remove(key)
        release(s)
        return null
    }
    @Synchronized fun ensure(c:Context,key:String):Int {
        id(c,key)?.let { return it }
        require(ConnectionForegroundService.policy(c).allowed) { "NOVA disconnected" }
        c.assets.open("secondary-display/scrcpy-server.jar").close()
        val epoch=generation.get()
        val apk=c.applicationInfo.sourceDir
        val child=EmbeddedShell.spawn(c,listOf("/system/bin/env","CLASSPATH=$apk",
            "/system/bin/app_process","/system/bin","com.mobilemcp.pro.shell.SecondaryDisplayMain",apk,
            if(key==ANDROID) "2756x1268/520" else "480x800/160"))
        val ready=CountDownLatch(1)
        val found=java.util.concurrent.atomic.AtomicInteger(0)
        Thread({
            try {
                ParcelFileDescriptor.AutoCloseInputStream(child.stdout).bufferedReader().useLines { lines ->
                    lines.forEach { line -> parseId(line)?.let { found.compareAndSet(0,it);ready.countDown() } }
                }
            } finally { ready.countDown() }
        },"nova-secondary-output").apply{isDaemon=true;start()}
        try {
            check(ready.await(RequestDeadline.remaining(18000),TimeUnit.MILLISECONDS)) { "Display startup timeout" }
            val display=found.get()
            val s=Session(display,child)
            val deadline=android.os.SystemClock.elapsedRealtime()+RequestDeadline.remaining(2000)
            while(display>0 && !alive(c,s) && android.os.SystemClock.elapsedRealtime()<deadline) Thread.sleep(50)
            check(display>0 && alive(c,s)) { "Secondary display unavailable" }
            synchronized(ownership) {
                check(ConnectionForegroundService.policy(c).allowed && epoch==generation.get()) { "NOVA disconnected" }
                sessions[key]=s
            }
            return display
        } catch(e:Exception) {
            release(Session(found.get(),child))
            throw e
        }
    }
    /** Android's authorized shell starts the exported activity on the owned, nonzero display. */
    @Synchronized fun launch(c:Context,key:String,pkg:String,componentArgs:List<String>):Int {
        val previous=id(c,key)
        val primary=primaryPackage(shell(c,listOf("/system/bin/dumpsys","activity","activities")))
        check(primary!=pkg) { "Target is already active on the physical display" }
        val display=ensure(c,key)
        try {
            RequestDeadline.checkTime()
            check(ConnectionForegroundService.policy(c).allowed)
            val output=shell(c,listOf("/system/bin/am","start","--display",display.toString())+componentArgs)
            check(output.lineSequence().none { it.trimStart().startsWith("Error:",true) ||
                it.trimStart().startsWith("Exception",true) }) { "Android rejected secondary launch" }
            check(primaryPackage(shell(c,listOf("/system/bin/dumpsys","activity","activities")))!=pkg) {
                "Android placed the target on the physical display"
            }
            return display
        } catch(e:Exception) {
            if(previous==null) close(key)
            throw e
        }
    }
    fun navigate(c:Context,display:Int,key:String):Boolean {
        require(display>0 && c.getSystemService(DisplayManager::class.java).getDisplay(display)!=null)
        val code=when(key) {
            "back" -> "KEYCODE_BACK"
            "home" -> "KEYCODE_HOME"
            "recents","recent" -> "KEYCODE_APP_SWITCH"
            else -> return false
        }
        RequestDeadline.checkTime()
        shell(c,listOf("/system/bin/input","keyboard","-d",display.toString(),"keyevent",code))
        return true
    }
    fun close(key:String,wait:Boolean=true) {
        if(wait) synchronized(this) { sessions.remove(key)?.let(::release) }
        else sessions.remove(key)?.let { Thread({release(it)},"nova-display-release").start() }
    }
    fun closeAll(wait:Boolean=true) {
        val owned=synchronized(ownership) {
            generation.incrementAndGet()
            sessions.values.toList().also { sessions.clear() }
        }
        if(wait) {
            owned.forEach(::release)
            // An in-flight creation observes the invalidated generation and releases itself.
            synchronized(this) { Unit }
        } else owned.forEach { s -> Thread({release(s)},"nova-display-release").start() }
    }
}
