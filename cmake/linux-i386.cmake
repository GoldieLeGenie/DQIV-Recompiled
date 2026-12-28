# 32-bit (i386) build on a 64-bit Linux system: the original game resources
# contain 32-bit pointers. GCC needs its 32-bit support (gcc-multilib on
# Debian and Ubuntu); SDL looks for the 32-bit development files of X11,
# Wayland, OpenGL and the sound systems (see README.md).
set(CMAKE_C_FLAGS_INIT "-m32 -msse2 -mfpmath=sse")
set(CMAKE_CXX_FLAGS_INIT "-m32 -msse2 -mfpmath=sse")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-m32")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-m32")
set(CMAKE_MODULE_LINKER_FLAGS_INIT "-m32")

# Where 32-bit libraries and their pkg-config files are: Debian and Ubuntu
# (/usr/lib/i386-linux-gnu), Arch (/usr/lib32), Fedora and openSUSE (/usr/lib,
# beside /usr/lib64).
set(_dqiv_pkgconfig "")
if(IS_DIRECTORY /usr/lib/i386-linux-gnu)
    set(CMAKE_LIBRARY_ARCHITECTURE i386-linux-gnu)
    list(APPEND _dqiv_pkgconfig /usr/lib/i386-linux-gnu/pkgconfig)
endif()
if(IS_DIRECTORY /usr/lib32/pkgconfig)
    list(APPEND _dqiv_pkgconfig /usr/lib32/pkgconfig)
endif()
if(IS_DIRECTORY /usr/lib64 AND NOT IS_SYMLINK /usr/lib64 AND NOT IS_DIRECTORY /usr/lib32)
    list(APPEND _dqiv_pkgconfig /usr/lib/pkgconfig)
endif()
list(APPEND _dqiv_pkgconfig /usr/share/pkgconfig)
list(JOIN _dqiv_pkgconfig ":" _dqiv_pkgconfig)
if(NOT DEFINED ENV{PKG_CONFIG_LIBDIR})
    set(ENV{PKG_CONFIG_LIBDIR} "${_dqiv_pkgconfig}")
endif()
