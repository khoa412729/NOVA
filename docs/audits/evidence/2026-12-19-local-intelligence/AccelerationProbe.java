package local.poco.research;
import android.app.Activity;import android.os.Bundle;import android.util.Log;import android.widget.TextView;
public class AccelerationProbe extends Activity {
 static native String add(); static native String fc();static native String opencl();static native String vulkan();
 void rec(String s){for(String line:s.split("\n"))Log.i("POCO_AI_ACCEL",line);runOnUiThread(()->((TextView)findViewById(101)).append(s+"\n"));}
 public void onCreate(Bundle b){super.onCreate(b);TextView v=new TextView(this);v.setId(101);setContentView(v);new Thread(()->{
 rec("UID="+android.os.Process.myUid()+" PID="+android.os.Process.myPid());
 try{GpuProbe.main(new String[0]);rec("GLES_DONE");}catch(Throwable t){rec("GLES_ERROR="+t);}
 try{System.loadLibrary("nnapi_add");rec("ADD\n"+add());}catch(Throwable t){rec("ADD_ERROR="+t);}
 try{System.loadLibrary("nnapi_fc");rec("FC\n"+fc());}catch(Throwable t){rec("FC_ERROR="+t);}
 try{System.loadLibrary("opencl_probe");rec("OPENCL\n"+opencl());}catch(Throwable t){rec("OPENCL_ERROR="+t);}
 try{System.loadLibrary("vulkan_probe");rec("VULKAN\n"+vulkan());}catch(Throwable t){rec("VULKAN_ERROR="+t);}
 rec("ALL_DONE");
 }).start();}
}
