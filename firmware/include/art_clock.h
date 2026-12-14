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
// Keep partial-refresh edges outside the black leaves, not at the glyph
// atlas bounds. Split inside the white seam so each half is driven once.
inline void flipWindows(bool hourTurns, Rect& upper, Rect& lower) {
    const int left=hourTurns ? 40 : 408;
    constexpr int right=768, top=64, seam=234, bottom=412;
    upper={left,top,right-left,seam-top};
    lower={left,seam,right-left,bottom-seam};
}
// A clock correction bypasses the animation. Refresh the whole affected
// half of the face, keeping the title strip on its normal dirty bounds.
inline Rect directWindow(unsigned page, Rect region, Rect changed) {
    return page==FLIP_PAGE && region.y>=64 ? region : changed;
}
inline uint32_t beijingDay(uint32_t epoch) { return (epoch+8*3600)/86400; }
}
