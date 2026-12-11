#include "panel.h"
#include <Arduino.h>
#include <cassert>
#include <algorithm>
uint32_t fakeMillis=0;
bool fakeBusy=false;
int fakeDC=0,failAtRefresh=0;
std::vector<int> transport;
SerialMock Serial;
std::vector<uint8_t> payload(int command,int occurrence=1) {
    std::vector<uint8_t> result;
    bool found=false;
    for(int item:transport) {
        if(item<256){if(found)break;found=item==command && --occurrence==0;}
        else if(found)result.push_back(item&255);
    }
    return result;
}
int main() {
    PaperPanel panel;panel.begin();
    std::vector<uint8_t> before(paper::IMAGE_SIZE,0xaa),after(paper::IMAGE_SIZE,0x55);
    assert(panel.refresh(before.data(),after.data(),{792,479,8,1},false));
    assert(payload(0x90)==std::vector<uint8_t>({3,24,3,31,1,223,1,223,1}));
    assert(payload(0x10)==std::vector<uint8_t>({0xaa}));
    assert(payload(0x13)==std::vector<uint8_t>({0x55}));
    transport.clear();
    assert(panel.refresh(before.data(),after.data(),{0,0,800,480},true));
    assert(payload(0x90)==std::vector<uint8_t>({0,0,3,31,0,0,1,223,1}));
    assert(payload(0x10).size()==paper::IMAGE_SIZE);
    assert(payload(0x13).size()==paper::IMAGE_SIZE);
    std::vector<uint8_t> mid(paper::IMAGE_SIZE,0x77);
    transport.clear();
    assert(panel.refresh(before.data(),after.data(),{448,128,272,224},false,mid.data()));
    for(int cmd : {0x04,0x02,0x07}) assert(std::count(transport.begin(),transport.end(),cmd)==1);
    for(int cmd : {0x91,0x12,0x92}) assert(std::count(transport.begin(),transport.end(),cmd)==2);
    assert(payload(0x13,1)==payload(0x10,2));
    assert(payload(0x13,1).front()==0x77 && payload(0x13,2).front()==0x55);
    for(int failed : {1,2}) {
        failAtRefresh=failed;fakeBusy=false;transport.clear();
        assert(!panel.refresh(before.data(),after.data(),{0,0,8,1},false,mid.data()));
        assert(std::count(transport.begin(),transport.end(),0x12)==failed);
        assert(std::count(transport.begin(),transport.end(),0x07)==0);
    }
    fakeBusy=true;fakeMillis=0;transport.clear();
    assert(!panel.refresh(before.data(),after.data(),{0,0,8,1},false));
    assert(fakeMillis>=20000 && fakeMillis<21000);
    assert(payload(0x12).empty());
    assert(!panel.refresh(before.data(),after.data(),{799,0,8,1},false));
}
