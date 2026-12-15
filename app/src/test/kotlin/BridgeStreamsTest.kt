package com.mobilemcp.pro.service
import org.junit.Assert.*
import org.junit.Test
import java.nio.file.Files
class BridgeStreamsTest {
 private fun test(block:(java.io.File)->Unit) {
  val base=Files.createTempDirectory("parts").toFile()
  try{block(base.resolve("bridge").apply{mkdir()});assertEquals(1,base.list()!!.size)}
  finally{base.deleteRecursively()}
 }
 private fun part(root:java.io.File,name:String?=null,text:String="abc",size:Long=3)=BridgeStreams.part(text.byteInputStream(),root,name,size)
 @Test fun repeated()=test{val a=part(it);val b=part(it);assertFalse(a.reused);assertTrue(b.reused);assertEquals(a.file,b.file);assertEquals(1,it.list()!!.size)}
 @Test fun different()=test{assertNotEquals(part(it).file,part(it,text="xyz").file)}
 @Test fun collision()=test{val a=part(it,"base.apk");assertTrue(runCatching{part(it,"base.apk","xyz")}.isFailure);assertEquals("abc",a.file.readText())}
 @Test fun shortEntry()=test{assertTrue(runCatching{part(it,size=4)}.isFailure);assertTrue(it.list()!!.isEmpty())}
 @Test fun staleCache()=test{val a=part(it);a.file.writeText("xyz");assertTrue(runCatching{part(it)}.isFailure)}
 @Test fun empty()=test{assertEquals(0L,part(it,text="",size=0).file.length())}
}
