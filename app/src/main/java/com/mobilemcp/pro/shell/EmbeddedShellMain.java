package com.mobilemcp.pro.shell;

import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import java.lang.reflect.Method;
import android.os.ParcelFileDescriptor;
import android.content.pm.PackageInfo;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * In-APK shell worker, launched by DroidPilot's already authorized ADB client.
 * Binder delivery pattern inspired by RikkaApps/Shizuku (Apache-2.0).
 * No dependency on Shizuku Manager, its permission database or its server.
 */
public final class EmbeddedShellMain extends Binder {
    public static final String DESCRIPTOR = "com.mobilemcp.pro.shell.EmbeddedShell";
    private final int ownerUid;
    private final String apkPath;
    private final Set<java.lang.Process> children = ConcurrentHashMap.newKeySet();
    EmbeddedShellMain(int uid, String apkPath) { ownerUid = uid; this.apkPath = apkPath; attachInterface(null, DESCRIPTOR); }

    @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags) throws RemoteException {
        if (code < FIRST_CALL_TRANSACTION || code > FIRST_CALL_TRANSACTION + 4)
            return super.onTransact(code, data, reply, flags);
        if (Binder.getCallingUid() != ownerUid) throw new SecurityException("DroidPilot owner UID required");
        data.enforceInterface(DESCRIPTOR);
        try {
            Bundle result = new Bundle();
            if (code == FIRST_CALL_TRANSACTION) {
                result.putInt("uid", Process.myUid());
                result.putInt("pid", Process.myPid());
                result.putInt("protocol", 2);
            } else if (code == FIRST_CALL_TRANSACTION + 1) {
                String name = data.readString();
                Class<?> sm = Class.forName("android.os.ServiceManager");
                IBinder service = (IBinder) sm.getMethod("checkService", String.class).invoke(null, name);
                result.putString("name", name);
                result.putBoolean("alive", service != null && service.pingBinder());
                if (service != null) result.putString("descriptor", service.getInterfaceDescriptor());
                result.putInt("caller_uid", Process.myUid());
            } else if (code == FIRST_CALL_TRANSACTION + 2) {
                // Native Binder API call, not a shell parsing of pm/dumpsys output.
                String pkg = data.readString();
                Class<?> sm = Class.forName("android.os.ServiceManager");
                IBinder service = (IBinder) sm.getMethod("checkService", String.class).invoke(null, "package");
                Class<?> pm = Class.forName("android.content.pm.IPackageManager");
                Object iface = Class.forName("android.content.pm.IPackageManager$Stub")
                    .getMethod("asInterface", IBinder.class).invoke(null, service);
                PackageInfo info;
                try {
                    info = (PackageInfo) pm.getMethod("getPackageInfo", String.class, long.class, int.class)
                        .invoke(iface, pkg, 0L, ownerUid / 100000);
                } catch (NoSuchMethodException old) {
                    info = (PackageInfo) pm.getMethod("getPackageInfo", String.class, int.class, int.class)
                        .invoke(iface, pkg, 0, ownerUid / 100000);
                }
                result.putBoolean("found", info != null);
                if (info != null) {
                    result.putString("package", info.packageName);
                    result.putLong("version_code", info.getLongVersionCode());
                    result.putString("version_name", info.versionName);
                }
            } else if (code == FIRST_CALL_TRANSACTION + 4) {
                for (java.lang.Process child : children) child.destroyForcibly();
                reply.writeNoException();
                reply.writeBundle(result);
                new Thread(() -> System.exit(0), "shell-stop").start();
                return true;
            } else {
                // App-private process API. Transfer streams through Binder file descriptors.
                String[] argv = data.createStringArray();
                boolean mergeError = data.dataAvail() == 0 || data.readInt() != 0;
                int rows = data.dataAvail() >= 8 ? data.readInt() : 0;
                int cols = data.dataAvail() >= 4 ? data.readInt() : 0;
                java.io.File pty = rows > 0 && cols > 0 ? extractPtyHost() : null;
                if (pty != null) {
                    String[] wrapped = new String[argv.length + 3];
                    wrapped[0] = pty.getAbsolutePath(); wrapped[1] = Integer.toString(rows); wrapped[2] = Integer.toString(cols);
                    System.arraycopy(argv, 0, wrapped, 3, argv.length); argv = wrapped;
                }
                java.lang.Process child;
                try { child = new ProcessBuilder(argv).redirectErrorStream(mergeError).start(); }
                catch (Exception e) { if (pty != null) pty.delete(); throw e; }
                children.add(child);
                ParcelFileDescriptor[] output = ParcelFileDescriptor.createPipe();
                ParcelFileDescriptor[] input = ParcelFileDescriptor.createPipe();
                ParcelFileDescriptor[] errors = mergeError ? null : ParcelFileDescriptor.createPipe();
                Thread out = new Thread(() -> {
                    try (java.io.InputStream from = child.getInputStream();
                         java.io.OutputStream to = new ParcelFileDescriptor.AutoCloseOutputStream(output[1])) {
                        copy(from, to);
                    } catch (java.io.IOException ignored) {}
                }, "shell-stdout");
                Thread in = new Thread(() -> {
                    try (java.io.InputStream from = new ParcelFileDescriptor.AutoCloseInputStream(input[0]);
                         java.io.OutputStream to = child.getOutputStream()) {
                        copy(from, to);
                    } catch (java.io.IOException ignored) {}
                }, "shell-stdin");
                out.start(); in.start();
                if (errors != null) new Thread(() -> {
                    try (java.io.InputStream from = child.getErrorStream();
                         java.io.OutputStream to = new ParcelFileDescriptor.AutoCloseOutputStream(errors[1])) {
                        copy(from, to);
                    } catch (java.io.IOException ignored) {}
                }, "shell-stderr").start();
                new Thread(() -> {
                    try { child.waitFor(); } catch (InterruptedException ignored) {}
                    finally { children.remove(child); if (pty != null) pty.delete(); try { input[0].close(); } catch (java.io.IOException ignored) {} }
                }, "shell-child-reap").start();
                result.putBinder("process", new ChildHandle(child, ownerUid));
                result.putParcelable("stdout", output[0]);
                result.putParcelable("stdin", input[1]);
                if (errors != null) result.putParcelable("stderr", errors[0]);
                try {
                    reply.writeNoException();
                    reply.writeBundle(result);
                } finally {
                    output[0].close(); input[1].close(); if (errors != null) errors[0].close();
                }
                return true;
            }
            reply.writeNoException();
            reply.writeBundle(result);
        } catch (Exception e) {
            reply.writeException(new IllegalStateException(e.toString()));
        }
        return true;
    }

    private java.io.File extractPtyHost() throws Exception {
        try (java.util.zip.ZipFile apk = new java.util.zip.ZipFile(apkPath)) {
            for (String abi : android.os.Build.SUPPORTED_ABIS) {
                java.util.zip.ZipEntry entry = apk.getEntry("assets/terminal/pty-host-" + abi);
                if (entry == null) continue;
                java.io.File f = java.io.File.createTempFile("droidpilot-pty-", ".bin", new java.io.File("/data/local/tmp"));
                try {
                    try (java.io.InputStream in = apk.getInputStream(entry);
                         java.io.OutputStream out = new java.io.FileOutputStream(f)) { copy(in, out); }
                    android.system.Os.chmod(f.getAbsolutePath(), 0500);
                    return f;
                } catch (Exception e) { f.delete(); throw e; }
            }
        }
        throw new UnsupportedOperationException("No PTY host for device ABI");
    }

    private static void copy(java.io.InputStream from, java.io.OutputStream to) throws java.io.IOException {
        byte[] buf = new byte[16384]; int n;
        while ((n = from.read(buf)) != -1) { to.write(buf, 0, n); to.flush(); }
    }
    public static final String CHILD_DESCRIPTOR = DESCRIPTOR + ".Process";
    private static final class ChildHandle extends Binder {
        private final java.lang.Process child;
        private final int owner;
        ChildHandle(java.lang.Process child, int owner) {
            this.child = child; this.owner = owner; attachInterface(null, CHILD_DESCRIPTOR);
        }
        @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags) throws RemoteException {
            if (code < FIRST_CALL_TRANSACTION || code > FIRST_CALL_TRANSACTION + 2)
                return super.onTransact(code, data, reply, flags);
            if (Binder.getCallingUid() != owner) throw new SecurityException("DroidPilot owner UID required");
            data.enforceInterface(CHILD_DESCRIPTOR);
            try {
                Bundle result = new Bundle();
                if (code == FIRST_CALL_TRANSACTION + 2) child.destroy();
                if (code == FIRST_CALL_TRANSACTION + 1) result.putInt("exit_code", child.waitFor());
                result.putBoolean("alive", child.isAlive());
                if (!child.isAlive()) result.putInt("exit_code", child.exitValue());
                reply.writeNoException(); reply.writeBundle(result);
            } catch (Exception e) { reply.writeException(new IllegalStateException(e.toString())); }
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        int ownerUid = Integer.parseInt(args[0]);
        String nonce = args[1];
        String authority = args[2];
        Looper.prepareMainLooper();
        EmbeddedShellMain server = new EmbeddedShellMain(ownerUid, args[3]);
        Class<?> amType = Class.forName("android.app.IActivityManager");
        Object am = Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null);
        int user = ownerUid / 100000;
        Object holder = amType.getMethod("getContentProviderExternal", String.class, int.class, IBinder.class, String.class)
            .invoke(am, authority, user, null, authority);
        if (holder == null) throw new IllegalStateException("Owner provider unavailable");
        Bundle response;
        try {
            Object provider = holder.getClass().getField("provider").get(holder);
            Bundle payload = new Bundle();
            payload.putString("nonce", nonce);
            payload.putBinder("server", server);
            Class<?> attribution = Class.forName("android.content.AttributionSource");
            Class<?> builderType = Class.forName("android.content.AttributionSource$Builder");
            Object builder = builderType.getConstructor(int.class).newInstance(Process.myUid());
            builderType.getMethod("setPackageName", String.class).invoke(builder, "com.android.shell");
            Object source = builderType.getMethod("build").invoke(builder);
            Method call = Class.forName("android.content.IContentProvider").getMethod("call", attribution, String.class, String.class, String.class, Bundle.class);
            response = (Bundle) call.invoke(provider, source, authority, "attach", null, payload);
        } finally {
            amType.getMethod("removeContentProviderExternal", String.class, IBinder.class).invoke(am, authority, null);
        }
        IBinder owner = response == null ? null : response.getBinder("owner");
        if (owner == null) throw new SecurityException("Owner did not accept Binder");
        owner.linkToDeath(() -> { for (java.lang.Process child : server.children) child.destroy(); System.exit(0); }, 0);
        Looper.loop();
    }
}
