package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import android.app.appsearch.*;
import java.lang.reflect.Array;
import java.nio.file.Files;
import java.io.File;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;
import com.google.mlkit.genai.embedding.*;
import com.google.mlkit.genai.prompt.*;
import com.google.mlkit.genai.prompt.java.GenerativeModelFutures;

public class KnowledgeProbe extends Activity {
 static final String TAG="POCO_AI_RAG";
 static void rec(String s){Log.i(TAG,s);}
 static void fail(String s,Throwable t){Log.e(TAG,s+" ERROR "+t,t);}
 static <T>T result(AppSearchResult<T> r){if(!r.isSuccess())throw new IllegalStateException(r.getResultCode()+" "+r.getErrorMessage());return r.getResultValue();}
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — Runtime Knowledge Retrieval");setContentView(tv);new Thread(()->{try{research();}catch(Throwable x){fail("RAG",x);}rec("RAG_ALL_DONE");}).start();}
 AppSearchSession open(Executor e)throws Exception{
  CompletableFuture<AppSearchSession> fs=new CompletableFuture<>();getSystemService(AppSearchManager.class).createSearchSession(new AppSearchManager.SearchContext.Builder("poco-research-runtime-memory-v13").build(),e,r->{try{fs.complete(result(r));}catch(Throwable t){fs.completeExceptionally(t);}});return fs.get(20,TimeUnit.SECONDS);
 }
 float[] embedding(EmbeddingModel model,String text,TaskConfig task,String id)throws Exception{
  EmbeddingRequest req=new EmbeddingRequest.Builder(new com.google.mlkit.genai.embedding.Content(Collections.singletonList(new com.google.mlkit.genai.embedding.TextPart(text)))).setTaskConfig(task).build();
  long t=SystemClock.elapsedRealtime();com.google.mlkit.genai.embedding.CountTokensResponse ct=AicoreApisProbe.await(c->model.countTokens(req,c),20);int tokens=ct.getTotalTokens();
  EmbeddingResult r=AicoreApisProbe.await(c->model.generateEmbedding(req,c),90);float[] v=r.getEmbedding().getVector();
  rec("embed id="+id+" tokens="+tokens+" dim="+v.length+" ms="+(SystemClock.elapsedRealtime()-t));return v;
 }
 void research()throws Exception{
  JSONObject corpus=new JSONObject(new String(Files.readAllBytes(new File(getFilesDir(),"corpus.json").toPath()),"UTF-8"));JSONArray docs=corpus.getJSONArray("documents"),queries=corpus.getJSONArray("queries");String hash=corpus.getString("corpus_sha256");rec("corpus "+hash+" docs="+docs.length()+" queries="+queries.length());
  List<? extends EmbeddingModel> models=AicoreApisProbe.await(c->EmbeddingGeneration.INSTANCE.getEmbeddingModels(new EmbeddingOptions(),c),30);
  if(models.isEmpty())throw new IllegalStateException("No models");EmbeddingModel model=models.get(0);
  ExecutorService e=Executors.newSingleThreadExecutor();String firstQuestion=null;String firstContext=null;
  try{
   Integer status=AicoreApisProbe.await(c->model.checkStatus(c),30);String signature=AicoreApisProbe.await(c->model.getModelSignature(c),30);rec("embedding model="+signature+" status="+status);
   if(status!=3)throw new IllegalStateException("Embedding not available");
   long t=SystemClock.elapsedRealtime();AicoreApisProbe.<kotlin.Unit>await(c->model.warmup(c),45);rec("warmup ms="+(SystemClock.elapsedRealtime()-t));
   Class<?> vc=Class.forName("android.app.appsearch.EmbeddingVector");Class<?> bc=Class.forName("android.app.appsearch.AppSearchSchema$EmbeddingPropertyConfig$Builder");
   Object cfg=bc.getConstructor(String.class).newInstance("vector");bc.getMethod("setIndexingType",int.class).invoke(cfg,1);
   AppSearchSchema.PropertyConfig vector=(AppSearchSchema.PropertyConfig)bc.getMethod("build").invoke(cfg);
   AppSearchSchema schema=new AppSearchSchema.Builder("Experience").addProperty(vector)
     .addProperty(new AppSearchSchema.StringPropertyConfig.Builder("text").build())
     .addProperty(new AppSearchSchema.StringPropertyConfig.Builder("source").build())
     .addProperty(new AppSearchSchema.StringPropertyConfig.Builder("sha256").build())
     .addProperty(new AppSearchSchema.LongPropertyConfig.Builder("line").build()).build();
   try(AppSearchSession s=open(e)){
     CompletableFuture<SetSchemaResponse> sr=new CompletableFuture<>();s.setSchema(new SetSchemaRequest.Builder().addSchemas(schema).setForceOverride(true).build(),e,e,r->{try{sr.complete(result(r));}catch(Throwable x){sr.completeExceptionally(x);}});sr.get(30,TimeUnit.SECONDS);
     PutDocumentsRequest.Builder put=new PutDocumentsRequest.Builder();long begin=SystemClock.elapsedRealtime();
     for(int i=0;i<docs.length();i++){JSONObject doc=docs.getJSONObject(i);String id=doc.getString("id");String content=doc.getString("text");float[] v=embedding(model,content,new TaskConfig.RetrievalDocument(doc.getString("title")),id);
      GenericDocument.Builder<?> b=new GenericDocument.Builder<>("knowledge",id,"Experience");Object arr=Array.newInstance(vc,1);Array.set(arr,0,vc.getConstructor(float[].class,String.class).newInstance(v,signature));
      b.getClass().getMethod("setPropertyEmbedding",String.class,arr.getClass()).invoke(b,"vector",arr);b.setPropertyString("text",content).setPropertyString("source",doc.getString("source")).setPropertyString("sha256",doc.getString("source_sha256")).setPropertyLong("line",doc.getInt("line"));put.addGenericDocuments(b.build());
     }
     CompletableFuture<AppSearchBatchResult<String,Void>> pr=new CompletableFuture<>();s.put(put.build(),e,new BatchResultCallback<String,Void>(){public void onResult(AppSearchBatchResult<String,Void> r){pr.complete(r);}public void onSystemError(Throwable x){pr.completeExceptionally(x);}});
     AppSearchBatchResult<String,Void> p=pr.get(30,TimeUnit.SECONDS);rec("persisted count="+p.getSuccesses().size()+" failures="+p.getFailures()+" total_index_ms="+(SystemClock.elapsedRealtime()-begin));
   }
   rec("reopen AppSearch");try(AppSearchSession s=open(e)){
     int top1=0,top3=0;
     for(int i=0;i<queries.length();i++){
      JSONObject q=queries.getJSONObject(i);String question=q.getString("question");Set<String> expected=new HashSet<>();JSONArray ex=q.getJSONArray("expected");for(int j=0;j<ex.length();j++)expected.add(ex.getString(j));float[] v=embedding(model,question,new TaskConfig.RetrievalQuery(),"Q"+i);
      SearchSpec.Builder sb=new SearchSpec.Builder();sb.setResultCountPerPage(3);sb.getClass().getMethod("setListFilterQueryLanguageEnabled",boolean.class).invoke(sb,true);
      Object query=vc.getConstructor(float[].class,String.class).newInstance(v,signature);sb.getClass().getMethod("addEmbeddingParameters",Collection.class).invoke(sb,Collections.singletonList(query));
      sb.getClass().getMethod("setRankingStrategy",String.class).invoke(sb,"maxOrDefault(this.matchedSemanticScores(getEmbeddingParameter(0), \"COSINE\"), -10)");
      long searchStart=SystemClock.elapsedRealtime();try(SearchResults rs=s.search("vector:semanticSearch(getEmbeddingParameter(0), -1, 1.01, \"COSINE\")",sb.build())){
       CompletableFuture<List<SearchResult>> page=new CompletableFuture<>();rs.getNextPage(e,r->{try{page.complete(result(r));}catch(Throwable x){page.completeExceptionally(x);}});List<SearchResult> hits=page.get(30,TimeUnit.SECONDS);
       StringBuilder ctx=new StringBuilder();List<String> ids=new ArrayList<>();boolean found=false;
       for(SearchResult hit:hits){GenericDocument doc=hit.getGenericDocument();String id=doc.getId();ids.add(id);found|=expected.contains(id);ctx.append("[").append(id).append("] ").append(doc.getPropertyString("text")).append("\n");rec("query="+i+" hit="+id+" score="+hit.getRankingSignal()+" provenance="+doc.getPropertyString("source")+":"+doc.getPropertyLong("line"));}
       boolean one=!ids.isEmpty()&&expected.contains(ids.get(0));if(one)top1++;if(found)top3++;
       rec("query="+i+" expected="+expected+" hits="+ids+" top1="+one+" top3="+found+" retrieval_ms="+(SystemClock.elapsedRealtime()-searchStart));
       if(i==0){firstQuestion=question;firstContext=ctx.toString();}
      }
     }
     rec("retrieval summary top1="+top1+" top3="+top3+" total="+queries.length());
   }
  }finally{model.close();e.shutdown();}
  if(firstQuestion!=null){
   ModelConfig.Builder mb=new ModelConfig.Builder();mb.setReleaseStage(ModelReleaseStage.PREVIEW);mb.setPreference(ModelPreference.FAST);GenerationConfig.Builder gb=new GenerationConfig.Builder();gb.setModelConfig(mb.build());
   GenerativeModel gm=Generation.INSTANCE.getClient(gb.build());
   try{GenerativeModelFutures api=GenerativeModelFutures.from(gm);rec("RAG generation model="+api.getBaseModelName().get(30,TimeUnit.SECONDS));
    String prompt="Answer the question using ONLY these actual POCO Runtime Knowledge excerpts. Include the bracketed source ID of the relevant passage. Be concise.\n"+firstContext+"\nQuestion: "+firstQuestion;
    com.google.mlkit.genai.prompt.Content req=new com.google.mlkit.genai.prompt.Content.Builder().role(com.google.mlkit.genai.prompt.Content.Role.USER).text(prompt).build();
    GenerateContentRequest request=new GenerateContentRequest.Builder(Collections.singletonList(req)).build();long t=SystemClock.elapsedRealtime();GenerateContentResponse r=api.generateContent(request).get(90,TimeUnit.SECONDS);rec("RAG answer ms="+(SystemClock.elapsedRealtime()-t)+" output="+r.getCandidates().get(0).getText());
   }finally{gm.close();}
  }
 }
}

