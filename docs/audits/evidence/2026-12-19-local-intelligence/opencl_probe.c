#include <jni.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <dlfcn.h>
#include <time.h>
#include <stdarg.h>
typedef int32_t cl_int;typedef uint32_t cl_uint;typedef uint64_t cl_bitfield;typedef intptr_t cl_context_properties;typedef void* handle;
static char report[8192];static size_t pos;
static void msg(const char*fmt,...){va_list ap;va_start(ap,fmt);int n=vsnprintf(report+pos,sizeof(report)-pos,fmt,ap);va_end(ap);if(n>0 && (size_t)n<sizeof(report)-pos)pos+=n;}
static double ms(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.0+t.tv_nsec/1e6;}
#define FN(ret,name,args) ret (*name) args=dlsym(h,#name);if(!name){msg("missing %s\n",#name);goto done;}
#define R(call) do{int rc=(call);if(rc){msg("%s rc=%d\n",#call,rc);goto done;}}while(0)
#define H(name,call) handle name=(call);if(!name||err){msg("%s rc=%d\n",#name,err);goto done;}
JNIEXPORT jstring JNICALL Java_local_poco_research_AccelerationProbe_opencl(JNIEnv *e,jclass cls){
 (void)cls;pos=0;report[0]=0;void*h=dlopen("libOpenCL.so",RTLD_NOW|RTLD_LOCAL);if(!h){msg("dlopen failed: %s",dlerror());goto done;}
 FN(cl_int,clGetPlatformIDs,(cl_uint,handle*,cl_uint*));FN(cl_int,clGetPlatformInfo,(handle,cl_uint,size_t,void*,size_t*));FN(cl_int,clGetDeviceIDs,(handle,cl_bitfield,cl_uint,handle*,cl_uint*));FN(cl_int,clGetDeviceInfo,(handle,cl_uint,size_t,void*,size_t*));
 FN(handle,clCreateContext,(const cl_context_properties*,cl_uint,const handle*,void*,void*,cl_int*));FN(handle,clCreateCommandQueue,(handle,handle,cl_bitfield,cl_int*));FN(handle,clCreateProgramWithSource,(handle,cl_uint,const char**,const size_t*,cl_int*));FN(cl_int,clBuildProgram,(handle,cl_uint,const handle*,const char*,void*,void*));FN(cl_int,clGetProgramBuildInfo,(handle,handle,cl_uint,size_t,void*,size_t*));FN(handle,clCreateKernel,(handle,const char*,cl_int*));FN(handle,clCreateBuffer,(handle,cl_bitfield,size_t,void*,cl_int*));FN(cl_int,clSetKernelArg,(handle,cl_uint,size_t,const void*));FN(cl_int,clEnqueueNDRangeKernel,(handle,handle,cl_uint,const size_t*,const size_t*,const size_t*,cl_uint,const handle*,handle*));FN(cl_int,clFinish,(handle));FN(cl_int,clEnqueueReadBuffer,(handle,handle,cl_uint,size_t,size_t,void*,cl_uint,const handle*,handle*));
 cl_uint n=0;handle p=NULL,d=NULL;R(clGetPlatformIDs(1,&p,&n));msg("platforms=%u\n",n);char name[512]={0};R(clGetPlatformInfo(p,0x0902,sizeof(name),name,NULL));msg("platform=%s\n",name);R(clGetDeviceIDs(p,4,1,&d,&n));msg("gpu_devices=%u\n",n);R(clGetDeviceInfo(d,0x102B,sizeof(name),name,NULL));msg("device=%s\n",name);R(clGetDeviceInfo(d,0x102F,sizeof(name),name,NULL));msg("version=%s\n",name);
 cl_int err=0; H(ctx,clCreateContext(NULL,1,&d,NULL,NULL,&err));H(queue,clCreateCommandQueue(ctx,d,0,&err));
 const char* src="__kernel void mat(__global const float* a,__global const float* b,__global float* c){uint x=get_global_id(0),y=get_global_id(1);float sum=0;for(uint k=0;k<128;k++)sum+=a[y*128+k]*b[k*128+x];c[y*128+x]=sum;}";
 H(prog,clCreateProgramWithSource(ctx,1,&src,NULL,&err));err=clBuildProgram(prog,1,&d,NULL,NULL,NULL);if(err){char build[2048]={0};clGetProgramBuildInfo(prog,d,0x1183,sizeof(build),build,NULL);msg("build_rc=%d log=%s\n",err,build);goto done;}
 H(kernel,clCreateKernel(prog,"mat",&err));static float a[16384],b[16384],out[16384];for(int i=0;i<16384;i++){a[i]=(i%13)-6;b[i]=(i%11)-5;}
 H(aa,clCreateBuffer(ctx,4|32,sizeof(a),a,&err));H(bb,clCreateBuffer(ctx,4|32,sizeof(b),b,&err));H(cc,clCreateBuffer(ctx,2,sizeof(out),NULL,&err));R(clSetKernelArg(kernel,0,sizeof(aa),&aa));R(clSetKernelArg(kernel,1,sizeof(bb),&bb));R(clSetKernelArg(kernel,2,sizeof(cc),&cc));
 size_t g[]={128,128},l[]={8,8};for(int i=0;i<11;i++){double t=ms();R(clEnqueueNDRangeKernel(queue,kernel,2,NULL,g,l,0,NULL,NULL));R(clFinish(queue));msg("rep=%d dispatch_finish_ms=%.3f\n",i,ms()-t);}
 R(clEnqueueReadBuffer(queue,cc,1,0,sizeof(out),out,0,NULL,NULL));int bad=0;for(int i=0;i<128;i++)for(int j=0;j<128;j++){float v=0;for(int k=0;k<128;k++)v+=a[i*128+k]*b[k*128+j];if(v!=out[i*128+j])bad++;}msg("matrix=128x128 verified=%d/16384\n",16384-bad);
 done:return (*e)->NewStringUTF(e,report);
}
