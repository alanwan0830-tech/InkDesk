#include "art_clock.h"
#include <cassert>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>
using namespace paper;

int main(int argc, char** argv) {
    assert(argc==2);
    std::ifstream file(argv[1],std::ios::binary);
    std::vector<uint8_t> atlas((std::istreambuf_iterator<char>(file)),{});
    size_t expected=2*IMAGE_SIZE;
    for(unsigned i=0;i<4;++i)
        expected+=ART_COUNTS[i]*ART_PATCHES[i].w/8*ART_PATCHES[i].h;
    assert(atlas.size()==expected);
    assert(beijingDay(1797004800)!=beijingDay(1797004800-1)); // Beijing midnight
    for(unsigned page : {FLIP_PAGE,BOOK_PAGE}) {
        const uint8_t* base=atlas.data()+(page-FLIP_PAGE)*IMAGE_SIZE;
        std::vector<uint8_t> before(base,base+IMAGE_SIZE), after=before;
        stampArtTime(before.data(),atlas.data(),page,23,59);
        const Rect* regions=page==FLIP_PAGE ? FLIP_REGIONS : BOOK_REGIONS;
        std::vector<uint8_t> mid(IMAGE_SIZE);
        for(int minute=0; minute<1440; ++minute) {
            after.assign(base,base+IMAGE_SIZE);
            stampArtTime(after.data(),atlas.data(),page,minute/60,minute%60);
            for(int i=0;i<4;++i) {
                Rect window;
                bool dirty=dirtyBounds(before.data(),after.data(),regions[i],window);
                bool expectedDirty=page==BOOK_PAGE ? i==2 : i==3 || (i==2 && minute%60==0);
                assert(dirty==expectedDirty);
                if(dirty){
                    assert(validRect(window));
                    if(minute==17*60+15 || minute==10*60 || minute==0)
                        std::printf("%u %02d:%02d %d %d %d %d\n",page,minute/60,minute%60,window.x,window.y,window.w,window.h);
                }
            }
            if (page==FLIP_PAGE) {
                bool hourTurns=minute%60==0;
                flipIntermediate(mid.data(),before.data(),after.data(),hourTurns);
                assert(mid!=before && mid!=after);
                // Both source images must remain intact. Only the actual rotating
                // cards can differ, and the previous lower leaf stays below y=280.
                for(int y=0;y<HEIGHT;++y) {
                    if(y<128 || y>280) {
                        assert(!memcmp(mid.data()+y*STRIDE,before.data()+y*STRIDE,STRIDE));
                        continue;
                    }
                    int start=hourTurns ? ART_PATCHES[0].x/8 : ART_PATCHES[1].x/8;
                    assert(!memcmp(mid.data()+y*STRIDE,before.data()+y*STRIDE,start));
                    if(y<237) assert(!memcmp(mid.data()+y*STRIDE,after.data()+y*STRIDE,STRIDE));
                }
            }
            before.swap(after);
        }
    }
}
