import android.opengl.*;
import java.nio.*;
import java.util.*;
public class GpuProbe {
 static void check(boolean b,String m){ if(!b)throw new RuntimeException(m+" egl="+EGL14.eglGetError()+" gl="+GLES31.glGetError()); }
 static FloatBuffer buf(float[] a){FloatBuffer b=ByteBuffer.allocateDirect(a.length*4).order(ByteOrder.nativeOrder()).asFloatBuffer();b.put(a).position(0);return b;}
 public static void main(String[] args){
 EGLDisplay d=EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
 int[] ver=new int[2];check(EGL14.eglInitialize(d,ver,0,ver,1),"eglInitialize");
 EGLConfig[] c=new EGLConfig[1];int[] n=new int[1];
 check(EGL14.eglChooseConfig(d,new int[]{EGL14.EGL_RENDERABLE_TYPE,0x40,EGL14.EGL_SURFACE_TYPE,EGL14.EGL_PBUFFER_BIT,EGL14.EGL_NONE},0,c,0,1,n,0)&&n[0]>0,"config");
 EGLContext ctx=EGL14.eglCreateContext(d,c[0],EGL14.EGL_NO_CONTEXT,new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION,3,EGL14.EGL_NONE},0);
 EGLSurface surf=EGL14.eglCreatePbufferSurface(d,c[0],new int[]{EGL14.EGL_WIDTH,1,EGL14.EGL_HEIGHT,1,EGL14.EGL_NONE},0);
 check(EGL14.eglMakeCurrent(d,surf,surf,ctx),"makeCurrent");
 System.out.println("vendor="+GLES31.glGetString(GLES31.GL_VENDOR)+" renderer="+GLES31.glGetString(GLES31.GL_RENDERER)+" version="+GLES31.glGetString(GLES31.GL_VERSION));
 int N=128,L=N*N;float[] a=new float[L],b=new float[L],ref=new float[L];
 for(int i=0;i<L;i++){a[i]=(i%13)-6;b[i]=(i%11)-5;}
 long cpu=System.nanoTime();
 for(int i=0;i<N;i++)for(int j=0;j<N;j++){float v=0;for(int k=0;k<N;k++)v+=a[i*N+k]*b[k*N+j];ref[i*N+j]=v;}
 System.out.println("cpu_reference_ms="+(System.nanoTime()-cpu)/1e6);
 String src="#version 310 es\nlayout(local_size_x=8,local_size_y=8) in;\nlayout(std430,binding=0) readonly buffer A{float a[];};\nlayout(std430,binding=1) readonly buffer B{float b[];};\nlayout(std430,binding=2) writeonly buffer C{float c[];};\nvoid main(){uint x=gl_GlobalInvocationID.x;uint y=gl_GlobalInvocationID.y;float sum=0.0;for(uint k=0u;k<128u;k++)sum+=a[y*128u+k]*b[k*128u+x];c[y*128u+x]=sum;}\n";
 int sh=GLES31.glCreateShader(GLES31.GL_COMPUTE_SHADER);GLES31.glShaderSource(sh,src);GLES31.glCompileShader(sh);int[] status=new int[1];GLES31.glGetShaderiv(sh,GLES31.GL_COMPILE_STATUS,status,0);check(status[0]==1,GLES31.glGetShaderInfoLog(sh));
 int prog=GLES31.glCreateProgram();GLES31.glAttachShader(prog,sh);GLES31.glLinkProgram(prog);GLES31.glGetProgramiv(prog,GLES31.GL_LINK_STATUS,status,0);check(status[0]==1,GLES31.glGetProgramInfoLog(prog));
 int[] ids=new int[3];GLES31.glGenBuffers(3,ids,0);for(int i=0;i<3;i++){GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,ids[i]);GLES31.glBufferData(GLES31.GL_SHADER_STORAGE_BUFFER,L*4,i==0?buf(a):i==1?buf(b):null,GLES31.GL_DYNAMIC_DRAW);GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER,i,ids[i]);}
 GLES31.glUseProgram(prog);double[] times=new double[11];
 for(int t=0;t<times.length;t++){long start=System.nanoTime();GLES31.glDispatchCompute(N/8,N/8,1);GLES31.glMemoryBarrier(GLES31.GL_SHADER_STORAGE_BARRIER_BIT|GLES31.GL_BUFFER_UPDATE_BARRIER_BIT);GLES31.glFinish();times[t]=(System.nanoTime()-start)/1e6;check(GLES31.glGetError()==0,"dispatch");}
 GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,ids[2]);Buffer mapped=GLES31.glMapBufferRange(GLES31.GL_SHADER_STORAGE_BUFFER,0,L*4,GLES31.GL_MAP_READ_BIT);check(mapped instanceof ByteBuffer,"map");FloatBuffer out=((ByteBuffer)mapped).order(ByteOrder.nativeOrder()).asFloatBuffer();int bad=0;float max=0;for(int i=0;i<L;i++){float v=out.get(i);if(v!=ref[i])bad++;max=Math.max(max,Math.abs(v-ref[i]));}GLES31.glUnmapBuffer(GLES31.GL_SHADER_STORAGE_BUFFER);
 System.out.println("matrix="+N+"x"+N+" verified="+(L-bad)+"/"+L+" max_abs_error="+max+" dispatch_finish_ms="+Arrays.toString(times));
 GLES31.glDeleteBuffers(3,ids,0);GLES31.glDeleteProgram(prog);GLES31.glDeleteShader(sh);EGL14.eglDestroySurface(d,surf);EGL14.eglDestroyContext(d,ctx);EGL14.eglTerminate(d);
 check(bad==0,"incorrect results");
 }
}
