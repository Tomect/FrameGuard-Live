#include "integrity.h"
#include <cassert>
#include <vector>
#include <iostream>
int main(){
    Integrity t; std::vector<uint8_t> frame(32*24*4,0);
    auto set=[&](int v){for(size_t i=0;i<frame.size();i+=4){frame[i]=frame[i+1]=frame[i+2]=v;frame[i+3]=255;}};
    auto feed=[&](double now,int w=32,int h=24){return t.update(frame.data(),w,h,w*4,now,5,1,.35);};
    set(0);assert(feed(0));assert(t.brightness==0 && t.black_age()==0 && t.frozen_age()==-1);
    for(int i=1;i<=60;i++)assert(feed(i*.1));
    assert(t.black_age()>=5.99 && t.frozen_age()>=5.99);
    set(128);assert(feed(6.1));assert(t.black_age()==-1 && t.frozen_age()==-1 && t.brightness>49);
    for(int i=62;i<=75;i++)assert(feed(i*.1));
    assert(t.frozen_age()>1);
    set(129);assert(feed(7.6));assert(t.frozen_age()>1); // sub-threshold noise
    set(132);assert(feed(7.7));assert(t.frozen_age()==-1); // cumulative change vs anchor
    assert(feed(7.8));assert(t.frozen_age()>0);
    assert(feed(7.9,24,32));assert(t.frozen_age()==-1); // rotation resets reference
    assert(feed(8));assert(t.frozen_age()==-1); // new resolution again
    assert(feed(9));assert(t.frozen_age()==-1); // missing frames reset continuity
    assert(!t.update(nullptr,32,24,128,9.1,5,1,.35));assert(!t.valid);
    set(0);assert(t.update(frame.data(),32,24,128,9.2,-1,-1,.35));assert(t.black_age()==-1 && t.frozen_age()==-1);
    std::cout<<"Native pixel analysis: synthetic black, static, noise, movement, rotation, gap and invalid frame cases passed\n";
}
