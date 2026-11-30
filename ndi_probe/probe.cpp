// WP-00: standalone feasibility probe. Requires a locally installed official NDI SDK.
#include <Processing.NDI.Lib.h>
#include <chrono>
#include <iostream>
#include <string>
#include <thread>
#include <cstring>
#include <algorithm>
#include <cmath>
#include "integrity.h"
using Clock=std::chrono::steady_clock;
// The machine-readable watch protocol uses one flushed CSV record every 100 ms.
// Sample RGB directly from the existing receiver; no second NDI connection.
static void thumbnail(const NDIlib_video_frame_v2_t& v){
    if(!v.p_data || v.xres<1 || v.yres<1 || v.xres>16384 || v.yres>16384 || v.line_stride_in_bytes<v.xres*4) return;
    if(v.FourCC!=NDIlib_FourCC_video_type_BGRA && v.FourCC!=NDIlib_FourCC_video_type_BGRX) return;
    const int w=std::max(1,160*v.xres/std::max(v.xres,v.yres));
    const int h=std::max(1,160*v.yres/std::max(v.xres,v.yres));
    static const char hex[]="0123456789abcdef";
    std::string rgb;rgb.reserve(w*h*6);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        const auto* px=v.p_data+(y*v.yres/h)*v.line_stride_in_bytes+(x*v.xres/w)*4;
        for(int k=2;k>=0;k--){unsigned char b=px[k];rgb+=hex[b>>4];rgb+=hex[b&15];}
    }
    std::cout<<"T,"<<w<<','<<h<<','<<rgb<<std::endl;
}
static int watch(const char* name,const char* address,double preview_interval,double black_limit,double freeze_limit,double gap){
    if(!NDIlib_initialize()){std::cerr<<"NDI initialisation failed\n";return 1;}
    NDIlib_recv_create_v3_t settings{};
    settings.source_to_connect_to.p_ndi_name=name;
    settings.source_to_connect_to.p_url_address=address && *address?address:nullptr;
    const bool analyse=black_limit>=0||freeze_limit>=0;
    const bool rgb=preview_interval>0||analyse;
    settings.color_format=rgb?NDIlib_recv_color_format_BGRX_BGRA:NDIlib_recv_color_format_fastest;
    settings.bandwidth=NDIlib_recv_bandwidth_lowest;
    settings.allow_video_fields=!rgb;
    settings.p_ndi_recv_name="FrameGuard Live";
    auto receiver=NDIlib_recv_create_v3(&settings);
    if(!receiver){NDIlib_destroy();return 1;}
    auto start=Clock::now(),last=start,report=start;
    Integrity integrity;
    unsigned frames=0; bool ever=false; int w=0,h=0; auto last_preview=start; bool preview_sent=false;
    while(true){
        NDIlib_video_frame_v2_t v{};
        auto type=NDIlib_recv_capture_v3(receiver,&v,nullptr,nullptr,50);
        if(type==NDIlib_frame_type_video){last=Clock::now();ever=true;frames++;w=v.xres;h=v.yres;
            if(analyse){
                if(v.FourCC==NDIlib_FourCC_video_type_BGRA || v.FourCC==NDIlib_FourCC_video_type_BGRX)
                    integrity.update(v.p_data,v.xres,v.yres,v.line_stride_in_bytes,std::chrono::duration<double>(last-start).count(),black_limit,freeze_limit,gap);
                else integrity.reset();
            }
            if(preview_interval>0 && (!preview_sent || std::chrono::duration<double>(last-last_preview).count()>=preview_interval)){
                thumbnail(v);last_preview=last;preview_sent=true;
            }
            NDIlib_recv_free_video_v2(receiver,&v);}
        auto now=Clock::now();double dt=std::chrono::duration<double>(now-report).count();
        if(dt>=0.1){
            if(analyse && std::chrono::duration<double>(now-last).count()>gap)integrity.reset();
            std::cout<<"W,"<<std::chrono::duration<double>(now-start).count()<<','<<frames<<','<<std::chrono::duration<double>(now-last).count()<<','<<w<<','<<h<<','<<ever;
            if(analyse)std::cout<<','<<integrity.brightness<<','<<integrity.black_age()<<','<<integrity.frozen_age()<<','<<integrity.change;
            std::cout<<std::endl;
            frames=0;report=now;
            if(!std::cout)break;
        }
    }
    NDIlib_recv_destroy(receiver);NDIlib_destroy();return 0;
}
int main(int argc,char** argv){
    if(argc==2 && std::string(argv[1])=="self-test"){
        if(!NDIlib_initialize()){std::cerr<<"NDI initialisation failed\n";return 1;}
        NDIlib_destroy();std::cout<<"NDI runtime initialised successfully\n";return 0;
    }
    if(argc>=2 && std::string(argv[1])=="watch"){
        if(argc!=4 && argc!=5 && argc!=8)return 2;
        double interval=0,black=-1,freeze=-1,gap=.35;
        try{if(argc>=5)interval=std::stod(argv[4]);if(argc==8){black=std::stod(argv[5]);freeze=std::stod(argv[6]);gap=std::stod(argv[7]);}}catch(...){return 2;}
        if(!std::isfinite(interval)||interval<0||interval>60||(interval>0&&interval<1)||!std::isfinite(black)||black< -1||black>100||!std::isfinite(freeze)||freeze< -1||freeze>100||!std::isfinite(gap)||gap<=0||gap>1)return 2;
        return watch(argv[2],argv[3],interval,black,freeze,gap);
    }
    if(argc<2 || (std::string(argv[1])!="scan" && std::string(argv[1])!="monitor")){
        std::cerr<<"Usage: ndi_probe scan | ndi_probe monitor 'exact NDI source name' [seconds] [low|high]\n"; return 2;
    }
    const bool scanning=std::string(argv[1])=="scan";
    if(!scanning && argc<3){std::cerr<<"Source name required\n";return 2;}
    int seconds=30; try{if(argc>3)seconds=std::stoi(argv[3]);}catch(...){return 2;}
    if(seconds<1||seconds>3600)return 2;
    if(!NDIlib_initialize()){std::cerr<<"NDI initialisation failed\n";return 1;}
    NDIlib_find_create_t opts{}; opts.show_local_sources=true;
    auto finder=NDIlib_find_create_v2(&opts);
    if(!finder){NDIlib_destroy();return 1;}
    auto until=Clock::now()+std::chrono::seconds(5);
    while(Clock::now()<until) NDIlib_find_wait_for_sources(finder,250);
    uint32_t count=0; const auto* sources=NDIlib_find_get_current_sources(finder,&count);
    if(scanning){for(uint32_t i=0;i<count;i++)std::cout<<(sources[i].p_ndi_name?sources[i].p_ndi_name:"")<<"\t"<<(sources[i].p_url_address?sources[i].p_url_address:"")<<"\n";std::cerr<<count<<" source(s) found\n";NDIlib_find_destroy(finder);NDIlib_destroy();return 0;}
    const NDIlib_source_t* chosen=nullptr; unsigned matches=0;
    for(uint32_t i=0;i<count;i++)if(sources[i].p_ndi_name && std::strcmp(sources[i].p_ndi_name,argv[2])==0){chosen=&sources[i];matches++;}
    if(matches!=1){std::cerr<<"Expected one exact source match; found "<<matches<<"\n";NDIlib_find_destroy(finder);NDIlib_destroy();return 1;}
    // Copy source strings before any finder operation can invalidate its array.
    std::string name=chosen->p_ndi_name, addr=chosen->p_url_address?chosen->p_url_address:"";
    NDIlib_recv_create_v3_t settings{};settings.source_to_connect_to.p_ndi_name=name.c_str();settings.source_to_connect_to.p_url_address=addr.empty()?nullptr:addr.c_str();settings.color_format=NDIlib_recv_color_format_fastest;settings.bandwidth=argc>4&&std::string(argv[4])=="high"?NDIlib_recv_bandwidth_highest:NDIlib_recv_bandwidth_lowest;settings.allow_video_fields=true;settings.p_ndi_recv_name="FrameGuard Live feasibility probe";
    auto receiver=NDIlib_recv_create_v3(&settings);NDIlib_find_destroy(finder);
    if(!receiver){std::cerr<<"Receiver creation failed\n";NDIlib_destroy();return 1;}
    auto start=Clock::now(), last=start, report=start;unsigned frames=0,total=0;bool ever=false;
    std::cout<<"elapsed_s,frames_since_report,seconds_since_last_frame,width,height\n";int w=0,h=0;
    while(Clock::now()-start<std::chrono::seconds(seconds)){
        NDIlib_video_frame_v2_t v{};auto type=NDIlib_recv_capture_v3(receiver,&v,nullptr,nullptr,100);
        if(type==NDIlib_frame_type_video){last=Clock::now();ever=true;frames++;total++;w=v.xres;h=v.yres;NDIlib_recv_free_video_v2(receiver,&v);}
        auto now=Clock::now();if(now-report>=std::chrono::seconds(1)){std::cout<<std::chrono::duration<double>(now-start).count()<<','<<frames<<','<<std::chrono::duration<double>(now-last).count()<<','<<w<<','<<h<<std::endl;frames=0;report=now;}
    }
    NDIlib_recv_destroy(receiver);NDIlib_destroy();std::cerr<<"Total frames: "<<total<<"\n";return ever?0:3;
}
