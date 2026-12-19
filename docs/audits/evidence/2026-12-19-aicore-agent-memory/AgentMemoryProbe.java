package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import android.app.appsearch.*;
import java.lang.reflect.Array;
import java.util.*;
import java.util.concurrent.*;
import com.google.mlkit.genai.agent.*;
import com.google.mlkit.genai.prompt.*;
import kotlin.Unit;

public class AgentMemoryProbe extends Activity {
 static final String TAG="POCO_AI_MEMORY";
 static void rec(String s){Log.i(TAG,s);}
 static void fail(String s,Throwable t){Log.e(TAG,s+" ERROR "+t+" cause="+t.getCause(),t);}
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — Agent and Local Memory");setContentView(tv);new Thread(()->{
 try{vector();}catch(Throwable t){fail("AppSearch",t);}
 CountDownLatch done=new CountDownLatch(3);
 new Thread(()->{try{agent();}catch(Throwable t){fail("Agent",t);}finally{rec("AGENT_DONE");done.countDown();}}).start();
 new Thread(()->{try{AicoreApisProbe.decisions();}catch(Throwable t){fail("Decisions",t);}finally{rec("DECISION_DONE");done.countDown();}}).start();
 new Thread(()->{try{AicoreApisProbe.embeddings();}catch(Throwable t){fail("Embedding",t);}finally{rec("EMBED_DONE");done.countDown();}}).start();
 try{done.await();}catch(InterruptedException x){Thread.currentThread().interrupt();}
 
 
 rec("MEMORY_ALL_DONE");
 }).start();}
 static <T>T result(AppSearchResult<T> r){if(!r.isSuccess())throw new IllegalStateException(r.getResultCode()+" "+r.getErrorMessage());return r.getResultValue();}
 void vector()throws Exception{
   ExecutorService e=Executors.newSingleThreadExecutor();
   try{
   AppSearchManager manager=getSystemService(AppSearchManager.class);
   CompletableFuture<AppSearchSession> fs=new CompletableFuture<>();
   manager.createSearchSession(new AppSearchManager.SearchContext.Builder("poco-research-vector-v12").build(),e,r->{try{fs.complete(result(r));}catch(Throwable t){fs.completeExceptionally(t);}});
   try(AppSearchSession s=fs.get(20,TimeUnit.SECONDS)){
    Class<?> vc=Class.forName("android.app.appsearch.EmbeddingVector");
    Class<?> bc=Class.forName("android.app.appsearch.AppSearchSchema$EmbeddingPropertyConfig$Builder");
    Object cfg=bc.getConstructor(String.class).newInstance("vector");
    bc.getMethod("setIndexingType",int.class).invoke(cfg,1);
    AppSearchSchema.PropertyConfig property=(AppSearchSchema.PropertyConfig)bc.getMethod("build").invoke(cfg);
    AppSearchSchema schema=new AppSearchSchema.Builder("Receipt").addProperty(property).build();
    CompletableFuture<SetSchemaResponse> sr=new CompletableFuture<>();
    s.setSchema(new SetSchemaRequest.Builder().addSchemas(schema).setForceOverride(true).build(),e,e,r->{try{sr.complete(result(r));}catch(Throwable t){sr.completeExceptionally(t);}});
    sr.get(30,TimeUnit.SECONDS);rec("vector schema success");
    String[] ids={"recover-file","repair-related","battery"};
    float[][] vals={{1f,0f},{.8f,.2f},{0f,1f}};
    PutDocumentsRequest.Builder put=new PutDocumentsRequest.Builder();
    for(int i=0;i<ids.length;i++){
      Object arr=Array.newInstance(vc,1);
      GenericDocument.Builder<?> b=new GenericDocument.Builder<>("poco-research",ids[i],"Receipt");
      Array.set(arr,0,vc.getConstructor(float[].class,String.class).newInstance(vals[i],"synthetic-2d-v1"));
      b.getClass().getMethod("setPropertyEmbedding",String.class,arr.getClass()).invoke(b,"vector",arr);
      put.addGenericDocuments(b.build());
    }
    CompletableFuture<AppSearchBatchResult<String,Void>> pr=new CompletableFuture<>();
    s.put(put.build(),e,new BatchResultCallback<String,Void>(){public void onResult(AppSearchBatchResult<String,Void> r){pr.complete(r);}public void onSystemError(Throwable t){pr.completeExceptionally(t);}});
    AppSearchBatchResult<String,Void> p=pr.get(30,TimeUnit.SECONDS);rec("AppSearch put successes="+p.getSuccesses().keySet()+" failures="+p.getFailures());
    for(String metric:new String[]{"COSINE","DOT_PRODUCT"}) for(double lower:new double[]{-1,0.9,0.99}){
    SearchSpec.Builder sb=new SearchSpec.Builder();
    sb.getClass().getMethod("setListFilterQueryLanguageEnabled",boolean.class).invoke(sb,true);
    Object query=vc.getConstructor(float[].class,String.class).newInstance(new float[]{1f,0f},"synthetic-2d-v1");
    try{sb.getClass().getMethod("addEmbeddingParameters",Collection.class).invoke(sb,Collections.singletonList(query));}catch(NoSuchMethodException ex){Object va=Array.newInstance(vc,1);Array.set(va,0,query);sb.getClass().getMethod("addEmbeddingParameters",va.getClass()).invoke(sb,va);}
    sb.getClass().getMethod("setRankingStrategy",String.class).invoke(sb,"maxOrDefault(this.matchedSemanticScores(getEmbeddingParameter(0), \""+metric+"\"), -10)");
    sb.setSnippetCount(10).setSnippetCountPerProperty(10);
    sb.getClass().getMethod("setRetrieveEmbeddingMatchInfos",boolean.class).invoke(sb,true);
    long t=SystemClock.elapsedRealtime();
    try(SearchResults rs=s.search("vector:semanticSearch(getEmbeddingParameter(0), "+lower+", 1.01, \""+metric+"\")",sb.build())){
      CompletableFuture<List<SearchResult>> page=new CompletableFuture<>();
      rs.getNextPage(e,r->{try{page.complete(result(r));}catch(Throwable x){page.completeExceptionally(x);}});
      List<SearchResult> hits=page.get(30,TimeUnit.SECONDS);
      for(SearchResult hit:hits){Object vec=hit.getGenericDocument().getClass().getMethod("getPropertyEmbedding",String.class).invoke(hit.getGenericDocument(),"vector");float[] vv=(float[])vc.getMethod("getValues").invoke(vec);rec("AppSearch "+metric+" lower="+lower+" hit="+hit.getGenericDocument().getId()+" score="+hit.getRankingSignal()+" vector="+Arrays.toString(vv));for(SearchResult.MatchInfo mi:hit.getMatchInfos()){try{Object em=mi.getClass().getMethod("getEmbeddingMatch").invoke(mi);if(em!=null)rec("  match score="+em.getClass().getMethod("getSemanticScore").invoke(em));}catch(Throwable x){fail("match info",x);}}}
      rec("AppSearch "+metric+" lower="+lower+" vector count="+hits.size()+" ms="+(SystemClock.elapsedRealtime()-t));
    }
   }}}finally{e.shutdown();}
 }
 void agent()throws Exception{
    ModelConfig.Builder mb=new ModelConfig.Builder();mb.setReleaseStage(ModelReleaseStage.PREVIEW);mb.setPreference(ModelPreference.FAST);
    GenerationConfig.Builder gb=new GenerationConfig.Builder();gb.setModelConfig(mb.build());
    GenerativeModel model=Generation.INSTANCE.getClient(gb.build());
    com.google.mlkit.genai.prompt.java.GenerativeModelFutures api=com.google.mlkit.genai.prompt.java.GenerativeModelFutures.from(model);
    rec("Agent base model="+api.getBaseModelName().get(30,TimeUnit.SECONDS));
    Agent a=new Agent.Builder().setName("poco_research").setInstructions("You are a local research assistant. Answer concisely. Remember prior user facts in this session.").enableAppFunctions(false).build();
    try(AgentRunner runner=new AgentRunner(a,model);AgentSession session=runner.getOrCreateSession("poco-research-session")){
      String[] qs={"The synthetic recovery code is MANGO-731. Reply only ACK.","What was the synthetic recovery code? Reply only the code."};
      for(int i=0;i<qs.length;i++){
        final int ix=i;long t=SystemClock.elapsedRealtime();
        Content request=new Content.Builder().role(Content.Role.USER).text(qs[i]).build();
        rec("Agent turn start="+ix);
        try{AicoreApisProbe.<Unit>await(c->session.runAsync(request).collect((event,cont)->{
          if(event instanceof AgentEvent.TextMessage){AgentEvent.TextMessage m=(AgentEvent.TextMessage)event;rec("Agent turn="+ix+" partial="+m.isPartial()+" text="+m.getText()+" ms="+(SystemClock.elapsedRealtime()-t));}
          else rec("Agent event="+event);return Unit.INSTANCE;},c),90);}catch(Throwable x){fail("Agent run turn="+ix,x);break;}
        List<Content> h=AicoreApisProbe.await(c->session.getHistory(c),20);rec("Agent history="+h.size()+" turn="+i+" total_ms="+(SystemClock.elapsedRealtime()-t));
      }
    }finally{model.close();}
 }
}

