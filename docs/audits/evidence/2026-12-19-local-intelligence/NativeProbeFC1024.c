#include <jni.h>
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <dlfcn.h>
#include <time.h>
#include <stdarg.h>
typedef void NNModel; typedef void NNDevice; typedef void NNCompilation; typedef void NNExecution;
typedef struct {int32_t type;uint32_t dimensionCount;const uint32_t *dimensions;float scale;int32_t zeroPoint;} Operand;
static char report[8192];static size_t pos;
static void msg(const char* fmt,...){va_list ap;va_start(ap,fmt);int n=vsnprintf(report+pos,sizeof(report)-pos,fmt,ap);va_end(ap);if(n>0 && (size_t)n<sizeof(report)-pos)pos+=n;}
static double ms(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.0+t.tv_nsec/1e6;}
#define FN(ret,name,args) ret (*name) args = dlsym(h,"ANeuralNetworks" #name); if(!name){msg("missing %s\n",#name);goto done;}
#define R(call) do {int status=(call); if(status){msg("%s error=%d\n",#call,status);goto done;}}while(0)
JNIEXPORT jstring JNICALL Java_NativeProbe_run(JNIEnv *e,jclass cls){
 (void)cls;pos=0; report[0]=0;void*h=dlopen("libneuralnetworks.so",RTLD_NOW|RTLD_LOCAL);if(!h){msg("dlopen failed: %s",dlerror());goto done;}
 FN(int,_getDeviceCount,(uint32_t*)); FN(int,_getDevice,(uint32_t,NNDevice**));
 FN(int,Device_getName,(const NNDevice*,const char**)); FN(int,Device_getType,(const NNDevice*,int32_t*)); FN(int,Device_getFeatureLevel,(const NNDevice*,int64_t*));
 FN(int,Model_create,(NNModel**)); FN(int,Model_addOperand,(NNModel*,const Operand*)); FN(int,Model_setOperandValue,(NNModel*,int32_t,const void*,size_t));
 FN(int,Model_addOperation,(NNModel*,int32_t,uint32_t,const uint32_t*,uint32_t,const uint32_t*)); FN(int,Model_identifyInputsAndOutputs,(NNModel*,uint32_t,const uint32_t*,uint32_t,const uint32_t*));
 FN(int,Model_finish,(NNModel*)); FN(void,Model_free,(NNModel*)); FN(int,Model_getSupportedOperationsForDevices,(const NNModel*,const NNDevice* const*,uint32_t,bool*));
 FN(int,Compilation_createForDevices,(NNModel*,const NNDevice* const*,uint32_t,NNCompilation**)); FN(int,Compilation_finish,(NNCompilation*)); FN(void,Compilation_free,(NNCompilation*));
 FN(int,Execution_create,(NNCompilation*,NNExecution**)); FN(int,Execution_setInput,(NNExecution*,int32_t,const Operand*,const void*,size_t)); FN(int,Execution_setOutput,(NNExecution*,int32_t,const Operand*,void*,size_t)); FN(int,Execution_compute,(NNExecution*)); FN(void,Execution_free,(NNExecution*));
 uint32_t count=0; R(_getDeviceCount(&count));msg("devices=%u\n",count);
 for(int quant=0;quant<2;quant++){
 enum {B=16,D=1024,O=1024};msg("batch=%d input=%d output=%d\n",B,D,O);
 msg("graph=FULLY_CONNECTED dtype=%s\n",quant?"quant8_asymm":"float32");
 uint32_t ad[]={B,D},wd[]={O,D},bd[]={O},od[]={B,O};
 Operand aop={quant?5:3,2,ad,quant?1.0:0,quant?128:0},wop={quant?5:3,2,wd,quant?1.0:0,quant?128:0},bop={quant?4:3,1,bd,quant?1.0:0,0},oop={quant?5:3,2,od,quant?1.0:0,quant?128:0},scalar={1,0,NULL,0,0};
 static float a[B*D],w[O*D],bias[O],o[B*O],ref[B*O];
 static uint8_t aq[B*D],wq[O*D],oq[B*O];static int32_t bq[O];
 for(int k=0;k<B*D;k++){a[k]=((k*17+k/D)%7)-3;aq[k]=(uint8_t)(a[k]+128);}
 for(int k=0;k<O*D;k++){w[k]=((k*7+k/D)%5)-2;wq[k]=(uint8_t)(w[k]+128);}
 for(int j=0;j<O;j++){bias[j]=(j%7)-3;bq[j]=(int32_t)bias[j];}for(int row=0;row<B;row++)for(int j=0;j<O;j++){float sum=bias[j];for(int k=0;k<D;k++)sum+=a[row*D+k]*w[j*D+k];ref[row*O+j]=sum;}
 NNModel *m=NULL;R(Model_create(&m));R(Model_addOperand(m,&aop));R(Model_addOperand(m,&wop));R(Model_addOperand(m,&bop));R(Model_addOperand(m,&scalar));R(Model_addOperand(m,&oop));
 int32_t activation=0;R(Model_setOperandValue(m,1,quant?(void*)wq:(void*)w,quant?sizeof(wq):sizeof(w)));R(Model_setOperandValue(m,2,quant?(void*)bq:(void*)bias,quant?sizeof(bq):sizeof(bias)));R(Model_setOperandValue(m,3,&activation,sizeof(activation)));
 uint32_t ins[]={0,1,2,3},in[]={0},out[]={4};R(Model_addOperation(m,9,4,ins,1,out));R(Model_identifyInputsAndOutputs(m,1,in,1,out));R(Model_finish(m));
  for(uint32_t i=0;i<count;i++){
  NNDevice *d=NULL;int rc=_getDevice(i,&d);if(rc){msg("getDevice %u rc=%d\n",i,rc);continue;}
  const char* name="?";int32_t type=-1;int64_t feature=-1;Device_getName(d,&name);Device_getType(d,&type);Device_getFeatureLevel(d,&feature);
  const NNDevice* ds[]={d};bool supported=false;rc=Model_getSupportedOperationsForDevices(m,ds,1,&supported);msg("device=%s type=%d feature=%lld support_rc=%d fc_supported=%d\n",name,type,(long long)feature,rc,supported);
  if(rc||!supported)continue;
  NNCompilation *comp=NULL;double t=ms();rc=Compilation_createForDevices(m,ds,1,&comp);if(!rc)rc=Compilation_finish(comp);msg("compile_rc=%d compile_ms=%.3f\n",rc,ms()-t);
  if(!rc)for(int rep=0;rep<5;rep++){
   NNExecution *ex=NULL;t=ms();rc=Execution_create(comp,&ex);if(!rc)rc=Execution_setInput(ex,0,NULL,quant?(void*)aq:(void*)a,quant?sizeof(aq):sizeof(a));if(!rc)rc=Execution_setOutput(ex,0,NULL,quant?(void*)oq:(void*)o,quant?sizeof(oq):sizeof(o));if(!rc)rc=Execution_compute(ex);
   int bad=0;if(!rc)for(int k=0;k<B*O;k++){float expected=ref[k];if(quant){if(expected>127)expected=127;if(expected< -128)expected=-128;}if((quant?(float)oq[k]-128:o[k])!=expected)bad++;}
   msg("rep=%d rc=%d verified=%d/16384 execution_ms=%.3f\n",rep,rc,rc?0:B*O-bad,ms()-t);
   if(ex)Execution_free(ex);if(rc)break;
  }if(comp)Compilation_free(comp);
 }Model_free(m);}
 done: return (*e)->NewStringUTF(e,report);
}
