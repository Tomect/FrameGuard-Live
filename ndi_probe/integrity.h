#pragma once
#include <array>
#include <cstddef>
#include <cmath>
#include <cstdint>
#include <algorithm>

// SDK-independent, deterministic pixel analysis. Input is packed BGRX/BGRA.
struct Integrity {
    static constexpr int side=24, n=side*side;
    using Sample=std::array<double,n*3>;
    Sample anchor{};
    double last=-1, still_since=-1, black_since=-1, brightness=-1, change=-1;
    int width=0,height=0;
    bool valid=false;
    void reset(){last=still_since=black_since=brightness=change=-1;valid=false;width=height=0;}
    bool update(const uint8_t* data,int w,int h,int stride,double now,double black_limit,double freeze_limit,double gap){
        if(!data||w<1||h<1||w>16384||h>16384||stride<w*4||stride>262144){reset();return false;}
        Sample sample{};double sum=0,diff=0;
        bool fresh=!valid||w!=width||h!=height||now-last>gap||now<last;
        if(fresh)reset();
        for(int y=0;y<side;y++)for(int x=0;x<side;x++){
            const auto* p=data+static_cast<std::size_t>((2*y+1)*h/(2*side))*stride+((2*x+1)*w/(2*side))*4;
            int i=(y*side+x)*3;
            for(int k=0;k<3;k++){sample[i+k]=p[k];diff+=std::abs(sample[i+k]-anchor[i+k]);}
            sum+=0.0722*p[0]+0.7152*p[1]+0.2126*p[2];
        }
        brightness=sum/n/255*100;change=fresh?0:diff/(n*3)/255*100;
        // Compare with a reference frame, not just the previous frame, so cumulative movement counts.
        if(fresh||freeze_limit<0||change>freeze_limit){anchor=sample;still_since=-1;}
        else if(still_since<0)still_since=last;
        if(black_limit>=0 && brightness<=black_limit){if(black_since<0)black_since=now;}else black_since=-1;
        last=now;width=w;height=h;valid=true;return true;
    }
    double black_age() const{return black_since<0?-1:last-black_since;}
    double frozen_age() const{return still_since<0?-1:last-still_since;}
};
