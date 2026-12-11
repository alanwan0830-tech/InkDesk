#pragma once
#include "paper_core.h"

namespace paper {
constexpr unsigned FLIP_PAGE = 5, BOOK_PAGE = FLIP_PAGE + 1;
inline bool isArtPage(unsigned page) { return page == FLIP_PAGE || page == BOOK_PAGE; }

constexpr Rect FLIP_REGIONS[] = {
    {0,0,400,64}, {400,0,400,64}, {0,64,400,416}, {400,64,400,416}
};
constexpr Rect BOOK_REGIONS[] = {
    {0,0,536,408}, {536,0,264,480}, {0,408,152,72}, {152,408,384,72}
};
constexpr Rect ART_PATCHES[] = {
    {80,128,272,224}, {448,128,272,224}, {48,416,32,32}, {80,416,40,32}
};
constexpr unsigned ART_COUNTS[] = {24,60,24,60};
inline void stampArtTime(uint8_t* pixels, const uint8_t* atlas, unsigned page, int hour, int minute) {
    if (!isArtPage(page) || hour<0 || hour>=24 || minute<0 || minute>=60) return;
    const uint8_t* bank = atlas + 2 * IMAGE_SIZE;
    for (unsigned i=0; i<4; ++i) {
        Rect r = ART_PATCHES[i];
        int bytes = r.w/8;
        if ((i<2) == (page==FLIP_PAGE)) {
            const uint8_t* patch = bank + (i%2 ? minute : hour)*bytes*r.h;
            for (int row=0; row<r.h; ++row)
                memcpy(pixels+(r.y+row)*STRIDE+r.x/8,patch+row*bytes,bytes);
        }
        bank += ART_COUNTS[i]*bytes*r.h;
    }
}
// Project the new underside just past the hinge. The upper digits are already
// revealed; below the moving free edge the previous minute is still visible.
inline void flipIntermediate(uint8_t* middle,const uint8_t* previous,const uint8_t* next,bool hourTurns) {
    memcpy(middle,previous,IMAGE_SIZE);
    constexpr int hingeBottom=237, leafHeight=152, projected=44;
    for (int card=hourTurns ? 0 : 1; card<2; ++card) {
        const Rect box=ART_PATCHES[card];
        const int byteX=box.x/8, bytes=box.w/8;
        for (int y=box.y; y<hingeBottom+projected; ++y) {
            const int sourceY=y<hingeBottom ? y : hingeBottom+(y-hingeBottom)*leafHeight/projected;
            memcpy(middle+y*STRIDE+byteX,next+sourceY*STRIDE+byteX,bytes);
        }
        memset(middle+(hingeBottom+projected-1)*STRIDE+byteX+1,0xff,bytes-2);
    }
}
inline uint32_t beijingDay(uint32_t epoch) { return (epoch+8*3600)/86400; }
}
