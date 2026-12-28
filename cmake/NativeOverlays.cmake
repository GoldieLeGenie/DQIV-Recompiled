# MSVC's custom init_seg suppresses CRT startup construction and redirects
# destructor registration. Writable data and local-static guards have their own
# sections, so a scene reload starts from the pre-constructor image.
# https://learn.microsoft.com/en-us/cpp/preprocessor/init-seg
function(dqiv_overlay_source id target)
    set(header "${CMAKE_CURRENT_BINARY_DIR}/overlays/module${id}.hpp")
    file(GENERATE OUTPUT "${header}" CONTENT "#pragma once\n#pragma warning(disable:4075) // Custom initialization is intentional.\nextern \"C\" int __cdecl pcOverlayExit${id}(void (__cdecl*)());\n#pragma init_seg(\".i$${id}m\", pcOverlayExit${id})\n#pragma data_seg(\".d$${id}m\")\n#pragma bss_seg(\".b$${id}m\")\n")
    foreach(source IN LISTS ARGN)
        set_property(SOURCE "${source}" APPEND PROPERTY COMPILE_OPTIONS
            "$<$<STREQUAL:$<TARGET_PROPERTY:NAME>,${target}>:/FI${header}>"
            "$<$<STREQUAL:$<TARGET_PROPERTY:NAME>,${target}>:/Gw->"
            "$<$<STREQUAL:$<TARGET_PROPERTY:NAME>,${target}>:/Zc:threadSafeInit->")
    endforeach()
endfunction()

function(dqiv_overlay_registry target registry)
    set(source "${CMAKE_CURRENT_BINARY_DIR}/overlays/${registry}.cpp")
    set(code "#include \"NitroOverlays.hpp\"\n#include <span>\n")
    set(entries "")
    foreach(id IN LISTS ARGN)
        string(APPEND code "extern \"C\" int __cdecl pcOverlayExit${id}(pc::OverlayFunction f) { return pcRegisterOverlayDestructor(${id},f); }\n")
        foreach(segment IN ITEMS d)
            string(APPEND code "#pragma section(\".${segment}$${id}a\",read,write)\n#pragma section(\".${segment}$${id}z\",read,write)\n__declspec(allocate(\".${segment}$${id}a\")) unsigned char ${segment}${id}Begin=0;\n__declspec(allocate(\".${segment}$${id}z\")) unsigned char ${segment}${id}End=0;\n")
        endforeach()
        string(APPEND code "#pragma bss_seg(\".b$${id}a\")\nunsigned char b${id}Begin;\n#pragma bss_seg(\".b$${id}z\")\nunsigned char b${id}End;\n#pragma bss_seg()\n")
        string(APPEND code "#pragma section(\".i$${id}a\",read)\n#pragma section(\".i$${id}z\",read)\n__declspec(allocate(\".i$${id}a\")) const pc::OverlayFunction i${id}Begin=nullptr;\n__declspec(allocate(\".i$${id}z\")) const pc::OverlayFunction i${id}End=nullptr;\n")
        string(APPEND entries "{${id},{&d${id}Begin+1,&d${id}End},{&b${id}Begin+1,&b${id}End},&i${id}Begin+1,&i${id}End},\n")
    endforeach()
    string(APPEND code "std::span<const pc::OverlayImage> ${registry}() { static const pc::OverlayImage images[]={\n${entries}};return images;}\n")
    file(GENERATE OUTPUT "${source}" CONTENT "${code}")
    target_sources(${target} PRIVATE "${source}")
endfunction()

# GCC and Clang (ELF, Linux): each module is an object library; a linker
# script gathers its writable data, its zero-filled data and its initializers
# (.init_array) into sections of their own, between symbols the registry
# reads, so the C runtime does not construct them at startup. Destructors go
# through --wrap=__cxa_atexit (NitroOverlays.cpp), which knows a module by its
# objects' addresses. Local-static guards are plain bytes in the module's
# zero-filled data, reset with it.
function(dqiv_overlay_objects id target)
    if(NOT ARGN)
        return()
    endif()
    add_library(dqiv_ov${id} OBJECT ${ARGN})
    target_link_libraries(dqiv_ov${id} PUBLIC dqiv_core)
    target_compile_options(dqiv_ov${id} PRIVATE -fno-threadsafe-statics)
    target_link_libraries(${target} PRIVATE dqiv_ov${id})
    set_property(GLOBAL APPEND PROPERTY DQIV_ELF_OVERLAYS ${id})
endfunction()

function(dqiv_overlay_registry_elf target registry)
    get_property(present GLOBAL PROPERTY DQIV_ELF_OVERLAYS)
    set(source "${CMAKE_CURRENT_BINARY_DIR}/overlays/${registry}.cpp")
    set(script "${CMAKE_CURRENT_BINARY_DIR}/overlays/${registry}.ld")
    set(code "#include \"NitroOverlays.hpp\"\n#include <span>\nextern \"C\" {\n")
    set(entries "")
    set(init "SECTIONS\n{\n")
    set(data "SECTIONS\n{\n")
    set(bss "SECTIONS\n{\n")
    foreach(id IN LISTS ARGN)
        if(NOT id IN_LIST present)
            # A module without code: nothing to restore or construct.
            string(APPEND entries "{${id},{nullptr,nullptr},{nullptr,nullptr},nullptr,nullptr},\n")
            continue()
        endif()
        set(files "*dqiv_ov${id}.dir/*")
        string(APPEND code "extern unsigned char dqiv_d${id}_begin[],dqiv_d${id}_end[],dqiv_b${id}_begin[],dqiv_b${id}_end[];\n")
        string(APPEND code "extern const pc::OverlayFunction dqiv_i${id}_begin[],dqiv_i${id}_end[];\n")
        string(APPEND entries "{${id},{dqiv_d${id}_begin,dqiv_d${id}_end},{dqiv_b${id}_begin,dqiv_b${id}_end},dqiv_i${id}_begin,dqiv_i${id}_end},\n")
        string(APPEND init "  .dqiv.init.${id} : { dqiv_i${id}_begin = .; KEEP (${files}(SORT_BY_INIT_PRIORITY(.init_array.*) .init_array .ctors)) dqiv_i${id}_end = .; }\n")
        string(APPEND data "  .dqiv.data.${id} : { dqiv_d${id}_begin = .; ${files}(.data .data.*) dqiv_d${id}_end = .; }\n")
        string(APPEND bss "  .dqiv.bss.${id} : { dqiv_b${id}_begin = .; ${files}(.bss .bss.*) dqiv_b${id}_end = .; }\n")
    endforeach()
    string(APPEND code "}\nstd::span<const pc::OverlayImage> ${registry}() { static const pc::OverlayImage images[]={\n${entries}};return images;}\n")
    # Placed before the default sections, so that they take these files' first.
    string(APPEND init "}\nINSERT BEFORE .init_array;\n")
    string(APPEND data "}\nINSERT BEFORE .data;\n")
    string(APPEND bss "}\nINSERT BEFORE .bss;\n")
    file(GENERATE OUTPUT "${source}" CONTENT "${code}")
    file(GENERATE OUTPUT "${script}" CONTENT "/* Native overlay sections of the game's modules (generated). */\n${init}${data}${bss}")
    target_sources(${target} PRIVATE "${source}")
    target_link_options(${target} PRIVATE "LINKER:-T,${script}" "LINKER:--wrap=__cxa_atexit")
    set_property(TARGET ${target} APPEND PROPERTY LINK_DEPENDS "${script}")
endfunction()
