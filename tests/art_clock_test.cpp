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
    for (int i : {2,3}) {
        Rect part=directWindow(FLIP_PAGE,FLIP_REGIONS[i],ART_PATCHES[i-2]);
        assert(validRect(part) && part.x==(i-2)*400 && part.w==400);
        assert(part.y==64 && part.y+part.h==HEIGHT);
    }
    Rect small={448,24,64,16};
    assert(directWindow(FLIP_PAGE,FLIP_REGIONS[1],small).w==64);
    assert(directWindow(BOOK_PAGE,BOOK_REGIONS[2],ART_PATCHES[2]).w==32);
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
                Rect upper,lower;
                flipWindows(hourTurns,upper,lower);
                assert(validRect(upper) && validRect(lower));
                assert(upper.y+upper.h==234 && lower.y==234);
                assert(upper.x==(hourTurns ? 40 : 408) && lower.x==upper.x);
                // The 19:49 photo showed the 272x224 stamp as a darker inset.
                // Both windows must cover the whole leaf and its offset outline.
                assert(upper.y<=65 && lower.y+lower.h>=410);
                for (Rect part : {upper,lower}) {
                    assert(part.x+part.w>=763);
                    if(!hourTurns) assert(part.x>=400 && part.x<414);
                }
                mid=before;
                for (Rect part : {upper,lower}) {
                    for(int y=part.y;y<part.y+part.h;++y) {
                        int offset=y*STRIDE+part.x/8;
                        memcpy(mid.data()+offset,after.data()+offset,part.w/8);
                    }
                    if (part.y==upper.y) {
                        assert(mid!=before && mid!=after);
                        for(int y=0;y<HEIGHT;++y) {
                            const auto& expected=y<234 ? after : before;
                            assert(!memcmp(mid.data()+y*STRIDE,expected.data()+y*STRIDE,STRIDE));
                        }
                    }
                }
                assert(mid==after);
            }
            before.swap(after);
        }
    }
}
