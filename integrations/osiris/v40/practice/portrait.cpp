// Import an opaque, square avatar into two top-left-origin BC7_UNORM mip-0 textures.
// A WIC resize defines the uncompressed reference. WARP independently decodes the
// files we write. No source pixels are modified and no UI is created.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wincodec.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdio>
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
using Microsoft::WRL::ComPtr;
using Byte = unsigned char;
using Pixel = std::array<Byte,4>;
using Image = std::vector<Pixel>;
using RGB = std::array<int,3>;
static void check(HRESULT code, int line) {
    if(FAILED(code)) {
        std::fprintf(stderr,"HRESULT %08lx, line %d\n",(unsigned long)code,line);
        throw std::runtime_error("Windows texture conversion failed");
    }
}
#define TRY(x) check((x),__LINE__)
static void require(bool ok, const char *msg) { if (!ok) throw std::runtime_error(msg); }
static Image load_png(unsigned size) {
    ComPtr<IWICImagingFactory> f;
    TRY(CoCreateInstance(CLSID_WICImagingFactory,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(&f)));
    ComPtr<IWICBitmapDecoder> dec;
    TRY(f->CreateDecoderFromFilename(L"osiris_avatar.png",nullptr,
                                    GENERIC_READ,WICDecodeMetadataCacheOnLoad,&dec));
    ComPtr<IWICBitmapFrameDecode> frame;
    TRY(dec->GetFrame(0,&frame));
    UINT w,h;
    TRY(frame->GetSize(&w,&h));
    require(w==h && w>=size,"expected square portrait");
    ComPtr<IWICBitmapScaler> scale;
    TRY(f->CreateBitmapScaler(&scale));
    TRY(scale->Initialize(frame.Get(),size,size,WICBitmapInterpolationModeFant));
    ComPtr<IWICFormatConverter> fmt;
    TRY(f->CreateFormatConverter(&fmt));
    TRY(fmt->Initialize(scale.Get(),GUID_WICPixelFormat32bppRGBA,WICBitmapDitherTypeNone,
                        nullptr,0,WICBitmapPaletteTypeCustom));
    Image img(size*size);
    TRY(fmt->CopyPixels(nullptr,size*4,size*size*4,img.front().data()));
    for (const auto& p: img) require(p[3]==255,"opaque RGB source required");
    return img;
}
// BC7 mode 6 uses one line segment per block, with a shared low bit per endpoint.
// Keeping each low bit at 1 preserves A=255 exactly.
struct Block {
    Byte data[16]{};
    int pos=0;
    void write(unsigned v,int n) {
        require((v>>n)==0 && pos+n<=128,"invalid BC7 field");
        for(int i=0;i<n;++i,++pos) data[pos/8]|=Byte(((v>>i)&1)<<(pos%8));
    }
};
static constexpr int weights[16]={0,4,9,13,17,21,26,30,34,38,43,47,51,55,60,64};
static int odd(double v) { return std::clamp(int(std::floor(v*0.5))*2+1,1,255); }
struct Fit {
    RGB a,b;
    int idx[16]{};
    int err=0;
    Fit(const RGB *px, RGB u, RGB v) : a(u),b(v) {
        int pal[16][3];
        for(int k=0;k<16;k++) for(int c=0;c<3;c++)
            pal[k][c]=(a[c]*(64-weights[k])+b[c]*weights[k]+32)>>6;
        for(int i=0;i<16;i++) {
            int best=1000000;
            for(int k=0;k<16;k++) {
                int d=0;
                for(int c=0;c<3;c++) { int x=px[i][c]-pal[k][c]; d+=x*x; }
                if(d<best) {best=d;idx[i]=k;}
            }
            err+=best;
        }
    }
    Block pack() {
        if(idx[0]>=8) {std::swap(a,b); for(int& k:idx) k=15-k;}
        Block block;
        block.write(64,7);
        for(int c=0;c<3;c++) {block.write(a[c]/2,7);block.write(b[c]/2,7);}
        block.write(127,7);block.write(127,7);
        block.write(3,2);
        for(int i=0;i<16;i++) block.write(idx[i],i==0?3:4);
        require(block.pos==128,"bad block size");
        return block;
    }
};
static Block encode(const RGB *px) {
    int lo=0,hi=0,dist=-1;
    for(int i=0;i<16;i++) for(int j=i;j<16;j++) {
        int d=0;
        for(int c=0;c<3;c++) {int x=px[i][c]-px[j][c]; d+=x*x;}
        if(d>dist) {lo=i;hi=j;dist=d;}
    }
    RGB a,b;
    for(int c=0;c<3;c++) {a[c]=odd(px[lo][c]);b[c]=odd(px[hi][c]);}
    Fit best(px,a,b);
    // Alternate between selecting indices and solving the endpoint least squares.
    for(int iter=0;iter<12;iter++) {
        double uu=0,uv=0,vv=0,uX[3]{},vX[3]{};
        for(int i=0;i<16;i++) {
            double v=weights[best.idx[i]]/64.,u=1-v;
            uu+=u*u;uv+=u*v;vv+=v*v;
            for(int c=0;c<3;c++) {uX[c]+=u*px[i][c];vX[c]+=v*px[i][c];}
        }
        double det=uu*vv-uv*uv;
        if(det<1e-9) break;
        for(int c=0;c<3;c++) {
            a[c]=odd((uX[c]*vv-vX[c]*uv)/det);
            b[c]=odd((vX[c]*uu-uX[c]*uv)/det);
        }
        Fit next(px,a,b);
        if(next.err>=best.err) break;
        best=next;
    }
    // Small endpoint refinements account for quantisation and interpolation rounding.
    for(int j=0;j<6;j++) {
        int prev=best.err;
        for(int k=0;k<6;k++) for(int off:{-2,2}) {
            a=best.a;b=best.b;
            int& v=(k<3?a:b)[k%3]; v+=off;
            if(v<1||v>255) continue;
            Fit next(px,a,b);
            if(next.err<best.err) best=next;
        }
        if(prev==best.err) break;
    }
    return best.pack();
}
// Decode the actual file through the system D3D11 reference path, without a window.
static Image decode(const std::vector<Byte>& bytes,unsigned w) {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    TRY(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx));
    const char *src="Texture2D<float4> i:register(t0); RWTexture2D<float4> o:register(u0); "
        "[numthreads(4,4,1)]void main(uint3 p:SV_DispatchThreadID){o[p.xy]=i.Load(int3(p.xy,0));}";
    ComPtr<ID3DBlob> blob;
    TRY(D3DCompile(src,std::strlen(src),nullptr,nullptr,nullptr,"main","cs_5_0",0,0,&blob,nullptr));
    ComPtr<ID3D11ComputeShader> cs;
    TRY(dev->CreateComputeShader(blob->GetBufferPointer(),blob->GetBufferSize(),nullptr,&cs));
    D3D11_TEXTURE2D_DESC d{};
    d.Width=d.Height=w;d.MipLevels=1;d.ArraySize=1;d.SampleDesc.Count=1;
    d.Format=DXGI_FORMAT_BC7_UNORM;d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA init{bytes.data(),w*4,0};
    ComPtr<ID3D11Texture2D> input,output,cpu;
    TRY(dev->CreateTexture2D(&d,&init,&input));
    ComPtr<ID3D11ShaderResourceView> srv;
    TRY(dev->CreateShaderResourceView(input.Get(),nullptr,&srv));
    d.Format=DXGI_FORMAT_R8G8B8A8_UNORM;d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    TRY(dev->CreateTexture2D(&d,nullptr,&output));
    ComPtr<ID3D11UnorderedAccessView> uav;
    TRY(dev->CreateUnorderedAccessView(output.Get(),nullptr,&uav));
    d.BindFlags=0;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    TRY(dev->CreateTexture2D(&d,nullptr,&cpu));
    ctx->CSSetShader(cs.Get(),nullptr,0);
    ctx->CSSetShaderResources(0,1,srv.GetAddressOf());
    ctx->CSSetUnorderedAccessViews(0,1,uav.GetAddressOf(),nullptr);
    ctx->Dispatch(w/4,w/4,1);
    ctx->ClearState();
    ctx->CopyResource(cpu.Get(),output.Get());
    D3D11_MAPPED_SUBRESOURCE m{};
    TRY(ctx->Map(cpu.Get(),0,D3D11_MAP_READ,0,&m));
    Image out(w*w);
    for(unsigned y=0;y<w;y++)
        std::memcpy(out.data()+y*w,static_cast<const Byte*>(m.pData)+m.RowPitch*y,w*4);
    ctx->Unmap(cpu.Get(),0);
    return out;
}
static void convert(unsigned size) {
    const unsigned w=(size+3)&~3U;
    const std::string file="avatar"+std::to_string(w)+".bc7";
    Image img=load_png(size);
    std::ofstream f(file,std::ios::binary);
    for(unsigned by=0;by<w;by+=4) for(unsigned bx=0;bx<w;bx+=4) {
        RGB px[16];
        for(unsigned k=0;k<16;k++) {
            const auto& p=img[std::min(size-1,by+k/4)*size+std::min(size-1,bx+k%4)];
            px[k]={p[0],p[1],p[2]};
        }
        Block b=encode(px);
        f.write(reinterpret_cast<const char*>(b.data),16);
    }
    f.close();require(f.good(),"failed to write BC7");
    std::ifstream in(file,std::ios::binary);
    std::vector<Byte> bytes{std::istreambuf_iterator<char>(in),{}};
    require(bytes.size()==w*w,"wrong byte count");
    Image out=decode(bytes,w);
    double total=0,sse=0; int maxerr=0;
    for(unsigned y=0;y<w;y++) for(unsigned x=0;x<w;x++) {
        const auto& p=out[y*w+x];
        require(p[3]==255,"alpha error");
        if(y>=size||x>=size) continue;
        for(int c=0;c<3;c++) {
            int e=std::abs(int(p[c])-img[y*size+x][c]);
            maxerr=std::max(maxerr,e);total+=e;sse+=e*e;
        }
    }
    double n=size*size*3, psnr=10*std::log10(255.*255.*n/sse);
    std::printf("%s %u -> %u pixels, %zu bytes. D3D11 WARP vs WIC RGB MAE %.4f RMSE %.4f max %d PSNR %.3f dB alpha 255\n",
        file.c_str(),size,w,bytes.size(),total/n,std::sqrt(sse/n),maxerr,psnr);
    require(psnr>30.0,"BC7 reference mismatch");
}
int main() {
    try {
        TRY(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
        convert(146);
        convert(60);
        CoUninitialize();
        return 0;
    } catch (const std::exception& err) {
        std::fprintf(stderr,"%s\n",err.what());return 1;
    }
}
