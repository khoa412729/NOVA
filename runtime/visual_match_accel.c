/* Pixel scoring only. No file, process, display or input access. */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
int poco_coarse_scores(const uint8_t *src, const uint8_t *tpl,
    int w, int h, int tw, int th, const int *pts, int n, uint32_t *out) {
    if (!src || !tpl || !pts || !out || w<1 || h<1 || tw<1 || th<1 ||
        tw>w || th>h || n<1) return -1;
    int cols=w-tw+1, rows=h-th+1;
    for (int j=0;j<n;j++) {
        if (pts[j*3]<0 || pts[j*3]>=tw || pts[j*3+1]<0 || pts[j*3+1]>=th ||
            pts[j*3+2]!=(pts[j*3+1]*tw+pts[j*3])*3) return -1;
    }
    for (int y=0;y<rows;y++) for (int x=0;x<cols;x++) {
        uint32_t sum=0;
        size_t base=((size_t)y*w+x)*3;
        for (int j=0;j<n;j++) {
            size_t a=base+((size_t)pts[j*3+1]*w+pts[j*3])*3;
            int b=pts[j*3+2];
            sum+=(uint32_t)(abs((int)src[a]-tpl[b])+abs((int)src[a+1]-tpl[b+1])+abs((int)src[a+2]-tpl[b+2]));
        }
        out[(size_t)y*cols+x]=sum;
    }
    return 0;
}
