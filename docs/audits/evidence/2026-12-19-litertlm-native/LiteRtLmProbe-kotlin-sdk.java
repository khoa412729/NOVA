package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import com.google.ai.edge.litertlm.*;
import java.io.File;
public class LiteRtLmProbe extends Activity {
 static final String TAG="POCO_AI_LITERTLM";
 static void rec(String s){Log.i(TAG,s);}
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — LiteRT-LM CPU and GPU");setContentView(tv);new Thread(()->{
  for(Backend backend:new Backend[]{new Backend.CPU(),new Backend.GPU()}){try{test(backend);}catch(Throwable x){Log.e(TAG,"backend="+backend+" ERROR "+x,x);}}
  rec("LITERTLM_ALL_DONE");
 }).start();}
 void test(Backend backend)throws Exception{
  File model=new File(getFilesDir(),"Qwen3-0.6B_dynamic_wi4b32_afp32.litertlm");rec("backend="+backend+" model_bytes="+model.length());
  EngineConfig cfg=new EngineConfig(model.getAbsolutePath(),backend,null,null,1024,null,getCacheDir().getAbsolutePath());
  long t=SystemClock.elapsedRealtimeNanos();
  try(Engine engine=new Engine(cfg)){
    engine.initialize();rec("backend="+backend+" init_ms="+((SystemClock.elapsedRealtimeNanos()-t)/1e6));
    String[] prompts={"Return exactly the number 42, with no extra text. /no_think","Trả lời bằng một từ: thủ đô Việt Nam là gì? /no_think"};
    for(int i=0;i<prompts.length;i++){
      try(Conversation conv=engine.createConversation(new ConversationConfig())){
       t=SystemClock.elapsedRealtimeNanos();Message answer=conv.sendMessage(prompts[i]);rec("backend="+backend+" prompt="+i+" total_ms="+((SystemClock.elapsedRealtimeNanos()-t)/1e6)+" response="+answer);
       try{rec("backend="+backend+" benchmark="+conv.getBenchmarkInfo());}catch(Throwable x){rec("benchmark unavailable "+x);}
      }
    }
  }
 }
}

