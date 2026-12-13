#include "vga.h"
#include <cstdio>
#include <cstdlib>
static INLINE void lezac_audio_edge() {
    const unsigned ip=reg_eip;
    switch(ip) {
        case 0x7a57: case 0x8283: case 0x492f: case 0x4d3a: case 0x3bb2: case 0x3cd4:
        case 0x3d2d: case 0x3d31: case 0x5295: case 0x4c99: break;
        default: return;
    }
    const PhysPt code=SegPhys(cs);
    if(code<0x1000 || code>0x70000 || mem_readd(code+0x3d2d)!=0x20979588u ||
       mem_readd(code+0x492f)!=0xc7fe46c7u || mem_readd(code+0x4c99)!=0x0dfc468bu)return;
    const PhysPt dsbase=code+0xaa20;
    const unsigned f=mem_readw(dsbase+0x78c2);
    if(mem_readb(dsbase+0x79b7)!=2 || f<318 || f>817)return;
    static FILE *trace=nullptr;
    static unsigned n=0;
    if(!trace) {
        if(!std::getenv("LEZAC_T854"))return;
        trace=std::fopen(std::getenv("LEZAC_T854"),"wbx");
        if(!trace)std::abort();
    }
    if(++n>23000 || CPU_CycleMax!=6000 || SegPhys(ds)!=dsbase)std::abort();
    const unsigned ssbase=SegPhys(ss);
    const unsigned bp=ssbase+reg_bp;
    const unsigned sp=ssbase+reg_sp;
    const unsigned h[] = {
        n,code>>4,ip,f,(unsigned)reg_ax,(unsigned)reg_dx,(unsigned)reg_di,(unsigned)reg_bp,
        (unsigned)reg_sp,ssbase>>4,(unsigned)mem_readw(sp),(unsigned)mem_readw(sp+2),
        (unsigned)mem_readw(sp+4),(unsigned)mem_readw(sp+6),(unsigned)mem_readw(bp),
        (unsigned)mem_readw(bp+2),(unsigned)mem_readw(bp+4),(unsigned)mem_readw(bp+6),
        (unsigned)mem_readw(bp+8),(unsigned)mem_readw(bp-2),(unsigned)mem_readw(bp-4),
        (unsigned)mem_readw(bp-8),(unsigned)mem_readw(bp-10),(unsigned)mem_readw(bp-16),
        (unsigned)mem_readb(bp-11),(unsigned)mem_readb(dsbase+0x78d2)
    };
    if(std::fwrite(h,4,26,trace)!=26 || std::fwrite(MemBase+dsbase,1,65536,trace)!=65536)std::abort();
    if(ip==0x7a57 && std::fwrite(MemBase+code,1,43552,trace)!=43552)std::abort();
    if(std::fflush(trace))std::abort();
}
