public class NativeProbe { static {System.load("/data/local/tmp/libpoco-research-nnapi-20261219.so");} static native String run(); public static void main(String[] args){System.out.println(run());} }
