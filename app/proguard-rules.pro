-keep class com.mobilemcp.pro.** { *; }
-keep class org.java_websocket.** { *; }
-dontwarn org.slf4j.**

# Conscrypt compatibility adapters for pre-Android-5 runtimes (minSdk 30).
-dontwarn com.android.org.conscrypt.SSLParametersImpl
-dontwarn org.apache.harmony.xnet.provider.jsse.SSLParametersImpl
