// Preserve authored RGBA8 pixels. Store one copy of identical blocks including
// the extra row/column the bilinear filter reads across each page boundary.
// Compile the existing 8192px straight-alpha atlas. All output is raw RGBA8,
// row 0 at the top. No external image library or writable source required.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wincodec.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <vector>
using Microsoft::WRL::ComPtr;
using Byte=unsigned char;
using Pixel=std::array<Byte,4>;
using Pixels=std::vector<Pixel>;
static_assert(sizeof(Pixel)==4);
static void need(bool test,const char* msg){if(!test)throw std::runtime_error(msg);}
#define OK(x) need(SUCCEEDED(x),#x)
static Pixels load(const wchar_t* path){
    ComPtr<IWICImagingFactory> f;
    OK(CoCreateInstance(CLSID_WICImagingFactory,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&f)));
    ComPtr<IWICBitmapDecoder> d;
    OK(f->CreateDecoderFromFilename(path,nullptr,GENERIC_READ,WICDecodeMetadataCacheOnLoad,&d));
    ComPtr<IWICBitmapFrameDecode> frame;OK(d->GetFrame(0,&frame));
    UINT w,h; OK(frame->GetSize(&w,&h));need(w==8192&&h==8192,"bad dimensions");
    ComPtr<IWICFormatConverter> cv;OK(f->CreateFormatConverter(&cv));
    OK(cv->Initialize(frame.Get(),GUID_WICPixelFormat32bppRGBA,WICBitmapDitherTypeNone,nullptr,0,WICBitmapPaletteTypeCustom));
    Pixels out(w*h);OK(cv->CopyPixels(nullptr,4*w,4*w*h,out.front().data()));return out;
}
#include <cstring>
#include <unordered_map>
#include <string>
#include <string_view>
#include <cstdint>
using U=uint32_t;
constexpr int S=32, side=S+1, stride=side*side, layers=3, levels=7;
constexpr int nKeys=87376; // 256^2+128^2+64^2+32^2+16^2+8^2+4^2
static std::vector<U> dir(layers*nKeys);
static Pixels pool;
static std::unordered_multimap<std::size_t,U> seen;
static Pixels down(const Pixels& src,int w,int layer){
    int n=w/2; Pixels out(n*n);
    for(int y=0;y<n;y++)for(int x=0;x<n;x++){
        auto *a=src.data()+2*(y*w+x);
        auto &b=out[y*n+x];
        const int alpha=a[0][3]+a[1][3]+a[w][3]+a[w+1][3];
        for(int k=0;k<4;k++){
            int sum=a[0][k]+a[1][k]+a[w][k]+a[w+1][k];
            if(layer==0 && k<3 && alpha>0 && alpha<1020){
                int p=0;for(int z:{0,1,w,w+1})p+=a[z][k]*a[z][3];
                b[k]=Byte((p+alpha/2)/alpha);
            }else b[k]=Byte((sum+2)/4);
        }
    }
    return out;
}
static U cache(const Pixel* p){
    const auto h=std::hash<std::string_view>{}({reinterpret_cast<const char*>(p),stride*4});
    auto r=seen.equal_range(h);
    for(auto i=r.first;i!=r.second;i++)
        if(!memcmp(pool.data()+i->second,p,stride*4))return i->second;
    const U index=static_cast<U>(pool.size()); pool.insert(pool.end(),p,p+stride);
    seen.emplace(h,index);return index;
}
static void pack(int layer, Pixels tex) {
    const size_t start=pool.size();
    int id=nKeys*layer;
    for(int n=8192;n>=128;n>>=1){
        for(int y=0;y<n;y+=S)for(int x=0;x<n;x+=S){
            Pixel tmp[stride];
            for(int v=0;v<=S;v++){
                auto row=&tex[std::min(n-1,y+v)*n+x];
                memcpy(tmp+side*v,row,S*4);tmp[side*v+S]=row[std::min(S,n-x-1)];
            }
            auto idx=cache(tmp);
            dir.at(id++)=idx+U(dir.size());
            need(!memcmp(pool.data()+idx,tmp,stride*4),"block mismatch");
        }
        if(n>128)tex=down(tex,n,layer);
    }
    need(id==nKeys*(layer+1),"index mismatch");
    printf("layer %d %.2f MiB with 7 mip levels, source pixels checked\n",layer,(pool.size()-start)/262144.);
}
int wmain(int argc,wchar_t **argv){
    if(argc!=5)return 2;
    try{
        OK(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
        pool.reserve(1u<<27);
        pack(0,load(argv[1]));
        pack(1,load(argv[2]));
        auto em=load(argv[3]);
        auto ao=load(argv[4]);
        for(size_t i=0;i<em.size();i++){
            need(ao[i][0]==ao[i][1]&&ao[i][1]==ao[i][2],"AO not monochrome");
            em[i][3]=ao[i][0];
        }
        ao.clear();
        pack(2,std::move(em));
        const size_t bytes=(pool.size()+dir.size())*4;
        printf("full8192 bytes %zu (%.2f MiB)\n",bytes,bytes/1048576.);
        std::ofstream out("full8192.bin",std::ios::binary);
        out.write((char*)dir.data(),4*dir.size());out.write((char*)pool.data(),4*pool.size());
        out.close();need(out.good(),"write failed");
        std::ifstream in("full8192.bin",std::ios::binary);
        for(auto part:{std::make_pair((const char*)dir.data(),4*dir.size()),std::make_pair((const char*)pool.data(),4*pool.size())}){
            char buf[16384];
            for(size_t i=0;i<part.second;i+=sizeof buf){
                size_t size=std::min(sizeof buf,part.second-i);in.read(buf,size);
                need(in.good()&&!memcmp(part.first+i,buf,size),"readback mismatch");
            }
        }
        need(in.peek()==EOF,"end mismatch");CoUninitialize();return 0;
    }catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
}
