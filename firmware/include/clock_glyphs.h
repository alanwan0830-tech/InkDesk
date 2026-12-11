#pragma once
#include <stdint.h>
// Matches the approved Paper dot-clock glyphs.
constexpr uint8_t CLOCK_GLYPHS[12][12] = {
    {126,255,195,195,195,195,195,195,195,195,255,126},
    {12,28,60,12,12,12,12,12,12,12,63,63},
    {126,255,195,3,3,15,62,120,224,192,255,255},
    {126,255,3,3,7,62,62,7,3,3,255,126},
    {195,195,195,195,195,255,255,3,3,3,3,3},
    {255,255,192,192,254,255,3,3,3,195,255,126},
    {126,255,192,192,254,255,195,195,195,195,255,126},
    {255,255,3,6,6,12,12,24,24,48,48,48},
    {126,255,195,195,195,126,126,195,195,195,255,126},
    {126,255,195,195,195,255,127,3,3,3,255,126},
    {0,0,3,3,0,0,0,0,3,3,0,0},
    {0,0,0,0,0,255,255,0,0,0,0,0}
};

// Centre the ink bounds, including when a narrow 1 leads or ends the time.
template<class DrawDot>
inline void drawClockDots(const char* text, DrawDot drawDot) {
    int first=800, last=0, offset=0;
    for (int pass=0; pass<2; ++pass) {
        int column=0;
        for (const char* ch=text; *ch; ++ch) {
            int index=*ch==':' ? 10 : (*ch=='-' ? 11 : *ch-'0');
            int width=*ch==':' ? 2 : 8;
            for (int row=0; row<12; ++row) for (int col=0; col<width; ++col) {
                if (!(CLOCK_GLYPHS[index][row] & (1U<<(width-col-1)))) continue;
                int x=((column+col)*558+50)/100;
                if (pass==0) {
                    if (x<first) first=x;
                    if (x>last) last=x;
                } else drawDot(offset+x,82+(row*765+50)/100);
            }
            column+=width+1;
        }
        offset=(800-first-last-4)/2;
    }
}
