package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.File;
public class LiteRtLmProbe extends Activity {
 static final String TAG="POCO_AI_LITERTLM";
 static native int runNative(String model,String cache,String backend);
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — LiteRT-LM native C API");setContentView(tv);new Thread(()->{
 try{System.loadLibrary("litert-lm");System.loadLibrary("poco_litertlm_jni");
 File model=new File(getFilesDir(),"Qwen3-0.6B_dynamic_wi4b32_afp32.litertlm");
 Log.i(TAG,"model_bytes="+model.length());
 for(String backend:new String[]{"cpu","gpu"}){try{File cache=new File(getCacheDir(),"litertlm-"+backend);cache.mkdirs();Log.i(TAG,"run "+backend+" status="+runNative(model.getAbsolutePath(),cache.getAbsolutePath(),backend));}catch(Throwable x){Log.e(TAG,"backend="+backend+" ERROR",x);}}
 }catch(Throwable x){Log.e(TAG,"load ERROR",x);}
 Log.i(TAG,"LITERTLM_ALL_DONE");}).start();}
}

