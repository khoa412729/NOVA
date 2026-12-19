#include <jni.h>
#include <time.h>
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include "engine.h"
#include "conversation.h"
#include <dlfcn.h>
typedef int (*log_fn)(int,const char*,const char*,...);
static log_fn logger;
#define LOG(...) do { if(logger) logger(4,"POCO_AI_LITERTLM",__VA_ARGS__); } while(0)
#define CHECK(x) do{status=(x);if(status!=0){LOG("backend=%s ERROR %s status=%d msg=%s",backend,#x,status,litert_lm_get_last_error_message());goto done;}}while(0)
static double ms(){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return ts.tv_sec*1000.0+ts.tv_nsec/1e6;}
JNIEXPORT jint JNICALL Java_local_poco_research_LiteRtLmProbe_runNative(JNIEnv *env,jclass klass,jstring jm,jstring jc,jstring jb){
 if(!logger){void *h=dlopen("liblog.so",RTLD_NOW);if(h)logger=(log_fn)dlsym(h,"__android_log_print");}
 const char *model=(*env)->GetStringUTFChars(env,jm,0),*cache=(*env)->GetStringUTFChars(env,jc,0),*backend=(*env)->GetStringUTFChars(env,jb,0);
 LiteRtLmEngineSettings *settings=0;LiteRtLmEngine *engine=0;LiteRtLmSessionConfig *sc=0;LiteRtLmConversationConfig *cc=0;LiteRtLmConversation *conv=0;LiteRtLmThinkingConfig *thinking=0;LiteRtLmJsonResponse *rsp=0;LiteRtLmBenchmarkInfo *bm=0;int status=0,major=0,minor=0,patch=0;
 const char *prompts[]={
 "{\"role\":\"user\",\"content\":[{\"type\":\"text\",\"text\":\"Return exactly the number 42, with no extra text. /no_think\"}]}",
 "{\"role\":\"user\",\"content\":[{\"type\":\"text\",\"text\":\"Trả lời bằng một từ: thủ đô Việt Nam là gì? /no_think\"}]}",
 "{\"role\":\"user\",\"content\":[{\"type\":\"text\",\"text\":\"Write three short sentences about the benefits of exercise. /no_think\"}]}"};
 CHECK(litert_lm_get_api_version(&major,&minor,&patch));LOG("backend=%s C_API=%d.%d.%d",backend,major,minor,patch);
 double t=ms();
 CHECK(litert_lm_engine_settings_create(model,backend,0,0,&settings));
 CHECK(litert_lm_engine_settings_set_max_num_tokens(settings,1024));
 CHECK(litert_lm_engine_settings_set_num_threads(settings,4));
 CHECK(litert_lm_engine_settings_set_cache_dir(settings,cache));
 CHECK(litert_lm_engine_settings_enable_benchmark(settings));
 CHECK(litert_lm_engine_create(settings,&engine));
 LOG("backend=%s INIT_MS=%.3f",backend,ms()-t);
 for (int i=0;i<3;i++){
   CHECK(litert_lm_session_config_create(&sc));
   CHECK(litert_lm_session_config_set_max_output_tokens(sc,80));
   CHECK(litert_lm_conversation_config_create(&cc));
   CHECK(litert_lm_conversation_config_set_session_config(cc,sc));
   CHECK(litert_lm_thinking_config_create(&thinking));
   CHECK(litert_lm_thinking_config_set_enable_thinking(thinking,false));
   CHECK(litert_lm_conversation_config_set_thinking_config(cc,thinking));
   CHECK(litert_lm_conversation_create(engine,cc,&conv));
   t=ms(); CHECK(litert_lm_conversation_send_message(conv,prompts[i],"{}",0,&rsp));
   double elapsed=ms()-t;const char *json=0;CHECK(litert_lm_json_response_get_string(rsp,&json));
   LOG("backend=%s prompt=%d total_ms=%.3f response=%s",backend,i,elapsed,json);
   CHECK(litert_lm_conversation_get_benchmark_info(conv,&bm));
   double ttft=-1,prefill=-1,decode=-1;size_t nt=0,np=0;
   litert_lm_benchmark_info_get_time_to_first_token(bm,&ttft);
   litert_lm_benchmark_info_get_prefill_tokens_per_sec_at(bm,0,&prefill);
   litert_lm_benchmark_info_get_decode_tokens_per_sec_at(bm,0,&decode);
   litert_lm_benchmark_info_get_decode_token_count_at(bm,0,&nt);
   litert_lm_benchmark_info_get_prefill_token_count_at(bm,0,&np);
   LOG("backend=%s prompt=%d ttft_s=%.6f prefill_tps=%.3f decode_tps=%.3f prefill_tokens=%zu decode_tokens=%zu",backend,i,ttft,prefill,decode,np,nt);
   litert_lm_benchmark_info_delete(bm);bm=0;litert_lm_json_response_delete(rsp);rsp=0;litert_lm_conversation_delete(conv);conv=0;litert_lm_conversation_config_delete(cc);cc=0;litert_lm_session_config_delete(sc);sc=0;litert_lm_thinking_config_delete(thinking);thinking=0;
 }
 done:
 if(bm)litert_lm_benchmark_info_delete(bm);if(rsp)litert_lm_json_response_delete(rsp);if(conv)litert_lm_conversation_delete(conv);if(cc)litert_lm_conversation_config_delete(cc);if(sc)litert_lm_session_config_delete(sc);if(thinking)litert_lm_thinking_config_delete(thinking);
 if(engine)litert_lm_engine_delete(engine);if(settings)litert_lm_engine_settings_delete(settings);
 LOG("backend=%s DONE status=%d",backend,status);
 (*env)->ReleaseStringUTFChars(env,jm,model);(*env)->ReleaseStringUTFChars(env,jc,cache);(*env)->ReleaseStringUTFChars(env,jb,backend);return status;
}

