package local.poco.research;
import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import android.graphics.*;
import android.app.appsearch.*;
import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;
import kotlin.Unit;
import kotlin.coroutines.Continuation;
import com.google.mlkit.genai.agent.*;
import com.google.mlkit.genai.prompt.*;
import com.google.mlkit.genai.prompt.java.GenerativeModelFutures;

public class PersistenceProbe extends Activity {
 static final String TAG="POCO_AI_PERSIST";
 static void rec(String s){Log.i(TAG,s);}
 static void fail(String s,Throwable t){Log.e(TAG,s+" ERROR "+t,t);}
 static <T>T result(AppSearchResult<T> r){if(!r.isSuccess())throw new IllegalStateException(r.getResultCode()+" "+r.getErrorMessage());return r.getResultValue();}
 public void onCreate(Bundle b){super.onCreate(b);TextView tv=new TextView(this);tv.setText("POCO AI Research — Persistence and Multimodal");setContentView(tv);new Thread(()->{
 boolean restore=new File(getFilesDir(),"session-v14-seeded").exists();rec("phase="+(restore?"restore":"seed")+" pid="+android.os.Process.myPid());
 try{verifyIndex();}catch(Throwable t){fail("persisted index",t);}
 try{session(restore);}catch(Throwable t){fail("persistent session",t);}
 if(!restore){try{image();}catch(Throwable t){fail("multimodal",t);}}
 else {try{AicoreApisProbe.decisions();}catch(Throwable t){fail("decision retry",t);}}
 rec("PERSIST_ALL_DONE");
 }).start();}
 public static final class Store implements AgentSessionStore{
  final File dir;
  Store(File base){dir=new File(base,"agent-session-v14");dir.mkdirs();}
  File file(String key){return new File(dir,UUID.nameUUIDFromBytes(key.getBytes(StandardCharsets.UTF_8)).toString()+".json");}
  public Object read(String key,Continuation<? super String> c){try{File f=file(key);String v=f.exists()?new String(Files.readAllBytes(f.toPath()),StandardCharsets.UTF_8):null;rec("session store read bytes="+(v==null?0:v.getBytes(StandardCharsets.UTF_8).length));return v;}catch(Exception e){throw new IllegalStateException(e);}}
  public Object write(String key,String v,Continuation<? super Unit> c){try{File target=file(key),tmp=new File(dir,target.getName()+".tmp");Files.write(tmp.toPath(),v.getBytes(StandardCharsets.UTF_8));Files.move(tmp.toPath(),target.toPath(),StandardCopyOption.REPLACE_EXISTING);rec("session store write bytes="+v.getBytes(StandardCharsets.UTF_8).length);return Unit.INSTANCE;}catch(Exception e){throw new IllegalStateException(e);}}
  public Object delete(String key,Continuation<? super Unit> c){try{Files.deleteIfExists(file(key).toPath());return Unit.INSTANCE;}catch(Exception e){throw new IllegalStateException(e);}}
  public Object clear(Continuation<? super Unit> c){File[] files=dir.listFiles();if(files!=null)for(File f:files)f.delete();return Unit.INSTANCE;}
 }
 GenerativeModel model(){ModelConfig.Builder mb=new ModelConfig.Builder();mb.setReleaseStage(ModelReleaseStage.PREVIEW);mb.setPreference(ModelPreference.FAST);GenerationConfig.Builder gb=new GenerationConfig.Builder();gb.setModelConfig(mb.build());return Generation.INSTANCE.getClient(gb.build());}
 void session(boolean restore)throws Exception{
  GenerativeModel gm=model();Store store=new Store(getFilesDir());Agent a=new Agent.Builder().setName("poco_persist_v14").setInstructions("Remember the synthetic code in this session. Answer concisely.").enableAppFunctions(false).setSessionStore(store).build();
  try(AgentRunner runner=new AgentRunner(a,gm);AgentSession session=runner.getOrCreateSession("poco-persistence-v14")){
   List<Content> before=AicoreApisProbe.await(c->session.getHistory(c),20);rec("history before="+before.size());
   String question=restore?"What is the synthetic recovery code from our previous conversation? Reply only the code.":"The synthetic recovery code is POCO-OMEGA-294. Reply only ACK.";
   Content req=new Content.Builder().role(Content.Role.USER).text(question).build();StringBuilder finalText=new StringBuilder();long t=SystemClock.elapsedRealtime();
   AicoreApisProbe.<Unit>await(c->session.runAsync(req).collect((event,cont)->{
    if(event instanceof AgentEvent.TextMessage){AgentEvent.TextMessage m=(AgentEvent.TextMessage)event;rec("session partial="+m.isPartial()+" text="+m.getText()+" ms="+(SystemClock.elapsedRealtime()-t));if(!m.isPartial())finalText.append(m.getText());}return Unit.INSTANCE;},c),90);
   List<Content> after=AicoreApisProbe.await(c->session.getHistory(c),20);rec("history after="+after.size()+" total_ms="+(SystemClock.elapsedRealtime()-t));
   boolean ok=finalText.toString().trim().equalsIgnoreCase(restore?"POCO-OMEGA-294":"ACK");rec("session phase="+(restore?"restore":"seed")+" correct="+ok);
   if(!restore&&ok)Files.write(new File(getFilesDir(),"session-v14-seeded").toPath(),new byte[]{1});
  }finally{gm.close();}
 }
 void verifyIndex()throws Exception{
  JSONObject corpus=new JSONObject(new String(Files.readAllBytes(new File(getFilesDir(),"corpus.json").toPath()),StandardCharsets.UTF_8));JSONArray docs=corpus.getJSONArray("documents");String hash=corpus.getString("corpus_sha256");
  List<String> ids=new ArrayList<>();for(int i=0;i<docs.length();i++)ids.add(docs.getJSONObject(i).getString("id"));
  ExecutorService e=Executors.newSingleThreadExecutor();
  try{CompletableFuture<AppSearchSession> fs=new CompletableFuture<>();getSystemService(AppSearchManager.class).createSearchSession(new AppSearchManager.SearchContext.Builder("poco-research-runtime-memory-v13").build(),e,r->{try{fs.complete(result(r));}catch(Throwable t){fs.completeExceptionally(t);}});
   try(AppSearchSession s=fs.get(20,TimeUnit.SECONDS)){
    CompletableFuture<AppSearchBatchResult<String,GenericDocument>> got=new CompletableFuture<>();
    s.getByDocumentId(new GetByDocumentIdRequest.Builder("knowledge").addIds(ids).build(),e,new BatchResultCallback<String,GenericDocument>(){public void onResult(AppSearchBatchResult<String,GenericDocument> r){got.complete(r);}public void onSystemError(Throwable t){got.completeExceptionally(t);}});
    AppSearchBatchResult<String,GenericDocument> batch=got.get(30,TimeUnit.SECONDS);int verified=0;Class<?> vc=Class.forName("android.app.appsearch.EmbeddingVector");Object seed=null;
    for(Map.Entry<String,GenericDocument> item:batch.getSuccesses().entrySet()){GenericDocument doc=item.getValue();Object vec=doc.getClass().getMethod("getPropertyEmbedding",String.class).invoke(doc,"vector");float[] v=(float[])vc.getMethod("getValues").invoke(vec);if(hash.equals(doc.getPropertyString("sha256"))&&v.length==768)verified++;if(item.getKey().equals("RK12"))seed=vec;}
    rec("persisted index expected="+ids.size()+" count="+batch.getSuccesses().size()+" verified="+verified+" failures="+batch.getFailures()+" no_reindex=true");
    if(seed!=null){SearchSpec.Builder sb=new SearchSpec.Builder();sb.setResultCountPerPage(3);sb.getClass().getMethod("setListFilterQueryLanguageEnabled",boolean.class).invoke(sb,true);sb.getClass().getMethod("addEmbeddingParameters",Collection.class).invoke(sb,Collections.singletonList(seed));sb.getClass().getMethod("setRankingStrategy",String.class).invoke(sb,"maxOrDefault(this.matchedSemanticScores(getEmbeddingParameter(0), \"COSINE\"), -10)");
      long start=SystemClock.elapsedRealtime();try(SearchResults rs=s.search("vector:semanticSearch(getEmbeddingParameter(0), -1, 1.01, \"COSINE\")",sb.build())){CompletableFuture<List<SearchResult>> h=new CompletableFuture<>();rs.getNextPage(e,r->{try{h.complete(result(r));}catch(Throwable x){h.completeExceptionally(x);}});for(SearchResult hit:h.get(20,TimeUnit.SECONDS))rec("persisted vector hit="+hit.getGenericDocument().getId()+" score="+hit.getRankingSignal());rec("persisted query ms="+(SystemClock.elapsedRealtime()-start));}
    }
   }
  }finally{e.shutdown();}
 }
 void image()throws Exception{
  Bitmap b=Bitmap.createBitmap(512,512,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(b);c.drawColor(Color.WHITE);Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);p.setTextSize(28);p.setColor(Color.BLACK);c.drawText("Task recovery",32,64,p);
  p.setColor(Color.rgb(190,30,30));c.drawRect(32,100,220,160,p);p.setColor(Color.WHITE);c.drawText("ERROR",48,140,p);
  p.setColor(Color.rgb(30,88,180));c.drawRect(24,370,235,450,p);p.setColor(Color.WHITE);c.drawText("Review",48,419,p);
  p.setColor(Color.rgb(28,130,70));c.drawRect(264,370,488,450,p);p.setColor(Color.WHITE);c.drawText("Save report",280,419,p);
  try(FileOutputStream o=new FileOutputStream(new File(getFilesDir(),"gui-fixture-v14.png"))){b.compress(Bitmap.CompressFormat.PNG,100,o);}
  GenerativeModel gm=model();try{GenerativeModelFutures f=GenerativeModelFutures.from(gm);rec("image model="+f.getBaseModelName().get(30,TimeUnit.SECONDS));
  String[] questions={"What is the exact label of the bottom-right green button? What is the exact text on the red status badge? Reply only with the labels separated by a comma.","Nút màu xanh lá ở góc dưới bên phải ghi gì? Trả lời đúng nguyên văn nhãn của nút."};
  for(int i=0;i<questions.length;i++){Content x=new Content.Builder().role(Content.Role.USER).image(b).text(questions[i]).build();long t=SystemClock.elapsedRealtime();GenerateContentResponse r=f.generateContent(new GenerateContentRequest.Builder(Collections.singletonList(x)).build()).get(90,TimeUnit.SECONDS);rec("image case="+i+" output="+r.getCandidates().get(0).getText()+" ms="+(SystemClock.elapsedRealtime()-t));}
  }finally{gm.close();b.recycle();}
 }
}

