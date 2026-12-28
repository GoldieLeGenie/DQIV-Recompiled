#!/usr/bin/env bash
# Builds the game on Linux and writes dist/DragonQuestIV, with every resource
# packed inside: the game's data (assets) and the PC version's additions
# (addons). When assets is incomplete, its data is extracted first from the
# files in ROMandOBBfileHere: the European DS ROM (.nds, or a .zip holding it)
# and the Android version's data file (.obb, optional: HD sound).
# The game keeps its save, settings and journal in dist/saves.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

build=build-linux
inbox=ROMandOBBfileHere
red=$'\e[31m'; green=$'\e[32m'; yellow=$'\e[33m'; plain=$'\e[0m'
[ -t 1 ] || { red=; green=; yellow=; plain=; }

fail() { echo; echo "${red}ERROR: $*${plain}" >&2; exit 1; }
warn() { echo "${yellow}WARNING: $*${plain}" >&2; }

# The distribution, for the package names in the messages.
distribution=other
if [ -r /etc/os-release ]; then
    . /etc/os-release
    case " ${ID:-} ${ID_LIKE:-} " in
        *" debian "*|*" ubuntu "*) distribution=debian ;;
        *" fedora "*|*" rhel "*) distribution=fedora ;;
        *" arch "*) distribution=arch ;;
        *" suse "*|*" opensuse "*) distribution=suse ;;
    esac
fi
packages() {
    case $distribution in
        debian) echo "sudo dpkg --add-architecture i386 && sudo apt update
  sudo apt install build-essential g++-multilib cmake ninja-build pkg-config unzip \\
    libx11-dev:i386 libxext-dev:i386 libxcursor-dev:i386 libxi-dev:i386 libxfixes-dev:i386 \\
    libxrandr-dev:i386 libxss-dev:i386 libxtst-dev:i386 libxkbcommon-dev:i386 \\
    libwayland-dev:i386 wayland-protocols libgl-dev:i386 libegl-dev:i386 libgl1-mesa-dri:i386 \\
    libasound2-dev:i386 libpipewire-0.3-dev:i386 libudev-dev:i386" ;;
        fedora) echo "sudo dnf install gcc-c++ cmake ninja-build pkgconf unzip glibc-devel.i686 libstdc++-devel.i686 \\
    libstdc++-static.i686 libX11-devel.i686 libXext-devel.i686 libXcursor-devel.i686 libXi-devel.i686 \\
    libXfixes-devel.i686 libXrandr-devel.i686 libXScrnSaver-devel.i686 libXtst-devel.i686 \\
    libxkbcommon-devel.i686 wayland-devel.i686 mesa-libGL-devel.i686 mesa-libEGL-devel.i686 \\
    mesa-dri-drivers.i686 alsa-lib-devel.i686 pipewire-devel.i686 pulseaudio-libs-devel.i686 systemd-devel.i686" ;;
        arch) echo "enable the [multilib] repository in /etc/pacman.conf, then
  sudo pacman -S --needed base-devel cmake ninja unzip lib32-gcc-libs lib32-glibc lib32-libx11 lib32-libxext \\
    lib32-libxcursor lib32-libxi lib32-libxfixes lib32-libxrandr lib32-libxss lib32-libxtst \\
    lib32-libxkbcommon lib32-wayland wayland-protocols lib32-mesa lib32-alsa-lib lib32-pipewire lib32-libpulse" ;;
        *) echo "a C++20 compiler able to build 32-bit programs (-m32), CMake 3.24 or later, and the
  32-bit (i386) development files of X11, OpenGL/EGL and ALSA or PulseAudio" ;;
    esac
}

# Tools: CMake 3.24 or later, a C++ compiler that builds and links 32-bit
# programs (the one CMake will use: $CXX, or c++).
command -v cmake >/dev/null || fail "CMake was not found. Install it:
  $(packages)"
cmake_version=$(cmake --version | sed -n 1p | sed 's/[^0-9.]*\([0-9.]*\).*/\1/')
if [ "$(printf '%s\n3.24\n' "$cmake_version" | sort -V | sed -n 1p)" != "3.24" ]; then
    fail "CMake $cmake_version is too old: 3.24 or later is needed."
fi
cxx=${CXX:-$(command -v c++ || command -v g++ || command -v clang++ || true)}
[ -n "$cxx" ] || fail "No C++ compiler was found. Install one:
  $(packages)"
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT
printf '#include <string>\n#include <filesystem>\nint main(){std::string s="x";return int(sizeof(void*))-4+int(std::filesystem::exists(s));}\n' > "$probe/probe.cpp"
if ! "$cxx" -m32 -std=c++20 "$probe/probe.cpp" -o "$probe/probe" 2>"$probe/log"; then
    sed 's/^/  /' "$probe/log" | tail -5 >&2
    fail "$cxx cannot build 32-bit programs (the game is 32-bit). Install its 32-bit support:
  $(packages)"
fi
generator="Unix Makefiles"
command -v ninja >/dev/null && generator=Ninja
echo "Compiler: $cxx ($("$cxx" --version | sed -n 1p))"
echo "CMake: $(command -v cmake) ($cmake_version, $generator)"

# A build folder made with another generator is configured again from scratch.
if [ -f "$build/CMakeCache.txt" ]; then
    previous=$(sed -n 's/^CMAKE_GENERATOR:INTERNAL=//p' "$build/CMakeCache.txt")
    if [ -n "$previous" ] && [ "$previous" != "$generator" ]; then
        echo "$build was made with $previous: configuring it again for $generator"
        rm -rf "$build/CMakeCache.txt" "$build/CMakeFiles"
        find "$build/_deps" -maxdepth 1 -type d -name '*-subbuild' -exec rm -rf {} + 2>/dev/null || true
    fi
fi
cmake -S . -B "$build" -G "$generator" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$PWD/cmake/linux-i386.cmake" "$@" \
    || fail "Configuration failed (see the messages above). The packages the build needs:
  $(packages)"
cmake --build "$build" --parallel "$(nproc 2>/dev/null || echo 4)" || fail "Build failed (see the messages above)"
# The setup window (installer/gui.py) only needs the compiled programs: it extracts and packs itself.
if [ -n "${DQIV_COMPILE_ONLY:-}" ]; then echo "Compiled"; exit 0; fi
pack="./$build/dqiv_pack"

# The game's data, from the player's ROM.
first() { find "$1" -maxdepth "${3:-1}" -type f -iname "$2" 2>/dev/null | sort | sed -n 1p; }
if [ ! -f assets/data/SOUND/sound_data.sdat ]; then
    rom=$(first "$inbox" '*.nds')
    unzipped=
    if [ -z "$rom" ]; then
        zip=$(first "$inbox" '*.zip')
        if [ -n "$zip" ]; then
            unzipped="$build/rom"
            rm -rf "$unzipped"; mkdir -p "$unzipped"
            if command -v unzip >/dev/null; then unzip -q -o "$zip" -d "$unzipped"
            elif command -v bsdtar >/dev/null; then bsdtar -xf "$zip" -C "$unzipped"
            elif command -v python3 >/dev/null; then python3 -m zipfile -e "$zip" "$unzipped"
            else fail "unzip was not found: install it, or extract the .nds from $(basename "$zip") into $inbox"; fi
            rom=$(first "$unzipped" '*.nds' 8)
            [ -n "$rom" ] || fail "$(basename "$zip") contains no .nds ROM"
        fi
    fi
    [ -n "$rom" ] || fail "Put your European Dragon Quest IV ROM (.nds, or a .zip holding it) in the $inbox folder, then build again."
    echo "Extracting the game's data from $(basename "$rom")"
    "$pack" --rom "$rom" assets || fail "ROM extraction failed"
    [ -z "$unzipped" ] || rm -rf "$unzipped"
fi

# HD sound, from the Android version's data file (optional).
if [ ! -f assets/data/SOUND/MOBILE/snd_vol.dat ]; then
    obb=$(first "$inbox" '*.obb')
    if [ -n "$obb" ]; then
        echo "Extracting the HD sound from $(basename "$obb")"
        "$pack" --obb "$obb" assets || fail "HD sound extraction failed"
    else
        warn "No .obb file in $inbox: the game will use the DS sound."
    fi
fi

mkdir -p dist
rm -f dist/DragonQuestIV.packing
"$pack" "$build/DragonQuestIV" assets addons dist/DragonQuestIV || fail "Packaging failed"
chmod +x dist/DragonQuestIV

# A menu entry and the icon beside the game (copy the .desktop file into
# ~/.local/share/applications to see the game among the applications).
cp icon/DragonQuestIV.png dist/DragonQuestIV.png
cat > dist/DragonQuestIV.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Dragon Quest IV
Comment=Dragon Quest IV: Chapters of the Chosen, native PC version
Exec="$PWD/dist/DragonQuestIV"
Path=$PWD/dist
Icon=$PWD/dist/DragonQuestIV.png
StartupWMClass=DragonQuestIV
Categories=Game;RolePlaying;
Terminal=false
EOF
chmod +x dist/DragonQuestIV.desktop

# The 32-bit libraries the game opens when it starts: graphics, window, sound.
if command -v ldconfig >/dev/null || [ -x /sbin/ldconfig ]; then
    libraries=$( (command -v ldconfig >/dev/null && ldconfig -p || /sbin/ldconfig -p) 2>/dev/null | grep -v 'x86-64' || true)
    has() { grep -qE "^\s*($1) " <<<"$libraries"; }
    has 'libGL\.so\.1|libOpenGL\.so\.0|libEGL\.so\.1' || warn "No 32-bit OpenGL library (libGL.so.1) was found: the game will not start without it (Debian/Ubuntu: libgl1:i386 libgl1-mesa-dri:i386; Fedora: mesa-libGL.i686 mesa-dri-drivers.i686; Arch: lib32-mesa; NVIDIA: the driver's 32-bit libraries)."
    has 'libX11\.so\.6|libwayland-client\.so\.0' || warn "No 32-bit X11 or Wayland library was found: the game will not open its window (Debian/Ubuntu: libx11-6:i386)."
    has 'libpulse\.so\.0|libpipewire-0\.3\.so\.0|libasound\.so\.2' || warn "No 32-bit sound library was found: the game will be silent (Debian/Ubuntu: libpulse0:i386 or libasound2t64:i386)."
fi

echo "${green}Created dist/DragonQuestIV${plain}"
