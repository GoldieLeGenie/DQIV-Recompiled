#pragma once
#include <cstddef>
#include <memory>
#include <span>

#ifdef _MSC_VER
#define DQIV_CDECL __cdecl
#else
#define DQIV_CDECL
#endif

namespace pc {
using OverlayFunction = void (DQIV_CDECL*)();
// A registered destruction: the function and the object it gets.
using OverlayDestructor = void (*)(void*);
struct OverlayRange { unsigned char* begin; unsigned char* end; };
struct OverlayImage {
    unsigned id;
    OverlayRange data, bss;
    const OverlayFunction* constructorsBegin;
    const OverlayFunction* constructorsEnd;
};

// Code and relocated pointers stay resident. Each load restores the module's
// original writable image, then constructs its objects; unload destroys them.
class NitroOverlays {
public:
    explicit NitroOverlays(std::span<const OverlayImage> images);
    ~NitroOverlays();
    NitroOverlays(const NitroOverlays&) = delete;
    NitroOverlays& operator=(const NitroOverlays&) = delete;
    bool load(unsigned id);
    bool unload(unsigned id);
    bool loaded(unsigned id) const;
    void registerDestructor(unsigned id, OverlayFunction function);
    // GCC and Clang register every destructor with __cxa_atexit: the object's
    // storage tells its module. False when it lies in no loaded module.
    bool registerObjectDestructor(void* object, OverlayDestructor function, void* argument);
private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};
}
extern "C" int DQIV_CDECL pcRegisterOverlayDestructor(unsigned id, pc::OverlayFunction function);
