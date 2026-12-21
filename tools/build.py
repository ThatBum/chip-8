#!/usr/bin/env python3
"""Build dist/CHIP-8 (the folder to copy to the device) and the zips, then the web simulator copy
in simbuild/ (tools/simbuild.py), so the two never drift apart.

The program is precompiled to .mpy; main.py is a short source stub so the
launcher has something to run. Native code in .mpy files is tied to the firmware's format: Thumby Color
firmware (MicroPython 1.24 preview) loads .mpy 6.3 for armv7emsp.
Needs mpy-cross 1.24: pip install mpy-cross==1.24.0.post2"""
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, DIST = os.path.join(ROOT, 'src'), os.path.join(ROOT, 'dist')
APP = os.path.join(DIST, 'CHIP-8')
MODULES = ('c8app', 'c8core')
# Only for the Arcade listing, which strips both from downloads anyway. The stock launcher ignores them, and
# few other games ship a description, so they stay out of the device folder and CHIP-8.zip. The video is
# also left out of the source zip, where it would be most of the size.
ARCADE_ONLY = ('arcade_description.txt', 'arcade_title_video.mp4')


def main():
    sources = [os.path.join(SRC, m + '.py') for m in MODULES]
    # long viper/native functions are mis-assembled, so check before compiling
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools/vipercheck.py'), *sources], check=True,
                   stdout=subprocess.DEVNULL)
    # start from a clean dist/
    shutil.rmtree(APP, ignore_errors=True)
    for z in ('CHIP-8.zip', 'chip8-thumby-source.zip'):
        if os.path.exists(os.path.join(DIST, z)):
            os.remove(os.path.join(DIST, z))
    os.makedirs(APP)
    for name, path in zip(MODULES, sources):
        out = os.path.join(APP, name + '.mpy')
        # -O3 leaves out the line number tables (tracebacks then name the function but no line) and
        # asserts, which makes c8app.mpy about 7% smaller
        subprocess.run([sys.executable, '-m', 'mpy_cross', '-march=armv7emsp', '-O3', '-s', name + '.py',
                        '-o', out, path], check=True)
        header = open(out, 'rb').read(3)
        assert header == b'M\x06\x1f', 'wrong .mpy format %r: need 6.3 for armv7emsp' % header
    for name in sorted(os.listdir(SRC)):
        if name[:-3] not in MODULES and name not in ARCADE_ONLY and os.path.isfile(os.path.join(SRC, name)):
            shutil.copy(os.path.join(SRC, name), APP)
    shutil.copytree(os.path.join(SRC, 'roms'), os.path.join(APP, 'roms'))   # the sample games
    shutil.copy(os.path.join(ROOT, 'license.txt'), APP)      # the licence travels with every copy
    for name in sorted(os.listdir(APP)):
        if name != 'roms':
            print('%-24s %6d bytes' % (name, os.path.getsize(os.path.join(APP, name))))
    pack('CHIP-8.zip', APP, 'CHIP-8')
    src = os.path.join(DIST, 'chip8-thumby-source.zip')
    with zipfile.ZipFile(src, 'w', zipfile.ZIP_DEFLATED) as z:
        for top in ('src', 'tests', 'tools'):
            for d, subs, files in os.walk(os.path.join(ROOT, top)):
                subs[:] = [x for x in subs if x not in ('out', '__pycache__')]
                for f in sorted(files):
                    if f == 'arcade_title_video.mp4':
                        continue
                    path = os.path.join(d, f)
                    z.write(path, os.path.join('chip8-thumby', os.path.relpath(path, ROOT)))
        for top_file in ('readme.md', 'check.sh', 'license.txt'):
            z.write(os.path.join(ROOT, top_file), 'chip8-thumby/' + top_file)
    print('-- simulator copy: simbuild/')
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import simbuild
    simbuild.main()


def pack(zip_name, folder, prefix):
    with zipfile.ZipFile(os.path.join(DIST, zip_name), 'w', zipfile.ZIP_DEFLATED) as z:
        for d, subs, files in os.walk(folder):
            rel = os.path.normpath(os.path.join(prefix, os.path.relpath(d, folder)))
            z.write(d, rel)        # keep empty folders (roms/)
            for f in sorted(files):
                z.write(os.path.join(d, f), os.path.join(rel, f))


if __name__ == '__main__':
    main()
