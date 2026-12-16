#!/usr/bin/env python3
"""The simulator's plain Python core (made by tools/simbuild.py) against the device core, both on
desktop MicroPython: every ROM on all three instruction sets with the platform's quirks, all quirks off
and all on (and a different font for each), 300 frames with a fixed key script, comparing the
framebuffer, registers, V, the call stack and memory after each; then blit() in both resolutions.
usage: test_portable.py <micropython> <rom or @listfile> ...   (no ROMs: the sample games in src/roms)"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import simbuild  # noqa: E402

SCRIPT = r'''
import sys
sys.path.insert(0, %(dir)r)
import c8core as dev
import c8core_portable as web
def _sum(b):
    h = 2166136261
    for x in b:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h
def state(core):
    w, h = core.R[5], core.R[6]
    return (w, h, _sum(core.FB[:w * h]), _sum(core.MEM), list(core.R), bytes(core.V), list(core.STK))
def case(core, rom, pf, quirks, frames, ipf):
    for i in range(len(core.STK)):     # reset() clears the call stack only from 2026-12-16 on;
        core.STK[i] = 0                # this keeps older builds comparable
    core.reset(pf, rom, 1234, -1 if quirks is None else quirks, 0 if quirks is None else 1 if quirks == 0 else 3)
    keys = 0
    for f in range(frames):
        if f %% 20 == 0:
            keys = (f * 2654435761 >> 7) & 0xFFFF if f %% 60 else 0
        core.frame(keys, ipf)
    return state(core)
bad = 0
n = 0
for path in open(%(list)r).read().split('\n'):
    if not path:
        continue
    rom = open(path, 'rb').read()
    if len(rom) > 65024:
        continue
    for pf in (0, 1, 2):
        for q in (None, 0, 0x7F):
            n += 1
            try:
                a = case(dev, rom, pf, q, 300, (15, 30, 200)[pf])
                b = case(web, rom, pf, q, 300, (15, 30, 200)[pf])
            except Exception as e:
                a, b = 'error', repr(e)
            if a != b:
                bad += 1
                print('differs:', path, 'pf', pf, 'quirks', q,
                      '\n  device  ', str(a)[:160], '\n  portable', str(b)[:160])
# blit: random pictures and colours, both resolutions, quiet and buzzing
seed = 99
def rnd():
    global seed
    seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    return seed >> 8
for trial in range(12):
    for core in (dev, web):
        seed = 99 + trial
        for i in range(8192):
            core.FB[i] = rnd() & 3
        for i in range(6):
            core.PAL[i] = rnd() & 0xFFFF
        core.R[5], core.R[6] = (64, 32) if trial & 1 else (128, 64)
        core.R[4], core.R[17] = (5, 1) if trial & 2 else (0, 0)
    da, db = bytearray(32768), bytearray(32768)
    dev.blit(da)
    web.blit(db)
    n += 1
    if da != db:
        bad += 1
        print('blit differs, trial', trial)
print('%%d of %%d portable core checks identical' %% (n - bad, n))
if not bad:
    print('portable core checks passed')
'''


def main():
    mpy, roms = sys.argv[1], []
    for a in sys.argv[2:]:
        roms += open(a[1:]).read().splitlines() if a.startswith('@') else [a]
    if not roms:
        d = os.path.join(ROOT, 'src', 'roms')
        roms = [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith('.ch8')]
    with tempfile.TemporaryDirectory() as t:
        src = open(os.path.join(ROOT, 'src', 'c8core.py')).read()
        open(os.path.join(t, 'c8core.py'), 'w').write(src)
        open(os.path.join(t, 'c8core_portable.py'), 'w').write(simbuild.portable_core(src))
        open(os.path.join(t, 'roms.txt'), 'w').write('\n'.join(roms) + '\n')
        open(os.path.join(t, 'run.py'), 'w').write(SCRIPT % {'dir': t, 'list': os.path.join(t, 'roms.txt')})
        r = subprocess.run([mpy, '-X', 'heapsize=8M', os.path.join(t, 'run.py')])
    sys.exit(r.returncode)


if __name__ == '__main__':
    main()
