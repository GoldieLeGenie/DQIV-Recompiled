"""Builds the playable game from the player's own files:

    python -m installer --rom FILE [--obb FILE] --dest DIR [--menu] [--shortcut]

The European DS ROM (.nds, or a .zip holding it) and, optionally, the Android version's data file (.obb) become the
game in DIR: DragonQuestIV.exe on Windows, DragonQuestIV on Linux, with every resource packed inside. The steps are
those of build.ps1 and build.sh: compile (with those scripts), extract the ROM's data and the HD sound once into the
assets folder, pack.

stdout: one JSON event per line, read by the setup window (gui.py):
    {"type": "plan", "steps": [...]}
    {"type": "step", "id": STEP, "state": "started" | "done" | "skipped" | "failed", "reason": ID}
    {"type": "progress", "id": STEP, "done": N, "total": M, "unit": "files" | "mb"}
    {"type": "log", "text": LINE}
    {"type": "warning", "id": ID, "params": {...}}
    {"type": "error", "id": ID, "params": {...}}
    {"type": "end", "result": "ok" | "failed", "exe": PATH}
Messages are ids with parameters; installer/text/<language>.json holds their text.
Exit codes: 0 done, 1 failed, 2 bad command line.
"""
import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == 'nt'
EUROPEAN = 'YIVP'
REGIONS = {'YIVE': 'us', 'YIVJ': 'jp', 'YIVP': 'eu'}   # the three Dragon Quest IV DS releases
MOBILE_MARKER = 'assets/sound/snd_vol.dat'           # in the Android .obb (GameInstall.cpp)
STEPS = ('check', 'compile', 'rom', 'obb', 'pack', 'shortcuts')
MB = 1024 * 1024


class Failure(Exception):
    """A failure the window explains: a message id and its parameters."""

    def __init__(self, id, **params):
        super().__init__(id)
        self.id, self.params = id, params


def emit(type, **fields):
    print(json.dumps(dict(type=type, **fields), ensure_ascii=False), flush=True)


# ---- the player's files ----------------------------------------------------------------------------------------------

def crc16(data):
    crc = 0xffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xa001 if crc & 1 else crc >> 1
    return crc


def rom_member(archive):
    """The .nds file of a .zip (the first one, by name)."""
    names = sorted(n for n in archive.namelist() if n.lower().endswith('.nds') and not n.endswith('/'))
    return names[0] if names else None


def check_rom(path):
    """The ROM's game code, or a Failure: a DS ROM (valid header checksum) of the European release."""
    path = Path(path)
    if not path.is_file():
        raise Failure('err.missing_rom', file=str(path))
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                member = rom_member(archive)
                if member is None:
                    raise Failure('err.zip_no_rom', file=path.name)
                with archive.open(member) as stream:
                    header = stream.read(0x200)
                size = archive.getinfo(member).file_size
        else:
            with open(path, 'rb') as stream:
                header = stream.read(0x200)
            size = path.stat().st_size
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:
        raise Failure('err.unreadable', file=path.name, detail=str(error))
    if len(header) < 0x200 or crc16(header[:0x15e]) != int.from_bytes(header[0x15e:0x160], 'little'):
        raise Failure('err.not_a_rom', file=path.name)
    code = header[12:16].decode('ascii', 'replace')
    if code != EUROPEAN:
        raise Failure('err.wrong_rom', file=path.name, code=code, region=REGIONS.get(code, 'other'))
    return {'code': code, 'size': size, 'zip': zipfile.is_zipfile(path)}


def check_obb(path):
    """The sounds' size, or a Failure: a zip archive holding the Android version's sounds."""
    path = Path(path)
    if not path.is_file():
        raise Failure('err.missing_obb', file=str(path))
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if MOBILE_MARKER not in names:
                raise Failure('err.not_obb', file=path.name)
            size = sum(i.file_size for i in archive.infolist() if i.filename.startswith('assets/sound/'))
    except (OSError, zipfile.BadZipFile) as error:
        raise Failure('err.not_obb', file=path.name, detail=str(error))
    return {'size': size}


# ---- the source tree -------------------------------------------------------------------------------------------------

class Layout:
    """Where build.ps1 and build.sh put the programs, and the folders they share with this setup."""

    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.assets = self.root / 'assets'
        self.addons = self.root / 'addons'
        self.icon = self.root / 'icon' / 'DragonQuestIV.png'
        if WINDOWS:
            build = self.root / 'build32' / 'Release'
            self.game, self.pack = build / 'DragonQuestIV.exe', build / 'dqiv_pack.exe'
            self.exe_name = 'DragonQuestIV.exe'
            self.build_command = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                                  str(self.root / 'build.ps1')]
        else:
            build = self.root / 'build-linux'
            self.game, self.pack = build / 'DragonQuestIV', build / 'dqiv_pack'
            self.exe_name = 'DragonQuestIV'
            self.build_command = ['bash', str(self.root / 'build.sh')]
        self.work = self.root / ('build32' if WINDOWS else 'build-linux')   # the build tree, temporary files

    def has_rom_data(self):
        return (self.assets / 'data' / 'SOUND' / 'sound_data.sdat').is_file()

    def has_hd_sound(self):
        return (self.assets / 'data' / 'SOUND' / 'MOBILE' / 'snd_vol.dat').is_file()


# ---- running the tools -----------------------------------------------------------------------------------------------

NINJA = re.compile(r'^\[(\d+)/(\d+)\]')


def run(command, step, cwd, env=None, progress=None):
    """Runs a tool, its output as log events; returns the lines starting at its last ERROR: line."""
    flags = 0x08000000 if WINDOWS else 0   # CREATE_NO_WINDOW: no console flashes over the setup window
    child = subprocess.Popen(command, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=flags)
    error = []
    for raw in child.stdout:
        line = re.sub(r'\x1b\[[0-9;]*m', '', raw.decode('utf-8', 'replace').rstrip('\r\n'))
        emit('log', text=line)
        if 'ERROR:' in line:
            error = [line.split('ERROR:', 1)[1].strip()]
        elif error:
            error.append(line)
        if progress:
            progress(line)
    code = child.wait()
    return code, '\n'.join(error).strip()


def compile_game(layout):
    if not layout.build_command:
        return
    env = dict(os.environ, DQIV_COMPILE_ONLY='1')

    def progress(line):
        match = NINJA.match(line)
        if match:
            emit('progress', id='compile', done=int(match.group(1)), total=int(match.group(2)), unit='files')

    code, error = run(layout.build_command, 'compile', layout.root, env, progress)
    if code != 0 or not layout.game.is_file() or not layout.pack.is_file():
        raise Failure('err.compile_failed', detail=error or 'exit code {}'.format(code))


def unzip_rom(rom, folder):
    """The .nds file of a .zip, written into folder, with progress in MB."""
    with zipfile.ZipFile(rom) as archive:
        member = rom_member(archive)
        info = archive.getinfo(member)
        target = Path(folder) / Path(member).name
        done = 0
        with archive.open(member) as source, open(target, 'wb') as out:
            while True:
                block = source.read(4 * MB)
                if not block:
                    break
                out.write(block)
                done += len(block)
                emit('progress', id='rom', done=done // MB, total=max(1, info.file_size // MB), unit='mb')
    return target


def pack_tool(layout, arguments, step):
    code, error = run([str(layout.pack)] + [str(a) for a in arguments], step, layout.root)
    if code != 0:
        detail = error
        raise Failure('err.tool_failed', step=step, code=code, detail=detail)


def free_mb(path):
    path = Path(path)
    while not path.exists() and path.parent != path:
        path = path.parent
    return shutil.disk_usage(str(path)).free // MB


def desktop_entry(layout, dest, menu):
    exe = dest / layout.exe_name
    icon = dest / 'DragonQuestIV.png'
    if layout.icon.is_file():
        shutil.copyfile(layout.icon, icon)
    text = ('[Desktop Entry]\nType=Application\nName=Dragon Quest IV\n'
            'Comment=Dragon Quest IV: Chapters of the Chosen, native PC version\n'
            'Exec="{exe}"\nPath={dest}\nIcon={icon}\nStartupWMClass=DragonQuestIV\n'
            'Categories=Game;RolePlaying;\nTerminal=false\n').format(exe=exe, dest=dest, icon=icon)
    entry = dest / 'DragonQuestIV.desktop'
    entry.write_text(text, encoding='utf-8')
    entry.chmod(entry.stat().st_mode | stat.S_IXUSR)
    if menu:
        data = os.environ.get('XDG_DATA_HOME') or str(Path.home() / '.local' / 'share')
        applications = Path(data) / 'applications'
        applications.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(entry, applications / 'DragonQuestIV.desktop')
        return str(applications / 'DragonQuestIV.desktop')
    return str(entry)


def desktop_shortcut(layout, dest):
    """Windows: a shortcut on the desktop (Windows Script Host, through PowerShell)."""
    exe = dest / layout.exe_name
    script = ("$d=[Environment]::GetFolderPath('Desktop');"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Dragon Quest IV.lnk'));"
              "$s.TargetPath=$env:DQIV_EXE;$s.WorkingDirectory=$env:DQIV_DIR;$s.Save()")
    env = dict(os.environ, DQIV_EXE=str(exe), DQIV_DIR=str(dest))
    code, _ = run(['powershell', '-NoProfile', '-Command', script], 'shortcuts', dest, env)
    if code != 0:
        emit('warning', id='warn.shortcut_failed', params={})


# ---- the setup -------------------------------------------------------------------------------------------------------

def install(rom, obb, dest, menu=False, shortcut=False, layout=None):
    layout = layout or Layout()
    dest = Path(dest).expanduser().resolve()
    emit('plan', steps=list(STEPS))
    step = None

    def start(name):
        nonlocal step
        step = name
        emit('step', id=name, state='started')

    try:
        start('check')
        need_rom = not layout.has_rom_data()
        rom_info = check_rom(rom) if (rom or need_rom) else None
        if need_rom and rom_info is None:
            raise Failure('err.need_rom')
        obb_info = check_obb(obb) if obb else None
        if dest == layout.root or dest in [layout.root / n for n in ('assets', 'addons', 'game', 'native', 'icon')]:
            raise Failure('err.bad_dest', dest=str(dest))
        work_need = 50
        if need_rom:
            work_need += rom_info['size'] // MB * (2 if rom_info['zip'] else 1)
        if obb_info and not layout.has_hd_sound():
            work_need += obb_info['size'] // MB
        dest_need = 40 + (rom_info['size'] // MB if rom_info else 300) + (obb_info['size'] // MB if obb_info else 0)
        for path, need in ((layout.root, work_need), (dest, dest_need)):
            free = free_mb(path)
            if free < need:
                raise Failure('err.no_space', path=str(path), need=need, free=free)
        emit('step', id='check', state='done')

        start('compile')
        compile_game(layout)
        emit('step', id='compile', state='done')

        start('rom')
        if not need_rom:
            emit('step', id='rom', state='skipped', reason='state.already')
        else:
            source, unzipped = Path(rom), None
            if rom_info['zip']:
                unzipped = Path(tempfile.mkdtemp(prefix='dqiv-rom-', dir=str(layout.work)))
                source = unzip_rom(rom, unzipped)
            try:
                pack_tool(layout, ['--rom', source, layout.assets], 'rom')
            finally:
                if unzipped:
                    shutil.rmtree(unzipped, ignore_errors=True)
            emit('step', id='rom', state='done')

        start('obb')
        if layout.has_hd_sound():
            emit('step', id='obb', state='skipped', reason='state.already')
        elif obb:
            pack_tool(layout, ['--obb', obb, layout.assets], 'obb')
            emit('step', id='obb', state='done')
        else:
            emit('warning', id='warn.no_obb', params={})
            emit('step', id='obb', state='skipped', reason='state.no_obb')

        start('pack')
        dest.mkdir(parents=True, exist_ok=True)
        exe = dest / layout.exe_name
        leftover = Path(str(exe) + '.packing')
        if leftover.exists():
            leftover.unlink()
        pack_tool(layout, [layout.game, layout.assets, layout.addons, exe], 'pack')
        if not WINDOWS:
            exe.chmod(exe.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        emit('step', id='pack', state='done')

        start('shortcuts')
        if WINDOWS:
            if shortcut:
                desktop_shortcut(layout, dest)
                emit('step', id='shortcuts', state='done')
            else:
                emit('step', id='shortcuts', state='skipped', reason='state.not_asked')
        else:
            desktop_entry(layout, dest, menu)
            emit('step', id='shortcuts', state='done')
        emit('end', result='ok', exe=str(exe))
        return 0
    except Failure as failure:
        emit('step', id=step, state='failed')
        emit('error', id=failure.id, params=failure.params)
    except Exception as error:   # an unexpected failure is still explained, with its text
        emit('step', id=step, state='failed')
        emit('error', id='err.unexpected', params={'detail': '{}: {}'.format(type(error).__name__, error)})
    emit('end', result='failed')
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python -m installer', description=__doc__.split('\n\n')[0])
    parser.add_argument('--rom', help='the European Dragon Quest IV ROM (.nds, or a .zip holding it)')
    parser.add_argument('--obb', help="the Android version's data file (.obb), optional: HD music and sounds")
    parser.add_argument('--dest', required=True, help='the folder the game is written into')
    parser.add_argument('--menu', action='store_true', help='Linux: add the game to the applications menu')
    parser.add_argument('--shortcut', action='store_true', help='Windows: put a shortcut on the desktop')
    args = parser.parse_args(argv)
    return install(args.rom, args.obb, args.dest, args.menu, args.shortcut)
