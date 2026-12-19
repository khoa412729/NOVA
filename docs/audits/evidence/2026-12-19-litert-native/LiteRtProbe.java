package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import com.google.ai.edge.litert.*;
import java.util.*;
import java.io.File;
public class LiteRtProbe extends Activity {
 static final String TAG="POCO_AI_LITERT";
 static void rec(String s){Log.i(TAG,s);}
 static void fail(String s,Throwable x){Log.e(TAG,s+" ERROR "+x+" cause="+x.getCause(),x);}
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — LiteRT CPU / GPU / NPU");setContentView(tv);new Thread(()->{
  for(Accelerator acc:new Accelerator[]{Accelerator.CPU,Accelerator.GPU,Accelerator.NPU}){try{test(acc);}catch(Throwable x){fail(acc.toString(),x);}}
  rec("LITERT_ALL_DONE");
 }).start();}
 void test(Accelerator acc)throws Exception{
  String dir=getApplicationInfo().nativeLibraryDir;rec("backend="+acc+" nativeLibDir="+dir+" contents="+Arrays.toString(new File(dir).list()));
  Map<Environment.Option,String> opts=new HashMap<>();opts.put(Environment.Option.CompilerPluginLibraryDir,dir);opts.put(Environment.Option.DispatchLibraryDir,dir);
  long start=SystemClock.elapsedRealtimeNanos();
  try(Environment env=Environment.create(this,opts)){
   rec("backend="+acc+" available="+env.getAvailableAccelerators()+" env_ms="+((SystemClock.elapsedRealtimeNanos()-start)/1e6));
   CompiledModel.Options options=new CompiledModel.Options(acc);start=SystemClock.elapsedRealtimeNanos();
   try(CompiledModel model=CompiledModel.create(getAssets(),"add.tflite",options,env)){
    rec("backend="+acc+" compile_ms="+((SystemClock.elapsedRealtimeNanos()-start)/1e6));
    List<TensorBuffer> in=model.createInputBuffers(),out=model.createOutputBuffers();
    try{
     float[] x=new float[192];for(int i=0;i<x.length;i++)x[i]=(i%11-5)*.25f;
     rec("backend="+acc+" buffers="+in.size()+"/"+out.size());
     for(int k=0;k<8;k++){
      in.get(0).writeFloat(x);long t=SystemClock.elapsedRealtimeNanos();model.run(in,out);float[] y=out.get(0).readFloat();double ms=(SystemClock.elapsedRealtimeNanos()-t)/1e6;float max=0;if(y.length!=x.length)throw new IllegalStateException("wrong output size "+y.length);for(int i=0;i<y.length;i++)max=Math.max(max,Math.abs(y[i]-3*x[i]));rec("backend="+acc+" run="+k+" ms="+ms+" size="+y.length+" max_error="+max);
     }
    }finally{for(TensorBuffer tb:in)tb.close();for(TensorBuffer tb:out)tb.close();}
   }
  }
 }
}

