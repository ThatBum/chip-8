#!/usr/bin/env python3
"""Runs the same core cases on desktop MicroPython (c8core.py) and on emulated ARM (the real c8core.mpy)
and compares the results: framebuffer, registers and memory after each case.
usage: compare_core.py <micropython> <src dir> <c8core.mpy> <firmware.elf> [firmware.elf ...] -- <rom or @listfile> ...
Each ROM runs on all three instruction sets with the platform's quirks, all quirks off and all on
(and a different font for each), with a fixed key script."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board  # noqa: E402

CASE = r'''
import c8core as core
def _sum(b):
    h = 2166136261
    for x in b:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h
def case(rom, pf, quirks, frames, ipf):
    for i in range(len(core.STK)):     # reset() leaves the call stack's old entries; a game that
        core.STK[i] = 0                # underflows it would read the previous run's
    core.reset(pf, rom, 1234, -1 if quirks is None else quirks, 0 if quirks is None else 1 if quirks == 0 else 3)
    keys = 0
    for f in range(frames):
        if f % 20 == 0:
            keys = (f * 2654435761 >> 7) & 0xFFFF if f % 60 else 0
        core.frame(keys, ipf)
    w, h = core.R[5], core.R[6]
    print('RESULT', w, h, _sum(core.FB[:w * h]), _sum(core.MEM), list(core.R))
'''


def cases(roms):
    for path in roms:
        rom = open(path, 'rb').read()
        if len(rom) > 65024:
            continue
        for pf in (0, 1, 2):
            for q in (None, 0, 0x7F):
                yield os.path.basename(path), rom, pf, q, 300, (15, 30, 200)[pf]


def run_desktop(mpy, src, todo):
    out = []
    with tempfile.TemporaryDirectory() as t:
        for name, rom, pf, q, frames, ipf in todo:
            open(t + '/rom', 'wb').write(rom)
            code = 'import sys\nsys.path.insert(0, %r)\n' % src + CASE + 'case(open(%r, "rb").read(), %d, %r, %d, %d)\n' % (
                t + '/rom', pf, q, frames, ipf)
            open(t + '/c.py', 'w').write(code)
            r = subprocess.run([mpy, '-X', 'heapsize=4M', t + '/c.py'], capture_output=True, text=True)
            out.append(r.stdout.strip().splitlines()[-1] if r.returncode == 0 else 'ERROR ' + r.stderr.strip()[-200:])
    return out


def run_arm(elf, mpy_file, todo):
    out = []
    with board.Board(elf) as b:
        b.put('/app/c8core.mpy', open(mpy_file, 'rb').read())
        b.run("import sys, os\nos.chdir('/app')\nsys.path.insert(0, '')\n" + CASE)
        for name, rom, pf, q, frames, ipf in todo:
            b.put('/app/rom', rom)
            o, e = b.exec('case(open("rom", "rb").read(), %d, %r, %d, %d)' % (pf, q, frames, ipf))
            out.append(o.strip().splitlines()[-1] if not e else 'ERROR ' + e.strip()[-200:])
            b.run('import gc\ngc.collect()')
    return out


def main():
    i = sys.argv.index('--')
    mpy, src, mpy_file, elfs, roms = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:i], []
    for a in sys.argv[i + 1:]:          # @file: one ROM path per line
        roms += open(a[1:]).read().splitlines() if a.startswith('@') else [a]
    todo = list(cases(roms))
    ref = run_desktop(mpy, src, todo)
    bad = 0
    for elf in elfs:
        got = run_arm(elf, mpy_file, todo)
        diff = [(t[:4], a, b) for t, a, b in zip(todo, ref, got) if a != b or a.startswith('ERROR')]
        bad += len(diff)
        print('%s: %d of %d cases identical to desktop' % (elf, len(todo) - len(diff), len(todo)))
        for (name, _, pf, q), a, b in diff[:40]:
            print('  differs:', name, 'pf', pf, 'quirks', q, '\n    desktop', a[:150], '\n    arm    ', b[:150])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
