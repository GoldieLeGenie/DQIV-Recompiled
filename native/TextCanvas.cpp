#include "TextCanvas.hpp"
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>
#ifndef _WIN32
#define STB_TRUETYPE_IMPLEMENTATION
#define STBTT_STATIC
#include "stb_truetype.h"
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <memory>
#include <mutex>
#include <utility>
#endif

namespace pc {
namespace {
#ifdef _WIN32
std::wstring wide(std::string_view utf8) {
    if(utf8.empty())return {};
    const int count=MultiByteToWideChar(CP_UTF8,0,utf8.data(),int(utf8.size()),nullptr,0);
    std::wstring result(std::size_t(count),L'\0');
    MultiByteToWideChar(CP_UTF8,0,utf8.data(),int(utf8.size()),result.data(),count);
    return result;
}
#endif
std::uint32_t blend(std::uint32_t below,std::uint32_t argb,unsigned coverage) {
    // Straight colour over a premultiplied pixel, with coverage 0..255.
    const unsigned a=((argb>>24)*coverage+127)/255;
    std::uint32_t result=0;
    for(unsigned shift:{0u,8u,16u}) {
        const unsigned c=((argb>>shift)&255)*a/255,b=(below>>shift)&255;
        result|=std::min(255u,c+b*(255-a)/255)<<shift;
    }
    const unsigned alpha=std::min(255u,a+((below>>24)&255)*(255-a)/255);
    return result|(alpha<<24);
}
#ifndef _WIN32
std::vector<char32_t> decodeUtf8(std::string_view text) {
    std::vector<char32_t> result;
    for(std::size_t i=0;i<text.size();) {
        const unsigned char lead=static_cast<unsigned char>(text[i]);
        const int extra=lead<0x80?0:(lead>>5)==6?1:(lead>>4)==14?2:(lead>>3)==30?3:-1;
        char32_t value=extra==0?lead:extra==1?lead&0x1f:extra==2?lead&0x0f:lead&0x07;
        bool valid=extra>=0&&i+std::size_t(extra)<text.size();
        for(int k=1;valid&&k<=extra;++k) {
            const unsigned char next=static_cast<unsigned char>(text[i+std::size_t(k)]);
            if((next>>6)!=2) {valid=false;break;}
            value=(value<<6)|(next&0x3f);
        }
        if(!valid) {result.push_back(U'\ufffd');++i;continue;}
        if(value!=U'\n'&&value!=U'\r')result.push_back(value);
        i+=std::size_t(extra)+1;
    }
    return result;
}
// The system's fonts, found by fontconfig (fc-match) and, without it, in the
// usual folders: a sans-serif one first, then others for missing characters
// (the star of the achievement badges). DQIV_FONT names a font to use first.
struct Face {
    std::vector<unsigned char> data;
    stbtt_fontinfo info{};
};
class SystemFonts {
public:
    const std::vector<std::unique_ptr<Face>>& faces(bool bold) {
        std::call_once(loaded_,[this] {load();});
        return bold&&!bold_.empty()?bold_:regular_;
    }
    bool hasBold() {std::call_once(loaded_,[this] {load();});return !bold_.empty();}
private:
    std::once_flag loaded_;
    std::vector<std::unique_ptr<Face>> regular_,bold_;
    static std::string run(const std::string& command) {
        std::string output;
        if(FILE* pipe=popen(command.c_str(),"r")) {
            char buffer[512];std::size_t count;
            while((count=std::fread(buffer,1,sizeof buffer,pipe))>0)output.append(buffer,count);
            pclose(pipe);
        }
        return output;
    }
    // fc-match's answer: "file|index".
    static std::pair<std::string,int> match(const std::string& pattern) {
        const auto line=run("fc-match -f '%{file}|%{index}' '"+pattern+"' 2>/dev/null");
        const auto bar=line.rfind('|');
        if(bar==std::string::npos)return {};
        return {line.substr(0,bar),std::atoi(line.c_str()+bar+1)};
    }
    static std::unique_ptr<Face> open(const std::string& file,int index) {
        if(file.empty())return nullptr;
        std::ifstream stream(file,std::ios::binary);
        if(!stream)return nullptr;
        auto face=std::make_unique<Face>();
        face->data.assign(std::istreambuf_iterator<char>(stream),std::istreambuf_iterator<char>());
        const int offset=stbtt_GetFontOffsetForIndex(face->data.data(),std::max(0,index));
        if(offset<0||!stbtt_InitFont(&face->info,face->data.data(),offset))return nullptr;
        return face;
    }
    static void add(std::vector<std::unique_ptr<Face>>& faces,std::vector<std::pair<std::string,int>>& seen,
        const std::pair<std::string,int>& font) {
        if(font.first.empty()||std::find(seen.begin(),seen.end(),font)!=seen.end())return;
        seen.push_back(font);
        if(auto face=open(font.first,font.second))faces.push_back(std::move(face));
    }
    void load() {
        static const char* const regularFiles[]={
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf","/usr/share/fonts/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf","/usr/share/fonts/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/google-noto/NotoSans-Regular.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf","/usr/share/fonts/TTF/LiberationSans-Regular.ttf"};
        static const char* const boldFiles[]={
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf","/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf","/usr/share/fonts/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/google-noto/NotoSans-Bold.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf","/usr/share/fonts/TTF/LiberationSans-Bold.ttf"};
        std::vector<std::pair<std::string,int>> seen;
        if(const char* chosen=std::getenv("DQIV_FONT"); chosen&&*chosen)add(regular_,seen,{chosen,0});
        add(regular_,seen,match("sans-serif"));
        for(const char* file:regularFiles)if(regular_.empty())add(regular_,seen,{file,0});
        add(bold_,seen,match("sans-serif:bold"));
        for(const char* file:boldFiles)if(bold_.empty())add(bold_,seen,{file,0});
        // Characters the main fonts lack (the star, the ellipsis).
        std::vector<std::unique_ptr<Face>> fallbacks;
        for(const char* charset:{"2605","2026"})add(fallbacks,seen,match("sans-serif:charset="+std::string(charset)));
        for(const char* file:regularFiles)add(fallbacks,seen,{file,0});
        if(!bold_.empty())for(const auto& face:fallbacks) {
            auto copy=std::make_unique<Face>();copy->data=face->data;
            if(stbtt_InitFont(&copy->info,copy->data.data(),int(face->info.fontstart)))bold_.push_back(std::move(copy));
        }
        for(auto& face:fallbacks)regular_.push_back(std::move(face));
        if(regular_.empty())std::fprintf(stderr,"No font found for the interface text (install fontconfig and DejaVu Sans, or set DQIV_FONT)\n");
    }
};
SystemFonts& systemFonts() {static SystemFonts fonts;return fonts;}
#endif
}
#ifdef _WIN32
TextCanvas::TextCanvas(int width,int height):width_(std::max(1,width)),height_(std::max(1,height)),
    pixels_(std::size_t(width_)*height_) {
    BITMAPINFO info{};
    info.bmiHeader.biSize=sizeof(info.bmiHeader);info.bmiHeader.biWidth=width_;info.bmiHeader.biHeight=-height_;
    info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;
    dc_=CreateCompatibleDC(nullptr);
    void* bits=nullptr;
    bitmap_=CreateDIBSection(static_cast<HDC>(dc_),&info,DIB_RGB_COLORS,&bits,nullptr,0);
    if(!dc_||!bitmap_)throw std::runtime_error("Interface text surface unavailable");
    mask_=static_cast<std::uint32_t*>(bits);
    previous_=SelectObject(static_cast<HDC>(dc_),static_cast<HBITMAP>(bitmap_));
    SetBkMode(static_cast<HDC>(dc_),TRANSPARENT);SetTextColor(static_cast<HDC>(dc_),RGB(255,255,255));
}
TextCanvas::~TextCanvas() {
    SelectObject(static_cast<HDC>(dc_),static_cast<HGDIOBJ>(previous_));
    DeleteObject(static_cast<HBITMAP>(bitmap_));DeleteDC(static_cast<HDC>(dc_));
}
#endif
void TextCanvas::clear(std::uint32_t argb) {
    const unsigned a=argb>>24;
    std::uint32_t premultiplied=a<<24;
    for(unsigned shift:{0u,8u,16u})premultiplied|=(((argb>>shift)&255)*a/255)<<shift;
    std::fill(pixels_.begin(),pixels_.end(),premultiplied);
}
void TextCanvas::fill(int x,int y,int width,int height,std::uint32_t argb) {
    const int x0=std::max(0,x),y0=std::max(0,y),x1=std::min(width_,x+width),y1=std::min(height_,y+height);
    for(int row=y0;row<y1;++row)for(int column=x0;column<x1;++column) {
        auto& p=pixels_[std::size_t(row)*width_+column];p=blend(p,argb,255);
    }
}
#ifdef _WIN32
void TextCanvas::text(int x,int y,std::string_view utf8,int size,std::uint32_t argb,bool bold,int align,int boxWidth) {
    const auto string=wide(utf8);
    if(string.empty())return;
    HDC dc=static_cast<HDC>(dc_);
    HFONT font=CreateFontW(-size,0,0,0,bold?FW_BOLD:FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,
        CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,DEFAULT_PITCH,L"Segoe UI");
    HGDIOBJ previous=SelectObject(dc,font);
    RECT rect{x,y,boxWidth>0?x+boxWidth:width_,std::min(height_,y+size*2)};
    // The text pass: white on black in the mask, then the colour where it covers.
    for(int row=std::max(0,int(rect.top));row<std::min(height_,int(rect.bottom));++row)
        std::fill_n(mask_+std::size_t(row)*width_+std::max(0,int(rect.left)),std::max(0,std::min(width_,int(rect.right))-std::max(0,int(rect.left))),0u);
    GdiFlush();
    const UINT format=DT_SINGLELINE|DT_NOPREFIX|DT_TOP|DT_END_ELLIPSIS|(align==1?DT_CENTER:align==2?DT_RIGHT:DT_LEFT);
    DrawTextW(dc,string.c_str(),int(string.size()),&rect,format);
    GdiFlush();
    SelectObject(dc,previous);DeleteObject(font);
    for(int row=std::max(0,int(rect.top));row<std::min(height_,int(rect.bottom));++row)
        for(int column=std::max(0,int(rect.left));column<std::min(width_,int(rect.right));++column) {
            const auto m=mask_[std::size_t(row)*width_+column];
            const unsigned coverage=std::max({m&255,(m>>8)&255,(m>>16)&255});
            if(coverage){auto& p=pixels_[std::size_t(row)*width_+column];p=blend(p,argb,coverage);}
        }
}
#else
TextCanvas::TextCanvas(int width,int height):width_(std::max(1,width)),height_(std::max(1,height)),
    pixels_(std::size_t(width_)*height_) {}
TextCanvas::~TextCanvas()=default;
void TextCanvas::text(int x,int y,std::string_view utf8,int size,std::uint32_t argb,bool bold,int align,int boxWidth) {
    const auto codepoints=decodeUtf8(utf8);
    if(codepoints.empty()||size<=0)return;
    const auto& faces=systemFonts().faces(bold);
    if(faces.empty())return;
    const bool emboldened=bold&&!systemFonts().hasBold();
    // Each character from the first font that has it.
    struct Glyph {const Face* face;int index;float advance;};
    const auto layout=[&](const std::vector<char32_t>& text) {
        std::vector<Glyph> glyphs;glyphs.reserve(text.size());
        for(std::size_t i=0;i<text.size();++i) {
            const Face* face=faces.front().get();int index=0;
            for(const auto& candidate:faces)
                if(int found=stbtt_FindGlyphIndex(&candidate->info,int(text[i]))) {face=candidate.get();index=found;break;}
            const float scale=stbtt_ScaleForMappingEmToPixels(&face->info,float(size));
            int advance=0,bearing=0;stbtt_GetGlyphHMetrics(&face->info,index,&advance,&bearing);
            float width=advance*scale+(emboldened?1.f:0.f);
            if(!glyphs.empty()&&glyphs.back().face==face)
                glyphs.back().advance+=stbtt_GetGlyphKernAdvance(&face->info,glyphs.back().index,index)*scale;
            glyphs.push_back({face,index,width});
        }
        return glyphs;
    };
    const auto measure=[](const std::vector<Glyph>& glyphs) {float w=0;for(const auto& g:glyphs)w+=g.advance;return w;};
    const int left=x,right=boxWidth>0?x+boxWidth:width_,top=y,bottom=std::min(height_,y+size*2);
    auto glyphs=layout(codepoints);
    // Cut with an ellipsis when longer than the box (DT_END_ELLIPSIS).
    if(measure(glyphs)>float(right-left)) {
        auto shortened=codepoints;
        for(;;) {
            if(!shortened.empty())shortened.pop_back();
            auto candidate=shortened;candidate.push_back(U'\u2026');
            glyphs=layout(candidate);
            if(shortened.empty()||measure(glyphs)<=float(right-left))break;
        }
    }
    const float total=measure(glyphs);
    float pen=align==1?left+(right-left-total)/2:align==2?right-total:float(left);
    const Face& primary=*faces.front();
    int ascent=0,descent=0,gap=0;stbtt_GetFontVMetrics(&primary.info,&ascent,&descent,&gap);
    const int baseline=top+int(std::lround(ascent*stbtt_ScaleForMappingEmToPixels(&primary.info,float(size))));
    std::vector<unsigned char> bitmap;
    for(const auto& glyph:glyphs) {
        const float scale=stbtt_ScaleForMappingEmToPixels(&glyph.face->info,float(size));
        const float shift=pen-std::floor(pen);
        int x0=0,y0=0,x1=0,y1=0;
        stbtt_GetGlyphBitmapBoxSubpixel(&glyph.face->info,glyph.index,scale,scale,shift,0,&x0,&y0,&x1,&y1);
        const int w=x1-x0,h=y1-y0;
        if(w>0&&h>0) {
            bitmap.assign(std::size_t(w)*h,0);
            stbtt_MakeGlyphBitmapSubpixel(&glyph.face->info,bitmap.data(),w,h,w,scale,scale,shift,0,glyph.index);
            const int originX=int(std::floor(pen))+x0,originY=baseline+y0;
            for(int row=0;row<h;++row) {
                const int py=originY+row;
                if(py<std::max(0,top)||py>=bottom)continue;
                for(int column=0;column<w+(emboldened?1:0);++column) {
                    const int px=originX+column;
                    if(px<std::max(0,left)||px>=std::min(width_,right))continue;
                    unsigned coverage=column<w?bitmap[std::size_t(row)*w+column]:0;
                    if(emboldened&&column>0)coverage=std::max(coverage,unsigned(bitmap[std::size_t(row)*w+column-1]));
                    if(coverage){auto& p=pixels_[std::size_t(py)*width_+px];p=blend(p,argb,coverage);}
                }
            }
        }
        pen+=glyph.advance;
    }
}
#endif
void TextCanvas::image(int x,int y,int width,int height,const std::uint32_t* argb,int sourceWidth,int sourceHeight) {
    if(width<=0||height<=0||sourceWidth<=0||sourceHeight<=0)return;
    const auto at=[&](int column,int row) {
        return argb[std::size_t(std::clamp(row,0,sourceHeight-1))*sourceWidth+std::clamp(column,0,sourceWidth-1)];
    };
    for(int row=std::max(0,y);row<std::min(height_,y+height);++row)
        for(int column=std::max(0,x);column<std::min(width_,x+width);++column) {
            // Bilinear: the source point under the pixel's centre.
            const float u=(column-x+0.5f)*sourceWidth/width-0.5f,v=(row-y+0.5f)*sourceHeight/height-0.5f;
            const int u0=int(std::floor(u)),v0=int(std::floor(v));
            const float fu=u-u0,fv=v-v0;
            const std::uint32_t corners[4]={at(u0,v0),at(u0+1,v0),at(u0,v0+1),at(u0+1,v0+1)};
            const float weights[4]={(1-fu)*(1-fv),fu*(1-fv),(1-fu)*fv,fu*fv};
            float alpha=0,channels[3]={};
            for(int i=0;i<4;++i) {
                const float a=float(corners[i]>>24)*weights[i];
                alpha+=a;
                for(int c=0;c<3;++c)channels[c]+=float((corners[i]>>(c*8))&255)*a;
            }
            if(alpha<=0)continue;
            std::uint32_t colour=0;
            for(int c=0;c<3;++c)colour|=std::uint32_t(std::lround(channels[c]/alpha))<<(c*8);
            auto& p=pixels_[std::size_t(row)*width_+column];
            p=blend(p,colour|0xff000000u,unsigned(std::lround(alpha)));
        }
}
}
