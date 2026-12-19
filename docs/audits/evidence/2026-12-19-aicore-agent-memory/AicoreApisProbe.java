package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import kotlin.coroutines.*;
import kotlin.coroutines.intrinsics.IntrinsicsKt;
import com.google.mlkit.genai.decision.*;
import com.google.mlkit.genai.decision.java.DecisionMakerFutures;
import com.google.mlkit.genai.embedding.EmbeddingGeneration;
import com.google.mlkit.genai.embedding.EmbeddingModel;
import com.google.mlkit.genai.embedding.EmbeddingOptions;
import com.google.mlkit.genai.embedding.EmbeddingMetadata;
import com.google.mlkit.genai.embedding.EmbeddingRequest;
import com.google.mlkit.genai.embedding.EmbeddingResult;
import com.google.mlkit.genai.embedding.TaskConfig;

public class AicoreApisProbe extends Activity {
  static final String TAG="POCO_AI_APIS";
  static void rec(String s){Log.i(TAG,s);}
  static void fail(String stage,Throwable t){rec(stage+" ERROR "+t+" cause="+t.getCause());Log.e(TAG,stage,t);}
  interface SuspendCall<T>{Object call(Continuation<? super T> c);}
  static <T>T await(SuspendCall<T> f,int secs) throws Exception {
    return kotlinx.coroutines.BuildersKt.<T>runBlocking(EmptyCoroutineContext.INSTANCE,(scope,cont)->kotlinx.coroutines.TimeoutKt.<T>withTimeout(secs*1000L,(inner,c)->f.call(c),cont));
  }
  public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — Decisions / Embeddings");setContentView(tv);new Thread(()->{try{decisions();}catch(Throwable t){fail("decision",t);}try{embeddings();}catch(Throwable t){fail("embedding",t);}rec("ALL_DONE");}).start();}
  static void decisions(){for(int stage:new int[]{ModelReleaseStage.STABLE,ModelReleaseStage.PREVIEW}){
    try(DecisionMaker model=DecisionMaking.getClient(options(stage))){
      DecisionMakerFutures api=DecisionMakerFutures.from(model);
      long t=SystemClock.elapsedRealtime();int st=api.checkStatus().get(30,TimeUnit.SECONDS);rec("decision stage="+stage+" status="+st+" ms="+(SystemClock.elapsedRealtime()-t));
      if(st==1||st==2){try{rec("decision download start stage="+stage);api.download(new com.google.mlkit.genai.common.DownloadCallback(){public void onDownloadStarted(long n){rec("decision download started bytes="+n);} public void onDownloadProgress(long n){rec("decision download progress="+n);}public void onDownloadCompleted(){rec("decision download completed");}public void onDownloadFailed(com.google.mlkit.genai.common.GenAiException x){fail("decision download callback",x);}}).get(600,TimeUnit.SECONDS);st=api.checkStatus().get(30,TimeUnit.SECONDS);rec("decision post-download status="+st);}catch(Throwable x){fail("decision download",x);}}
      if(st!=3)continue;
      try{t=SystemClock.elapsedRealtime();api.warmup().get(45,TimeUnit.SECONDS);rec("decision warmup ms="+(SystemClock.elapsedRealtime()-t));}catch(Throwable x){fail("decision warmup",x);}
      String[][] booleans={{"Battery is charging. Network is disconnected.","Is the battery charging?","true"},{"Battery is not charging. Network is connected.","Is the battery charging?","false"},{"Tệp báo cáo chưa tồn tại. Thư mục đã có.","Tệp báo cáo đã tồn tại chưa?","false"},{"Tệp báo cáo tồn tại và đọc được.","Tệp báo cáo đã tồn tại chưa?","true"}};
      for(int i=0;i<booleans.length;i++){try{String[] f=booleans[i];t=SystemClock.elapsedRealtime();BooleanResult r=api.decide(f[0],new BooleanQuestion("b"+i,f[1])).get(45,TimeUnit.SECONDS);rec("boolean "+i+" expected="+f[2]+" actual="+r.getValue()+" p_true="+r.getProbabilityTrue()+" confidence="+r.getConfidence()+" ms="+(SystemClock.elapsedRealtime()-t));}catch(Throwable x){fail("boolean "+i,x);}}
      List<ChoiceQuestion.Option> opts=Arrays.asList(new ChoiceQuestion.Option("observe","Read current state"),new ChoiceQuestion.Option("write","Create missing file"),new ChoiceQuestion.Option("verify","Check result of action"));
      String[][] choices={{"The current state is unknown.","Which action should happen next?","observe"},{"The required file is missing; its content is known.","Which action should happen next?","write"},{"Tệp vừa được tạo; chưa kiểm tra kết quả.","Hành động tiếp theo là gì?","verify"}};
      for(int i=0;i<choices.length;i++){try{String[] f=choices[i];t=SystemClock.elapsedRealtime();ChoiceResult r=api.decide(f[0],new ChoiceQuestion("c"+i,f[1],opts)).get(45,TimeUnit.SECONDS);rec("choice "+i+" expected="+f[2]+" actual="+r.getSelectedLabel()+" probabilities="+r.getProbabilities()+" confidence="+r.getConfidence()+" ms="+(SystemClock.elapsedRealtime()-t));}catch(Throwable x){fail("choice "+i,x);}}
    }catch(Throwable x){fail("decision stage "+stage,x);}
  }}
  static DecisionMakerOptions options(int stage){DecisionMakerOptions.Builder b=new DecisionMakerOptions.Builder();b.setModelConfig(new ModelConfig(stage));return b.build();}
  static float[] embed(EmbeddingModel m,String s,TaskConfig tc)throws Exception{
    EmbeddingRequest req=new EmbeddingRequest.Builder(new com.google.mlkit.genai.embedding.Content(Collections.singletonList(new com.google.mlkit.genai.embedding.TextPart(s)))).setTaskConfig(tc).build();
    long t=SystemClock.elapsedRealtime();EmbeddingResult r=await(c->m.generateEmbedding(req,c),60);float[] v=r.getEmbedding().getVector();rec("embedded text="+s+" dim="+v.length+" signature="+r.getModelSignature()+" ms="+(SystemClock.elapsedRealtime()-t));return v;
  }
  static double cosine(float[] a,float[] b){double dot=0,x=0,y=0;for(int i=0;i<a.length;i++){dot+=a[i]*b[i];x+=a[i]*a[i];y+=b[i]*b[i];}return dot/Math.sqrt(x*y);}
  static void embeddings()throws Exception{
    long t=SystemClock.elapsedRealtime();
    List<? extends EmbeddingModel> models=await(c->EmbeddingGeneration.INSTANCE.getEmbeddingModels(new EmbeddingOptions(),c),45);
    rec("embedding models="+models.size()+" ms="+(SystemClock.elapsedRealtime()-t));
    for(EmbeddingModel m:models){try{
      String sig=await(c->m.getModelSignature(c),30);Integer st=await(c->m.checkStatus(c),30);
      rec("embedding signature="+sig+" status="+st);if(st==1||st==2){
        try{rec("embedding download start "+sig);AicoreApisProbe.<kotlin.Unit>await(c->m.download().collect((status,cont)->{rec("embedding download "+status);return kotlin.Unit.INSTANCE;},c),600);st=await(c->m.checkStatus(c),30);rec("embedding post-download status="+st);}catch(Throwable x){fail("embedding download",x);}
      }
      if(st!=3)continue;
      EmbeddingMetadata md=await(c->m.getMetadata(c),30);Integer limit=await(c->m.getTokenLimit(c),30);rec("embedding metadata="+md+" dim="+md.getDimension()+" limit="+limit);
      t=SystemClock.elapsedRealtime();AicoreApisProbe.<kotlin.Unit>await(c->m.warmup(c),45);rec("embedding warmup ms="+(SystemClock.elapsedRealtime()-t));
      String[] docs={"Recover missing report by recreating the file and verifying its contents.","The battery is charging and has sufficient power.","A recipe for cooking rice and vegetables.","Khôi phục báo cáo bị thiếu bằng cách tạo lại tệp và xác minh nội dung."};
      float[][] vectors=new float[docs.length][];for(int i=0;i<docs.length;i++)vectors[i]=embed(m,docs[i],new TaskConfig.RetrievalDocument("receipt "+i));
      String[] queries={"How to recover a missing report?","Làm sao khôi phục báo cáo bị mất?","Is the phone charging?"};
      for(String query:queries){float[] v=embed(m,query,new TaskConfig.RetrievalQuery());double[] scores=new double[docs.length];for(int i=0;i<docs.length;i++)scores[i]=cosine(v,vectors[i]);rec("query "+query+" scores="+Arrays.toString(scores));}
    }catch(Throwable x){fail("embedding model",x);}finally{m.close();}}
  }
}

