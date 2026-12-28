<p align="center"><img src="icon/DragonQuestIV.png" width="200" alt="Dragon Quest IV PC icon"></p>
<p align="center"><a href="https://ko-fi.com/goldiie"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support me on Ko-fi"></a></p>

# Dragon Quest IV: native PC version

The original Nintendo DS game (built from its decompilation) runs natively on Windows and Linux, without an emulator. It has HD rendering, both screens joined into one 16:9 picture, the mobile version's sound and the party chat back in every language.

![The town in HD, 16:9](docs/images/town.jpg)

## Playing

Double-click `dist\DragonQuestIV.exe`. Every game resource is packed inside it, so it can be moved on its own.

The game keeps its files in a `saves` folder next to the executable:

| File | Contents |
| --- | --- |
| `dqiv_eur.sav` | the game save |
| `settings.ini` | the PC settings |
| `achievements.ini` | the achievements unlocked |
| `journal.txt` | the log (details of an error, if the game stops) |

Moving the game together with its `saves` folder keeps your progress. On the first start, a save from an earlier version (`%LOCALAPPDATA%\DQIV-PC`) is copied into `saves` automatically.

### On Linux

Run `dist/DragonQuestIV` (double-click it, or start it from a terminal). As on Windows, every resource is packed inside it and its `saves` folder is created beside it; when that folder cannot be written (the game copied into a system folder), the files go to `~/.local/share/DQIV-PC` instead. `dist/DragonQuestIV.desktop` adds the game to the applications menu: copy it into `~/.local/share/applications`. Screenshots (F12) are saved in `~/.local/share/DQIV-PC`.

### Default controls

All keys and gamepad buttons can be changed in the settings.

| Action | Keyboard | Gamepad |
| --- | --- | --- |
| Move / choose | Arrow keys | D-pad or left stick |
| A (confirm) | Z or Space | A |
| B (cancel) | X, Backspace or Escape | B |
| X / Y | S / A | Y / X |
| L / R | Q / W | LB / RB |
| Start / Select | Enter / Right Shift | Start / Back |
| Party chat (when walking, outside menus) | E | B |
| Camera zoom | Mouse wheel, numpad + / - | Right stick |
| DS touch screen | Left click on the bottom view | |

Letters follow the active keyboard layout (AZERTY included).

Function keys:
- **F8**: 16:9 picture or the DS screens' width.
- **F9**: window size.
- **F10**: stretch or keep proportions.
- **F11**: fullscreen.
- **F12**: PNG screenshot, saved in `%AppData\Roaming\DQIV-PC` (Linux: `~/.local/share/DQIV-PC`).

## What's new

### Both screens become one picture

On the DS, towns and dungeons are drawn on two screens, each at 30 frames per second (the bottom screen on odd frames, the top one on even frames). Here every frame is drawn whole by the bottom camera, extended over the top screen: one seamless picture at 60 frames per second. In 16:9 the scene widens at the sides.

![The DS screens beside the PC picture, same moment](docs/images/ds-vs-pc.jpg)

### HD rendering

The 3D is drawn by the graphics card at the window's resolution:
- 2x supersampling, which lowers itself automatically if the card can't hold 60 fps;
- textures upscaled (Scale2x) and filtered;
- backgrounds, sprites and text keep sharp pixels at any size.

Menu icons and the party's portraits are drawn in high resolution. Above 60 fps (120, 144, 165, 240 Hz or unlimited), the 3D is redrawn between the game's frames for smoother movement.

The world map fills the whole picture and scrolls at 60 frames per second. The top screen's map becomes an inset.

![The world map in full screen](docs/images/world-map.jpg)

The opening's cloud sky is widened to fill 16:9.

![The opening sky in 16:9](docs/images/intro.jpg)

### Camera zoom

The camera zooms from 50% to 200% in towns, dungeons and on the world map. Use the mouse wheel, numpad + / -, the right stick, or Settings > Display.

![Camera zoom, 70% and 170%](docs/images/camera-zoom.jpg)

### 16:9 battles

Battles fill the 16:9 picture: the party's windows are drawn a little smaller at the top, the commands keep their place at the bottom, and the scene is zoomed so that the monsters fill the room between them, groups of four included (up to twice their DS size; 1.15 to 1.5 times for the tallest bosses such as Estark, seen whole). The monsters' names, the damage numbers and the light on the targeted monster follow the monsters outside the DS bottom screen, above it and beside it; monsters and names never touch the windows or the menus. Settings > Display > Battle display also offers **Panorama** (the scene over the whole picture, with the party's windows on top; Battle zoom brings the monsters closer, bosses are fitted under the windows) and **DS screens** (the original two screens).

![A 16:9 battle](docs/images/battle.jpg)

### Monster names colored by HP

As in the HD-2D remakes, a monster group's name turns yellow when one of them is at 25% of its HP or less, and red under 10%.

![Master Kung's name in red](docs/images/monster-hp-colors.jpg)

### Party chat is back

The Japanese and mobile versions let you talk to your party; the European DS version had removed it. Press **E** (or **B** on a gamepad) while walking, or use "Talk" with nobody in front of you, and a party member says something. Lines depend on the place, the story so far, the time of day and who is in the party.

The English text comes from the mobile version, with the fixes of the dq4-partychat-patcher.

![Party chat in English](docs/images/party-chat.jpg)

All 7,796 lines were translated into French, German, Italian and Spanish, in the style of the official DS translations: official names, and characters keep their accents (Alena, Kiryl and Borya keep their Zamoksvan accent). Japanese uses the original text of the Japanese DS version. The files are in `addons/data/MESS/<language>/b05xxxxx.mpt`.

![Party chat in French, German, Italian and Spanish](docs/images/party-chat-translations.jpg)

### Japanese

The game can be played in Japanese: texts, menus and party chat, taken from the original Japanese version, whose texts are already in the European game data. Choose "Japanese" (日本語) in Settings > Game > Language. The language changes at once, even in the middle of a game. In Japanese, the party windows have no portrait, so the names use the full width.

![The game in Japanese](docs/images/japanese.jpg)

### HD sound from the mobile version

Settings > Game > HD sound:
- **Mobile** (the default) plays the smartphone version's recordings instead of the DS synthesizer: music in Ogg Vorbis 44.1 kHz stereo, sound effects in ADPCM. Loops, volumes and fades stay the same.
- **DS** brings back the original sound.

They come from the Android version's data file (`.obb`), extracted when the game is built (see [Building](#building)).

### PC settings

The same screen, in the game's style, opens from "Settings" in the adventure log menu and, during a game, from **Misc > Settings** (it replaces the DS's three sliders). L / R switch between the four pages. Left / right change the selected line.

![The settings in the Misc menu](docs/images/settings.jpg)

- **Game**:
  - text speed: Slow, Normal, Fast, Instant;
  - battle speed, x1 to x4: the whole battle runs faster, the music keeps its tempo;
  - battle messages, music and sound effects (during a game);
  - volume, HD sound, language;
  - FPS display.
- **Display**:
  - fullscreen and window size;
  - frames per second: 60, 120, 144, 165, 240 or unlimited;
  - camera zoom;
  - 16:9 or DS screens, stretching;
  - battle display: Large (default: monsters zoomed to fill the battle area), Panorama (zoom set below), or the DS's two original screens;
  - battle zoom (Panorama battles): 100%, 125%, 150% or 175% (default), the monsters seen closer;
  - vertical sync, 3D quality, smooth textures (No: the original DS pixels, without upscaling or filtering).
- **Keyboard** and **Gamepad**: the key or button for each action (A, B, X, Y, L, R, Start, Select, directions, party chat); the gamepad's triggers (LT / RT) can be bound too. Press A on a line, then the new key or button; Escape cancels. "Default controls" restores the page.

On laptops with two graphics chips, the game asks for the dedicated one (NVIDIA / AMD).

### Achievements

The 80 achievements of [RetroAchievements' set](https://retroachievements.org/game/9770) are earned in the game itself: when one is unlocked, a notification with its badge, its title and its description slides in at the bottom right of the screen. **Misc > Achievements** during a game, or "Achievements" in the adventure log menu, lists them on two pages (L / R): those unlocked and those still missing, with their badges and descriptions. Titles and descriptions follow the game's language (French, German, Italian and Spanish use the names of the official translations; Japanese shows the English ones). They are kept in `saves\achievements.ini`, for every adventure log. The badges are in `addons\achievements`.

### More

- **Quitting**: "Quit game" in the adventure log menu closes the game (keyboard or gamepad). After "End adventure" at a church, the "turn the power off" screen closes the game on A, B or Start.
- **Quick save anywhere**: Misc > Quick save works everywhere, dungeons included, except in the middle of an action (rope, fall, stairs). The game then goes on; on the DS it stopped. Resuming the interrupted adventure from the adventure log menu brings you back to the exact same spot.
- **Shops**: the buy list has tabs at the top: every item first, then the categories the shop sells (weapons, armour, shields, helmets, accessories, items); L / R switch tabs. Every item has its HD icon next to its name.
- **Menus over the world**: the scenery stays on the whole 16:9 picture, frozen as on the DS, and the windows float over it. There are no black bars or stacked DS screens.
- **Two-screen scenes** (logos, casino, monster book, adventure log menus): both screens are placed side by side and enlarged. When one screen stays empty, the other is shown alone at twice the size.
- **Transitions**: the shattering effect when a battle starts covers the whole 16:9 picture. The ending's staff roll scrolls from one screen to the other without a break.
- **Wireless**: the DS radio is emulated with no other console in range (tag mode, exchanges). The game behaves like a single DS and stays fully playable.


## Building

### The setup window

The easiest way: double-click **`Setup.bat`** (Windows) or **`Setup.sh`** (Linux). A window asks for your European ROM (`.nds`, or a `.zip` that holds it), the optional Android `.obb` and the game folder; it checks each file as soon as you choose it (a ROM of another region or a wrong `.obb` is named at once), then compiles the game, extracts your files, builds the game and adds it to the applications menu (Linux) or puts a shortcut on the desktop (Windows), each step with its progress and the build's log. "Play" starts the game at the end. It is in French and English.

It needs Python 3.8 or later with Tkinter (Windows: python.org's installer, with "tcl/tk and IDLE" ticked; Debian/Ubuntu: `python3-tk`; Fedora: `python3-tkinter`; Arch: `tk`), and the same tools as the scripts below, which it runs to compile. Without a window: `python -m installer --rom FILE [--obb FILE] --dest DIR [--menu | --shortcut]`.

### With the build scripts

The project contains no game data: it comes from your own copies of the game. Put them in the `ROMandOBBfileHere` folder:

| File | |
| --- | --- |
| Your **European Dragon Quest IV ROM** for Nintendo DS (game code `YIVP`): the `.nds` file, or a `.zip` that contains it | required |
| The **Android version's data file** (`main.xxxxx.com.square_enix.android_googleplay.dq4.obb`) | optional: HD music and sound effects; without it, the game uses the DS sound |

You also need:
- Visual Studio 2026 or 2022 (the free Community edition is enough) with the **Desktop development with C++** workload, which brings the Windows SDK and CMake (with Visual Studio 2026, CMake 4.2 or later: the one it comes with is);
- Internet access on the first build: SDL3 and stb_vorbis are downloaded and checked.

Then double-click **`build.bat`**, or run in a terminal:

```bash
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The window stays open at the end: it shows `Created dist\DragonQuestIV.exe`, or an `ERROR:` line saying what is missing (Visual Studio's C++ workload, CMake, the ROM). The first build takes a few minutes.

The script:
1. compiles the game;
2. if the `assets` folder is missing the game's data, extracts it from the ROM (the ROM's own file system, unchanged);
3. if it is missing the HD sound and an `.obb` is there, extracts its sounds;
4. packs everything into `dist\DragonQuestIV.exe`.

The extraction is done only once: later builds reuse `assets`. To redo it, delete `assets`.

The build is 32-bit (Win32), because the original game resources contain 32-bit pointers; it runs on 64-bit Windows. Intermediate files go to `build32`, which can be deleted afterwards: only `dist\DragonQuestIV.exe` matters.

### Building on Linux

The Linux version is the same game, built by GCC: a 32-bit (i386) program, like the Windows one, which runs on 64-bit Linux with the system's 32-bit libraries (the ones Steam also uses). It draws with OpenGL 3.3 through SDL (X11 or Wayland) and plays its sound through PipeWire, PulseAudio or ALSA.

Put your ROM (and, optionally, the `.obb`) in `ROMandOBBfileHere` as above, install the tools and the 32-bit development files, then run `./build.sh`.

**Debian, Ubuntu, Linux Mint, Pop!_OS**:

```bash
sudo dpkg --add-architecture i386 && sudo apt update
sudo apt install build-essential g++-multilib cmake ninja-build pkg-config unzip \
  libx11-dev:i386 libxext-dev:i386 libxcursor-dev:i386 libxi-dev:i386 libxfixes-dev:i386 \
  libxrandr-dev:i386 libxss-dev:i386 libxtst-dev:i386 libxkbcommon-dev:i386 \
  libwayland-dev:i386 wayland-protocols libgl-dev:i386 libegl-dev:i386 libgl1-mesa-dri:i386 \
  libasound2-dev:i386 libpipewire-0.3-dev:i386 libudev-dev:i386
```

`libpipewire-0.3-dev:i386` lets SDL use PipeWire directly: on systems where ALSA's `default` device points to PipeWire, an ALSA-only build fails to open audio because the 32-bit `libasound_module_pcm_pipewire.so` plugin does not exist. `libasound2-dev:i386` provides the ALSA fallback. On Ubuntu 24.04 `libpulse-dev:i386` is not installable alongside the other `i386` development packages (glib multiarch dependency), so PulseAudio is omitted here.

On immutable systems (Fedora Kinoite, Bazzite, SteamOS), `/usr` is read-only: run the build inside a distrobox container that has these 32-bit development packages (its home directory is shared, so the project can live in `$HOME`), while the compiled game runs on the host with its 32-bit runtime libraries.

**Fedora**:

```bash
sudo dnf install gcc-c++ cmake ninja-build pkgconf unzip glibc-devel.i686 libstdc++-devel.i686 \
  libstdc++-static.i686 libX11-devel.i686 libXext-devel.i686 libXcursor-devel.i686 libXi-devel.i686 \
  libXfixes-devel.i686 libXrandr-devel.i686 libXScrnSaver-devel.i686 libXtst-devel.i686 \
  libxkbcommon-devel.i686 wayland-devel.i686 mesa-libGL-devel.i686 mesa-libEGL-devel.i686 \
  mesa-dri-drivers.i686 alsa-lib-devel.i686 pipewire-devel.i686 pulseaudio-libs-devel.i686 systemd-devel.i686
```

**Arch, Manjaro, EndeavourOS** (with the `[multilib]` repository enabled in `/etc/pacman.conf`):

```bash
sudo pacman -S --needed base-devel cmake ninja unzip lib32-gcc-libs lib32-glibc lib32-libx11 lib32-libxext \
  lib32-libxcursor lib32-libxi lib32-libxfixes lib32-libxrandr lib32-libxss lib32-libxtst \
  lib32-libxkbcommon lib32-wayland wayland-protocols lib32-mesa lib32-alsa-lib lib32-pipewire lib32-libpulse
```

With an NVIDIA card and its proprietary driver, its 32-bit libraries are needed too (Ubuntu: `libnvidia-gl-<version>:i386`; Arch: `lib32-nvidia-utils`), as for Steam.

```bash
./build.sh
```

The script works as `build.ps1`: it checks the compiler (a clear `ERROR:` with the packages to install when its 32-bit support is missing), compiles the game in `build-linux`, extracts the data from the ROM and the `.obb` once into `assets`, then writes `dist/DragonQuestIV`, `dist/DragonQuestIV.desktop` and the icon. At the end it warns when a 32-bit library the game opens at startup (OpenGL, X11 or Wayland, sound) is missing. Options after `./build.sh` go to CMake, for example `./build.sh -DDQIV_STATIC_RUNTIME=OFF`.

Notes:
- The C++ runtime is built into the executable when the system has its static 32-bit version (`libstdc++.a`); otherwise the game uses the system's 32-bit `libstdc++`.
- The interface text (FPS counter, achievement notifications) uses the system's fonts, found by fontconfig (DejaVu Sans, Noto Sans, Liberation Sans...). `DQIV_FONT=/path/to/font.ttf` chooses another one.
- `SDL_VIDEO_DRIVER=x11` or `SDL_VIDEO_DRIVER=wayland` chooses the window system. On laptops with two graphics chips, `DRI_PRIME=1` (Mesa) or `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia` (NVIDIA) runs the game on the dedicated one.
- If the game stops, `saves/journal.txt` has the error and, after a crash, the addresses of the calls: `addr2line -f -C -e build-linux/DragonQuestIV 0x...` names them.

What differs from the Windows build (`native/`, `cmake/`): SDK threads are `ucontext` fibers instead of Windows fibers; the crash handler and the DS-style division by zero use signals; each game module's data, zero-filled data and initializers are gathered by a generated linker script (`cmake/NativeOverlays.cmake`) instead of MSVC's `init_seg`, and its destructors are routed by `--wrap=__cxa_atexit`; read-only data is made writable at startup (MSVC: `/SECTION:.rdata,RW`); the interface text is drawn with stb_truetype instead of GDI. The game code itself builds unchanged, apart from a few places where GCC would read undefined behaviour differently from MSVC (a missing `return`, a loop past an array, references to temporaries, a three-entry message array declared with two).

### Project contents

| Folder / file | Contents |
| --- | --- |
| `game\` | the game's sources (decompilation) and the parts of the DS SDKs it uses |
| `native\` | the PC layer: window, OpenGL rendering, sound, files, settings |
| `addons\` | the PC version's additions: the party chat texts (English, French, German, Italian, Spanish) |
| `ROMandOBBfileHere\` | where you put your ROM and `.obb` (never added to git) |
| `assets\` | created by `build.ps1`: the game's data extracted from your ROM and `.obb` (never added to git) |
| `icon\` | the game's icon (`DragonQuestIV.ico`, built into the executable) |
| `docs\images\` | the pictures of this page |
| `cmake\` | placement of the game's modules (DS overlays), the Linux 32-bit settings |
| `build.bat` | double-click to run `build.ps1` |
| `build.ps1` | builds the game and creates `dist\DragonQuestIV.exe` |
| `build.sh` | Linux: builds the game and creates `dist/DragonQuestIV` |
| `Setup.bat`, `Setup.sh` | open the setup window (`installer\`: the window, `gui.py`, over the command line, `backend.py`) |
| `cmake/linux-i386.cmake` | Linux: the 32-bit build settings (used by `build.sh` and the `linux-game` preset) |
