import android.net.LocalSocket;
import android.net.LocalSocketAddress;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
public final class LocalVideoStream {
 static LocalSocket connect(String name) throws Exception {
  long end=System.currentTimeMillis()+7000;
  while(System.currentTimeMillis()<end){
   LocalSocket s=new LocalSocket();
   try{s.connect(new LocalSocketAddress(name,LocalSocketAddress.Namespace.ABSTRACT));return s;}
   catch(IOException e){s.close();Thread.sleep(100);}
  }
  throw new IOException("socket unavailable");
 }
 public static void main(String[] args) throws Exception {
  try(LocalSocket video=connect(args[0]);LocalSocket control=connect(args[0]);Socket s=new Socket()){
   s.connect(new InetSocketAddress("127.0.0.1",Integer.parseInt(args[1])),3000);
   s.setTcpNoDelay(true);OutputStream out=s.getOutputStream();
   out.write(args[2].getBytes(StandardCharsets.US_ASCII));out.flush();
   // Only touch packets on this private session. No clipboard, power, key or arbitrary commands.
   Thread watcher=new Thread(()->{
    try{
     DataInputStream in=new DataInputStream(s.getInputStream());
     OutputStream dst=control.getOutputStream();byte[] packet=new byte[32];
     while(true){
      in.readFully(packet);
      if(packet[0]!=2 || (packet[1]!=0 && packet[1]!=1 && packet[1]!=2))throw new IOException("unsupported control");
      dst.write(packet);dst.flush();
     }
    }catch(Exception ignored){}finally{try{video.close();}catch(Exception ignored){}try{control.close();}catch(Exception ignored){}}
   });
   watcher.setDaemon(true);watcher.start();
   byte[] b=new byte[65536];InputStream in=video.getInputStream();
   for(int n;(n=in.read(b))>=0;){out.write(b,0,n);out.flush();}
  }
 }
}
