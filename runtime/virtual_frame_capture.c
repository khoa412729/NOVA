/* Capture only the explicitly selected authenticated private X11 framebuffer. */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned char component(unsigned long px,unsigned long mask) {
    if (!mask) return 0;
    unsigned shift=0;while (!(mask&1)) {mask>>=1;shift++;}
    return (unsigned char)((((px>>shift)&mask)*255+mask/2)/mask);
}
int main(int argc,char **argv) {
    if(argc!=4) return 2;
    int w=atoi(argv[2]),h=atoi(argv[3]);
    if(w<=0||h<=0||w>8192||h>8192) return 2;
    Display *d=XOpenDisplay(argv[1]);if(!d)return 3;
    int s=DefaultScreen(d);
    if(DisplayWidth(d,s)!=w||DisplayHeight(d,s)!=h){XCloseDisplay(d);return 4;}
    XImage *im=XGetImage(d,RootWindow(d,s),0,0,w,h,AllPlanes,ZPixmap);
    if(!im){XCloseDisplay(d);return 5;}
    unsigned char *rgb=malloc((size_t)w*h*3);
    if(!rgb){XDestroyImage(im);XCloseDisplay(d);return 6;}
    int fast=im->bits_per_pixel==32&&im->byte_order==LSBFirst&&im->red_mask==0xff0000&&im->green_mask==0x00ff00&&im->blue_mask==0x0000ff;
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        unsigned char *o=rgb+((size_t)y*w+x)*3;
        if(fast){
            unsigned char *p=(unsigned char*)im->data+(size_t)y*im->bytes_per_line+(size_t)x*4;
            o[0]=p[2];o[1]=p[1];o[2]=p[0];
        } else {
            unsigned long p=XGetPixel(im,x,y);
            o[0]=component(p,im->red_mask);o[1]=component(p,im->green_mask);o[2]=component(p,im->blue_mask);
        }
    }
    size_t size=(size_t)w*h*3;int rc=fwrite(rgb,1,size,stdout)==size?0:7;
    free(rgb);XDestroyImage(im);XCloseDisplay(d);return rc;
}
