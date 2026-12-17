package com.mobilemcp.pro.service

import android.content.Context
import com.google.gson.JsonObject
import com.google.gson.JsonArray
import java.io.File
import java.security.MessageDigest
import java.util.zip.ZipFile

/** Bundled, inert APK fixture for local archive and package metadata diagnostics. */
internal object EmbeddedSplitFixture {
    const val ASSET="fixtures/split-fixture.apks"
    const val PACKAGE="local.nova.splitfixture"
    fun inspect(c:Context):JsonObject{
        val dir=File(c.cacheDir,"split-fixture").apply{mkdirs()}
        val archive=File(dir,"fixture.apks")
        c.assets.open(ASSET).use{input->archive.outputStream().use{input.copyTo(it)}}
        fun digest(f:File)=MessageDigest.getInstance("SHA-256").digest(f.readBytes()).joinToString(""){"%02x".format(it)}
        val parts=JsonArray()
        val expected=c.assets.open("fixtures/split-fixture-index.json").bufferedReader().use{com.google.gson.JsonParser.parseReader(it).asJsonObject}
        var baseVersion:Long?=null
        var valid=true
        try{
            ZipFile(archive).use{zip->
                for(name in listOf("base.apk","split_feature_test.apk")){
                    val entry=zip.getEntry(name)?:error("Missing $name")
                    val part=File(dir,name)
                    zip.getInputStream(entry).use{input->part.outputStream().use{input.copyTo(it)}}
                    val apk=c.packageManager.getPackageArchiveInfo(part.absolutePath,0)
                    if(name=="base.apk")baseVersion=apk?.longVersionCode
                    val hashMatches=digest(part)==expected.get(name)?.asString
                    val hasManifest=ZipFile(part).use{it.getEntry("AndroidManifest.xml")!=null}
                    if(!hashMatches || !hasManifest || (name=="base.apk" && (apk==null || apk.packageName!=PACKAGE)))valid=false
                    parts.add(JsonObject().apply{
                        addProperty("entry",name)
                        addProperty("size",part.length())
                        addProperty("sha256",digest(part))
                        addProperty("package",apk?.packageName)
                        addProperty("version_code",apk?.longVersionCode)
                        addProperty("parsed_as_standalone",apk!=null)
                        addProperty("sha256_matches_bundled_index",hashMatches)
                        addProperty("contains_android_manifest",hasManifest)
                    })
                }
            }
            return JsonObject().apply{
                addProperty("embedded",true)
                addProperty("asset",ASSET)
                addProperty("package",PACKAGE)
                addProperty("version_code",baseVersion)
                addProperty("archive_sha256",digest(archive))
                add("parts",parts)
                addProperty("outcome_verified",valid && parts.size()==2)
                addProperty("verification_scope","Bundled archive integrity and base metadata; split is not a standalone APK")
                addProperty("installed_version_code",try{c.packageManager.getPackageInfo(PACKAGE,0).longVersionCode}catch(_:Exception){null})
                addProperty("requires_separate_install_for_inspection",false)
            }
        }finally{dir.deleteRecursively()}
    }
}
