package com.mobilemcp.pro.shell;

import android.net.LocalSocket;
import android.net.LocalSocketAddress;
import java.io.*;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;
import java.util.zip.ZipFile;

/** Reuse the existing scrcpy secondary-display backend under the already-authorized
 * embedded shell. Only the new display is rendered; frames are discarded locally. */
public final class SecondaryDisplayMain {
    private static LocalSocket connect(String name) throws Exception {
        long end = android.os.SystemClock.elapsedRealtime() + 12000;
        while (android.os.SystemClock.elapsedRealtime() < end) {
            LocalSocket s = new LocalSocket();
            try { s.connect(new LocalSocketAddress(name, LocalSocketAddress.Namespace.ABSTRACT)); return s; }
            catch (IOException e) { s.close(); Thread.sleep(100); }
        }
        throw new IOException("Display socket unavailable");
    }
    private static void close(LocalSocket s) { try { s.close(); } catch (IOException ignored) {} }
    // scrcpy's fixed-length inject-touch-event message. The owner pipe is private
    // to the authenticated shell. No socket listener or clipboard forwarding.
    private static void consumeInput(LocalSocket control, boolean touch) throws IOException {
        if (!touch) {
            while (System.in.read() != -1) {}
            return;
        }
        DataInputStream in = new DataInputStream(System.in);
        OutputStream out = control.getOutputStream();
        byte[] packet = new byte[32];
        while (true) {
            in.readFully(packet);
            if (packet[0] != 2 || packet[1] < 0 || packet[1] > 2)
                throw new IOException("Unsupported touch message");
            out.write(packet);
            out.flush();
        }
    }
    public static void main(String[] args) throws Exception {
        boolean touch = args.length == 3 && "touch".equals(args[2]);
        File jar = File.createTempFile("poco-secondary-", ".jar", new File("/data/local/tmp"));
        try {
            try (ZipFile apk = new ZipFile(args[0])) {
                var entry = apk.getEntry("assets/secondary-display/scrcpy-server.jar");
                if (entry == null) throw new IOException("Secondary display asset unavailable");
                try (InputStream in = apk.getInputStream(entry); OutputStream out = new FileOutputStream(jar)) {
                    byte[] b = new byte[65536]; int n;
                    while ((n = in.read(b)) != -1) out.write(b, 0, n);
                }
            }
            if (!jar.setReadOnly()) throw new IOException("Display asset permissions");
            String scid = "0" + UUID.randomUUID().toString().replace("-", "").substring(0, 7);
            ProcessBuilder pb = new ProcessBuilder("/system/bin/app_process", "/",
                "com.genymobile.scrcpy.Server", "5.1", "scid="+scid,
                "log_level=info", "tunnel_forward=true", "audio=false", "control=true",
                "raw_stream=true", "new_display="+args[1], "max_fps=5",
                "video_bit_rate=500000", "clipboard_autosync=false", "power_on=false",
                "vd_system_decorations=false", "cleanup=false");
            pb.environment().put("CLASSPATH", jar.getAbsolutePath());
            Process server = pb.redirectErrorStream(true).start();
            Thread hook = new Thread(() -> { server.destroy(); jar.delete(); });
            Runtime.getRuntime().addShutdownHook(hook);
            try {
                Thread log = new Thread(() -> {
                    Pattern id = Pattern.compile("New display:.*\\(id=(\\d+)\\)");
                    try (BufferedReader in = new BufferedReader(new InputStreamReader(server.getInputStream()))) {
                        String line;
                        while ((line = in.readLine()) != null) {
                            var match = id.matcher(line);
                            if (match.find()) {
                                // The server has loaded its dex. Unlink its private staging copy
                                // now, including when a later package replacement kills this owner.
                                jar.delete();
                                System.out.println("DISPLAY_ID=" + match.group(1) + (touch ? " TOUCH" : ""));
                                System.out.flush();
                            }
                        }
                    } catch (IOException ignored) {}
                }, "poco-secondary-log");
                log.setDaemon(true); log.start();
                try (LocalSocket video = connect("scrcpy_"+scid); LocalSocket control = connect("scrcpy_"+scid)) {
                    // Closing the Binder-owned stdin tears down the display.
                    Thread owner = new Thread(() -> {
                        try { consumeInput(control, touch); }
                        catch (IOException ignored) {}
                        finally { close(video); close(control); }
                    }, "poco-secondary-owner");
                    owner.setDaemon(true); owner.start();
                    // Do not record or forward video. Captures select this surface on demand.
                    InputStream frames = video.getInputStream();
                    byte[] discard = new byte[65536];
                    while (frames.read(discard) != -1) {}
                }
            } finally {
                server.destroy();
                if (!server.waitFor(3, TimeUnit.SECONDS)) server.destroyForcibly();
                try { Runtime.getRuntime().removeShutdownHook(hook); } catch (IllegalStateException ignored) {}
            }
        } finally { jar.delete(); }
    }
}
