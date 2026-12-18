package local.poco.research;
import android.app.Activity;import android.os.*;import android.content.*;import android.content.pm.*;import android.util.Log;import android.widget.TextView;import android.view.textclassifier.*;import android.speech.SpeechRecognizer;import android.speech.tts.*;import java.util.*;import java.io.*;import java.util.concurrent.*;
public class IntelligenceProbe extends Activity {
 TextView view;void rec(String s){Log.i("POCO_AI_SERVICES",s);runOnUiThread(()->view.append(s+"\n"));}
 public void onCreate(Bundle b){super.onCreate(b);view=new TextView(this);setContentView(view);new Thread(()->{try{run();}catch(Throwable e){rec("FAIL="+e);}rec("ALL_DONE");}).start();}
 void run() throws Exception {
 rec("UID="+android.os.Process.myUid()+" SDK="+Build.VERSION.SDK_INT);
 for(String p:new String[]{"com.xiaomi.aiservice.permission.AI_ABILITY","com.xiaomi.aicr.permission.OPEN_CAPABILITY_INTERFACE","xiaomi.permission.aivision.MI_AI_TRANSLATE","android.permission.EXECUTE_APP_FUNCTIONS","android.permission.DISCOVER_APP_FUNCTIONS","android.permission.EXECUTE_APP_FUNCTIONS_SYSTEM"}){try{PermissionInfo i=getPackageManager().getPermissionInfo(p,0);rec("permission="+p+" protection=0x"+Integer.toHexString(i.protectionLevel)+" granted="+(checkSelfPermission(p)==PackageManager.PERMISSION_GRANTED));}catch(Exception e){rec("permission="+p+" not registered/visible");}}
 for(String key:new String[]{"app_function","app_search","on_device_intelligence","textclassification"}){try{Object o=getSystemService(key);rec("manager="+key+" class="+(o==null?"null":o.getClass().getName()));}catch(Throwable e){rec("manager="+key+" error="+e);}}
 try{TextClassificationManager m=getSystemService(TextClassificationManager.class);String text="Email research@example.test for the fixture.";int start=text.indexOf("research@"),end=text.indexOf(" for");long t=System.nanoTime();TextClassification c=m.getTextClassifier().classifyText(new TextClassification.Request.Builder(text,start,end).build());StringBuilder r=new StringBuilder();for(int i=0;i<c.getEntityCount();i++){String ent=c.getEntity(i);r.append(ent).append(":").append(c.getConfidenceScore(ent)).append(",");}rec("textclassifier synthetic="+r+" actions="+c.getActions().size()+" ms="+(System.nanoTime()-t)/1e6);}catch(Throwable e){rec("textclassifier_error="+e);}
 try{rec("speech_recognition_available="+SpeechRecognizer.isRecognitionAvailable(this)+" on_device_available="+SpeechRecognizer.isOnDeviceRecognitionAvailable(this));}catch(Throwable e){rec("speech_error="+e);}
 runTts();
 String p="com.xiaomi.aiservice",base=p+".multiprocess.";
 for(String[] pair:new String[][]{{"OcrService","OCR"},{"OcrExpService","OCREXP"},{"NerService","NER"},{"BertService","BERT"},{"ClipService","CLIP"},{"SiglipService","SIGLIP"},{"NluService","NLU"},{"NluIntentService","NLUINTENT"},{"AsrService","ASR"},{"TranslateService","TRANSLATE"},{"SummaryService","SUMMARY"},{"AISearchService","AISEARCH"},{"SegmentService","SEGMENT"},{"SimilarityClusterService","SIMILARITYCLUSTER"}})probe(p,base+pair[0],base+pair[1]);
 probe(p,p+".core.AICoreService",p+".AI_CORE");
 p="com.xiaomi.aicr";probe(p,p+".access.AiCrCoreService",p+".access.AICR_ENGINE");probe(p,p+".access.AiCrCognitionService",p+".access.AICR_CONGNITION_ENGINE");probe(p,p+".llm.LLMService",p+".llmmodel.AICR_LLM_ENGINE");
 p="com.xiaomi.aiasst.vision";probe(p,p+".engine.offline.offlineengine.service.TranslateService",p+".ACTION_TRANSLATE_SERVICE");probe(p,p+".sdk.TranslateSdkService",p+".ACTION_TRANSLATE_SDK_SERVICE");
 }
 void probe(String pkg,String cls,String action){
  ComponentName cn=new ComponentName(pkg,cls);long t=System.nanoTime();
  try{ServiceInfo info=getPackageManager().getServiceInfo(cn,0);if(!info.exported||!info.enabled){rec("service="+cls+" unavailable enabled="+info.enabled+" exported="+info.exported);return;}if(info.permission!=null&&checkSelfPermission(info.permission)!=PackageManager.PERMISSION_GRANTED){rec("service="+cls+" manifest_permission_denied="+info.permission);return;}}
  catch(Exception e){rec("service="+cls+" resolve_error="+e);return;}
  CountDownLatch latch=new CountDownLatch(1);ServiceConnection conn=new ServiceConnection(){
   public void onServiceConnected(ComponentName n,IBinder b){String d;try{d=b.getInterfaceDescriptor();}catch(Exception e){d="error:"+e;}rec("service="+cls+" CONNECTED descriptor="+d+" alive="+b.isBinderAlive()+" ms="+(System.nanoTime()-t)/1e6);latch.countDown();}
   public void onServiceDisconnected(ComponentName n){rec("service="+cls+" DISCONNECTED");latch.countDown();}
   public void onNullBinding(ComponentName n){rec("service="+cls+" NULL_BINDING ms="+(System.nanoTime()-t)/1e6);latch.countDown();}
   public void onBindingDied(ComponentName n){rec("service="+cls+" BINDING_DIED");latch.countDown();}
  };boolean bound=false;try{bound=bindService(new Intent(action).setComponent(cn),conn,BIND_AUTO_CREATE);rec("service="+cls+" bind_return="+bound);if(bound&&!latch.await(4000,TimeUnit.MILLISECONDS))rec("service="+cls+" CALLBACK_TIMEOUT");}
  catch(Exception e){rec("service="+cls+" BIND_ERROR="+e);}finally{if(bound)try{unbindService(conn);}catch(Exception ignored){}}
 }
 void runTts(){CountDownLatch init=new CountDownLatch(1);final int[] status={-999};TextToSpeech tts=null;try{tts=new TextToSpeech(this,s->{status[0]=s;init.countDown();});if(!init.await(8,TimeUnit.SECONDS)||status[0]!=TextToSpeech.SUCCESS){rec("TTS init="+status[0]);return;}rec("TTS engine="+tts.getDefaultEngine());Set<Voice> voices=tts.getVoices();if(voices==null){rec("TTS voices null");return;}for(String lang:new String[]{"en","vi"}){Voice chosen=null;int count=0;for(Voice v:voices)if(lang.equals(v.getLocale().getLanguage())&&!v.isNetworkConnectionRequired()){count++;if(chosen==null||v.getName().compareTo(chosen.getName())<0)chosen=v;}rec("TTS lang="+lang+" advertised_local_voices="+count);if(chosen==null)continue;int set=tts.setVoice(chosen);
  CountDownLatch finished=new CountDownLatch(1);final int[] result={-999};tts.setOnUtteranceProgressListener(new UtteranceProgressListener(){public void onStart(String id){} public void onDone(String id){result[0]=0;finished.countDown();}public void onError(String id){result[0]=-1;finished.countDown();}});
  File f=new File(getCacheDir(),"poco-research-"+lang+".wav");String sample=lang.equals("vi")?"Xin chào, đây là phép thử tổng hợp giọng nói.":"Hello, this is a local speech synthesis test.";long t=System.nanoTime();int req=tts.synthesizeToFile(sample,new Bundle(),f,"probe-"+lang);finished.await(12,TimeUnit.SECONDS);rec("TTS lang="+lang+" voice="+chosen.getName()+" set="+set+" request="+req+" result="+result[0]+" bytes="+f.length()+" ms="+(System.nanoTime()-t)/1e6);}
 }catch(Throwable e){rec("TTS_ERROR="+e);}finally{if(tts!=null)tts.shutdown();}}
}
