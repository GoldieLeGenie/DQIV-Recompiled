cmake_minimum_required(VERSION 3.24)
if(WIN32)
    project(DQIV_PC VERSION 1.0.0 LANGUAGES C CXX RC)
else()
    project(DQIV_PC VERSION 1.0.0 LANGUAGES C CXX)
endif()
if(NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
    if(WIN32)
        message(FATAL_ERROR "The original game resources contain 32-bit pointers: configure a Win32 build (cmake --preset windows-game).")
    else()
        message(FATAL_ERROR "The original game resources contain 32-bit pointers: configure a 32-bit build (./build.sh, or cmake --preset linux-game).")
    endif()
endif()
if(MSVC)
    # Native C ABI adapters can report errors with C++ exceptions.
    string(REPLACE "/EHsc" "/EHs" CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS}")
endif()
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(FetchContent)
set(SDL_SHARED OFF CACHE BOOL "" FORCE)
set(SDL_STATIC ON CACHE BOOL "" FORCE)
set(SDL_TEST_LIBRARY OFF CACHE BOOL "" FORCE)
set(SDL_TESTS OFF CACHE BOOL "" FORCE)
set(SDL_INSTALL OFF CACHE BOOL "" FORCE)
FetchContent_Declare(SDL3
    URL https://github.com/libsdl-org/SDL/releases/download/release-3.4.16/SDL3-3.4.16.tar.gz
    URL_HASH SHA256=7322236cd12090c3eb40b9728be4d49c76f66ad17d04369584d4ecad5cf77c68
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
FetchContent_MakeAvailable(SDL3)
option(DQIV_CHECK_SDL_BACKENDS "Linux: stop when SDL found no OpenGL, window system or sound system" ON)
if(UNIX AND NOT APPLE)
    # SDL leaves out, without failing, what it does not find: OpenGL (the game
    # could not open its window), Wayland, every sound system. Its
    # configuration says what it kept (this intermediate file is written while
    # configuring, the final header only when building).
    file(STRINGS "${sdl3_BINARY_DIR}/CMakeFiles/SDL_build_config.h.intermediate" sdl_drivers REGEX "^#define SDL_(VIDEO_OPENGL|VIDEO_DRIVER_X11|VIDEO_DRIVER_WAYLAND|AUDIO_DRIVER_[A-Z]+) ")
    set(sdl_missing "")
    if(NOT sdl_drivers MATCHES "SDL_VIDEO_OPENGL ")
        list(APPEND sdl_missing "OpenGL (Debian/Ubuntu: libgl-dev:i386 libegl-dev:i386, Fedora: mesa-libGL-devel.i686 mesa-libEGL-devel.i686, Arch: lib32-mesa)")
    endif()
    if(NOT sdl_drivers MATCHES "SDL_VIDEO_DRIVER_(X11|WAYLAND) ")
        list(APPEND sdl_missing "X11 or Wayland (Debian/Ubuntu: libx11-dev:i386 libwayland-dev:i386, Fedora: libX11-devel.i686, Arch: lib32-libx11)")
    endif()
    if(NOT sdl_drivers MATCHES "SDL_AUDIO_DRIVER_(PIPEWIRE|PULSEAUDIO|ALSA|JACK|SNDIO) ")
        list(APPEND sdl_missing "a sound system (Debian/Ubuntu: libpipewire-0.3-dev:i386 or libasound2-dev:i386, Fedora: pipewire-devel.i686 or alsa-lib-devel.i686, Arch: lib32-pipewire or lib32-alsa-lib)")
    endif()
    if(sdl_missing AND DQIV_CHECK_SDL_BACKENDS)
        list(JOIN sdl_missing "\n  - " sdl_missing)
        message(FATAL_ERROR "SDL found no 32-bit development files for:\n  - ${sdl_missing}\nInstall them (README.md, Linux), delete the build-linux folder and build again.")
    endif()
    string(REGEX MATCHALL "SDL_[A-Z0-9_]+" sdl_drivers "${sdl_drivers}")
    list(JOIN sdl_drivers ", " sdl_drivers)
    message(STATUS "SDL: ${sdl_drivers}")
endif()

if(NOT MSVC)
    # GCC and Clang (Linux): the x86 behaviour of the MSVC build the decompiled
    # game was made for. No type-based alias analysis, wrapping signed
    # arithmetic, null checks kept, stores before a constructor kept, loops
    # not shortened by out-of-bounds reasoning; C code can be unwound by the
    # C++ exceptions of the native adapters (MSVC: /EHs). The executable is
    # not position independent, as the Windows one.
    add_compile_options(-fno-strict-aliasing -fwrapv -fno-delete-null-pointer-checks -fno-pie
        $<$<OR:$<COMPILE_LANG_AND_ID:C,GNU>,$<COMPILE_LANG_AND_ID:CXX,GNU>>:-fno-aggressive-loop-optimizations>
        $<$<COMPILE_LANG_AND_ID:CXX,GNU>:-fno-lifetime-dse>
        $<$<COMPILE_LANGUAGE:C>:-fexceptions>
        # Constant tables written with unsigned values for signed fields, as MSVC accepts.
        $<$<COMPILE_LANGUAGE:CXX>:-Wno-narrowing>)
    add_link_options(-no-pie)
    foreach(language C CXX)
        string(REPLACE "-O3" "-O2" CMAKE_${language}_FLAGS_RELEASE "${CMAKE_${language}_FLAGS_RELEASE}")
    endforeach()
    # The game's libraries refer to one another, as the MSVC linker allows:
    # they are searched together.
    set(CMAKE_CXX_LINK_EXECUTABLE
        "<CMAKE_CXX_COMPILER> <FLAGS> <CMAKE_CXX_LINK_FLAGS> <LINK_FLAGS> <OBJECTS> -o <TARGET> -Wl,--start-group <LINK_LIBRARIES> -Wl,--end-group")
endif()

# Ogg Vorbis decoder (public domain) for the smartphone version's music.
set(DQIV_STB_VORBIS "${CMAKE_BINARY_DIR}/_deps/stb/stb_vorbis.c")
if(NOT EXISTS "${DQIV_STB_VORBIS}")
    file(DOWNLOAD https://raw.githubusercontent.com/nothings/stb/2c980bb59875b0d32144a71867fbdebb2f77cd20/stb_vorbis.c
        "${DQIV_STB_VORBIS}"
        EXPECTED_HASH SHA256=4c7cb2ff1f7011e9d67950446b7eb9ca044f2e464d76bfbb0b84dd2e23e65636)
endif()
add_library(dqiv_vorbis STATIC native/VorbisDecoder.c)
target_include_directories(dqiv_vorbis PRIVATE "${CMAKE_BINARY_DIR}/_deps/stb")
if(MSVC)
    target_compile_options(dqiv_vorbis PRIVATE /W0)
else()
    target_compile_options(dqiv_vorbis PRIVATE -w)
    # Linux: the interface text is drawn with the system's fonts (stb_truetype,
    # public domain; Windows draws it with GDI).
    set(DQIV_STB_TRUETYPE "${CMAKE_BINARY_DIR}/_deps/stb/stb_truetype.h")
    if(NOT EXISTS "${DQIV_STB_TRUETYPE}")
        file(DOWNLOAD https://raw.githubusercontent.com/nothings/stb/2c980bb59875b0d32144a71867fbdebb2f77cd20/stb_truetype.h
            "${DQIV_STB_TRUETYPE}"
            EXPECTED_HASH SHA256=ecd30b05e0dd4fea3a13c26810dd9e1992dc379049482c393d5a19e6b5090aab)
    endif()
endif()

# PC platform: memory, math, video, 3D, display, sound mixing, files, settings.
add_library(dqiv_core STATIC
    game/src/main/dss/Random.cpp
    game/src/main/dss/Utf8Iterator.cpp
    game/src/main/data/DataObject.cpp
    game/src/main/dss/Pad.cpp
    game/src/main/global/GlobalDQ4.cpp
    game/src/main/dss/DssFix.cpp
    game/src/main/dss/DssVector.cpp
    native/Entropy.cpp
    native/FixedMath.cpp
    native/NitroMath.cpp
    native/NitroMemory.cpp
    native/NitroAlgorithms.cpp
    game/libs/NitroSDK/src/os/os_printf.c
    native/NitroOs.cpp
    native/GxGeometry.cpp
    native/GxTextures.cpp
    native/GxRasterizer.cpp
    native/NitroVideo.cpp
    native/Display.cpp
    native/HdPictures.cpp
    game/libs/NitroSDK/src/gx/gx.c
    game/libs/NitroSDK/src/gx/gx_vramcnt.c
    game/libs/NitroSDK/src/gx/gx_bgcnt.c
    game/libs/NitroSDK/src/gx/gx_load2d.c
    game/libs/NitroSDK/src/gx/gx_load3d.c
    game/libs/NitroSDK/src/gx/g2.c
    native/NitroGeometry.cpp
    game/libs/NitroSDK/src/gx/g3_util.c
    native/SaveStore.cpp
    native/Achievements.cpp
    native/AchievementTexts.cpp
    native/SoundWave.cpp
    native/SoundMixer.cpp
    game/libs/NitroSDK/src/fx/fx_atan.c
    game/libs/NitroSDK/src/fx/fx_trig.c
    game/libs/NitroSDK/src/fx/fx_mtx22.c
    game/libs/NitroSDK/src/fx/fx_mtx33.c
    game/libs/NitroSDK/src/fx/fx_mtx43.c
    game/libs/NitroSDK/src/fx/fx_mtx44.c
    game/libs/NitroSDK/src/fx/fx_vec.c
    game/libs/NitroSDK/src/std/std_string.c
    native/Assets.cpp
    native/AssetPack.cpp
    native/GameInstall.cpp
    native/Archive.cpp
    native/Compression.cpp
    native/GameServices.cpp
    native/Input.cpp
    native/Texture.cpp
    native/DualScreen.cpp
    native/Settings.cpp
    native/MobileSound.cpp
    native/Profile.cpp)
target_include_directories(dqiv_core PUBLIC native native/compat game/include game/libs/NitroSDK/include game/libs/NitroSystem/include)
target_compile_definitions(dqiv_core PUBLIC DQIV_NATIVE=1)
target_link_libraries(dqiv_core PUBLIC dqiv_vorbis)
add_library(dqiv_audio STATIC native/AudioOutput.cpp)
target_link_libraries(dqiv_audio PUBLIC dqiv_core SDL3::SDL3)

# Packs the game resources into the executable (dist\DragonQuestIV.exe,
# dist/DragonQuestIV on Linux).
add_executable(dqiv_pack native/PackMain.cpp)
target_link_libraries(dqiv_pack PRIVATE dqiv_core)

# The original game (decompiled sources), each DS overlay in its own sections.
include(cmake/NativeOverlays.cmake)
file(GLOB_RECURSE DQIV_GAME_SOURCES CONFIGURE_DEPENDS "game/src/*.cpp")
list(FILTER DQIV_GAME_SOURCES EXCLUDE REGEX "/ModulePadding_[^/]+\\.cpp$")
list(FILTER DQIV_GAME_SOURCES EXCLUDE REGEX "/main/main\\.cpp$")
list(FILTER DQIV_GAME_SOURCES EXCLUDE REGEX "/dss/(Random|Utf8Iterator|Pad|DssFix|DssVector|DssCore|UnkMemory)\\.cpp$")
list(FILTER DQIV_GAME_SOURCES EXCLUDE REGEX "/(DataObject|GlobalDQ4)\\.cpp$")
if(MSVC)
    add_library(dqiv_game STATIC EXCLUDE_FROM_ALL ${DQIV_GAME_SOURCES})
    target_link_libraries(dqiv_game PUBLIC dqiv_core)
endif()
add_library(dqiv_platform STATIC native/NitroFilesystem.cpp native/NitroBackup.cpp native/NitroPower.cpp
    native/NitroThreads.cpp native/NitroOverlays.cpp native/NitroIdentity.cpp native/NitroWireless.cpp game/libs/NitroSDK/src/os/os_message.c
    game/libs/NitroSDK/src/wm/wm_gameinfo.c)
target_link_libraries(dqiv_platform PUBLIC dqiv_core)
add_library(dqiv_sound STATIC native/NitroSound.cpp native/SoundVoices.cpp native/SoundSequence.cpp
    game/libs/NitroSDK/src/snd/snd_main.c
    game/libs/NitroSDK/src/snd/snd_interface.c
    game/libs/NitroSDK/src/snd/snd_command.c
    game/libs/NitroSDK/src/snd/snd_alarm.c
    game/libs/NitroSDK/src/snd/snd_work.c
    game/libs/NitroSDK/src/snd/snd_bank.c
    game/libs/NitroSDK/src/snd/snd_util.c)
target_link_libraries(dqiv_sound PUBLIC dqiv_platform)
file(GLOB_RECURSE DQIV_NNS_SOURCES CONFIGURE_DEPENDS "game/libs/NitroSystem/src/*.c")
add_library(dqiv_nitro_system STATIC EXCLUDE_FROM_ALL ${DQIV_NNS_SOURCES} native/NitroModel.cpp)
target_link_libraries(dqiv_nitro_system PUBLIC dqiv_core)

# The game: a window without console; output and crash reports go to a
# journal beside the save.
set(DQIV_GAME_NATIVE native/GameBoot.cpp native/GameWindow.cpp native/GpuRenderer.cpp native/GlLoader.cpp
    native/TextCanvas.cpp native/InputBindings.cpp native/FramePresenter.cpp native/NitroSymbols.cpp native/DssRuntime.cpp
    native/CrashHandler.cpp)
if(WIN32)
    list(APPEND DQIV_GAME_NATIVE native/DragonQuestIV.rc)
endif()
add_executable(DragonQuestIV WIN32 ${DQIV_GAME_NATIVE})
if(MSVC)
    target_link_libraries(DragonQuestIV PRIVATE dqiv_game dqiv_nitro_system dqiv_sound dqiv_audio)
else()
    target_link_libraries(DragonQuestIV PRIVATE dqiv_nitro_system dqiv_sound dqiv_audio)
endif()
set(overlay_ids "")
foreach(id RANGE 0 37)
    if(id LESS 10)
        set(directory "ov00${id}")
    else()
        set(directory "ov0${id}")
    endif()
    file(GLOB_RECURSE overlay_sources CONFIGURE_DEPENDS "game/src/${directory}/*.cpp")
    if(MSVC)
        dqiv_overlay_source(${id} dqiv_game ${overlay_sources})
    else()
        dqiv_overlay_objects(${id} DragonQuestIV ${overlay_sources})
    endif()
    list(APPEND overlay_ids ${id})
endforeach()
set(main_sources ${DQIV_GAME_SOURCES})
list(FILTER main_sources INCLUDE REGEX "/main/")
if(MSVC)
    dqiv_overlay_source(38 dqiv_game ${main_sources})
    dqiv_overlay_registry(DragonQuestIV gameOverlayImages ${overlay_ids} 38)
    # Every module initializer must survive archive extraction even when no
    # currently linked scene refers to an individual global object by name.
    # The DS keeps read-only data in RAM and the game writes to some of it
    # (battle effect parameters, for one): constant data stays writable.
    target_link_options(DragonQuestIV PRIVATE "/WHOLEARCHIVE:$<TARGET_FILE:dqiv_game>" /SECTION:.rdata,RW
        /ENTRY:mainCRTStartup /DEBUG:FULL /INCREMENTAL:NO)
else()
    dqiv_overlay_objects(38 DragonQuestIV ${main_sources})
    # Each module's sections are gathered by a linker script (see
    # cmake/NativeOverlays.cmake); constant data is made writable at startup
    # (GameBoot.cpp). The C++ runtime is linked in: the game needs only the C
    # library and the system's graphics and sound libraries.
    dqiv_overlay_registry_elf(DragonQuestIV gameOverlayImages ${overlay_ids} 38)
    option(DQIV_STATIC_RUNTIME "Link the C++ runtime into the executables when it can be" ON)
    if(DQIV_STATIC_RUNTIME)
        include(CheckCXXSourceCompiles)
        set(CMAKE_REQUIRED_LINK_OPTIONS -static-libstdc++ -static-libgcc)
        check_cxx_source_compiles("#include <string>\nint main(){std::string s(\"x\");return int(s.size())-1;}" DQIV_STATIC_RUNTIME_LINKS)
        unset(CMAKE_REQUIRED_LINK_OPTIONS)
        if(DQIV_STATIC_RUNTIME_LINKS)
            target_link_options(DragonQuestIV PRIVATE -static-libstdc++ -static-libgcc)
            target_link_options(dqiv_pack PRIVATE -static-libstdc++ -static-libgcc)
        else()
            message(STATUS "No static 32-bit C++ runtime: the game will need the system's 32-bit libstdc++")
        endif()
    endif()
    # The window's icon, built into the executable.
    set(icon_include "${CMAKE_CURRENT_BINARY_DIR}/generated/WindowIcon.inc")
    if("${CMAKE_CURRENT_SOURCE_DIR}/icon/DragonQuestIV.png" IS_NEWER_THAN "${icon_include}")
        file(READ "${CMAKE_CURRENT_SOURCE_DIR}/icon/DragonQuestIV.png" icon_hex HEX)
        string(REGEX REPLACE "([0-9a-f][0-9a-f])" "0x\\1," icon_bytes "${icon_hex}")
        file(WRITE "${icon_include}" "${icon_bytes}\n")
    endif()
    target_include_directories(DragonQuestIV PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/generated")
    target_include_directories(DragonQuestIV PRIVATE "${CMAKE_BINARY_DIR}/_deps/stb")
    target_link_libraries(DragonQuestIV PRIVATE ${CMAKE_DL_LIBS})
endif()

if(MSVC)
    target_compile_options(dqiv_core PRIVATE /utf-8 /W4 /wd4068)
    target_compile_options(dqiv_game PRIVATE /utf-8 /wd4068 /Gy /MP8)
    target_compile_options(dqiv_nitro_system PRIVATE /utf-8 /wd4068 /Gy /Gw /MP8)
    target_compile_options(DragonQuestIV PRIVATE /utf-8)
endif()
