#!/usr/bin/env python3
"""Run Timendus' chip8-test-suite against src/c8core.py on desktop MicroPython.
usage: run_suite.py <path to chip8-test-suite> [micropython binary]
Screenshots go to $C8_OUT (default: a temporary folder, printed at the end)."""
import os
import subprocess
import sys
import tempfile
from PIL import Image

SUITE = sys.argv[1]
MPY = sys.argv[2] if len(sys.argv) > 2 else 'micropython'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('C8_OUT') or tempfile.mkdtemp(prefix='c8suite-')
os.makedirs(OUT, exist_ok=True)
NAMES = ['CHIP-8', 'S-CHIP', 'XO-CHIP']
IPF = [15, 30, 200]


def run(rom, pf, frames, poke='-', keys=(), tag=None):
    raw = os.path.join(OUT, 'fb.bin')
    subprocess.run([MPY, os.path.join(HERE, 'runrom.py'), os.path.join(SUITE, 'bin', rom), str(pf),
                    str(frames), str(IPF[pf]), raw, str(poke), *keys], check=True)
    d = open(raw, 'rb').read()
    w, h = d[0], d[1]
    im = Image.new('1', (w, h))
    im.putdata([1 if p else 0 for p in d[2:]])
    im.resize((768, 384), Image.NEAREST).save(os.path.join(OUT, (tag or rom) + '.png'))
    return im


def reference(name, w, h):
    im = Image.open(os.path.join(SUITE, 'pictures', name)).convert('RGB')
    cw, ch = im.width / w, im.height / h
    bg = max(im.getcolors(1 << 16))[1]
    out = Image.new('1', (w, h))
    for y in range(h):
        for x in range(w):
            p = im.getpixel((int((x + .5) * cw), int((y + .5) * ch)))
            out.putpixel((x, y), 1 if sum(abs(a - b) for a, b in zip(p, bg)) > 60 else 0)
    return out


def diff(a, b, left=0):
    return sum(1 for y in range(a.height) for x in range(left, a.width)
               if bool(a.getpixel((x, y))) != bool(b.getpixel((x, y))))


results = []


def check(label, got, ref, left=0):
    d = diff(got, reference(ref, *got.size), left)
    results.append((label, ref, d))


for pf in (0, 1, 2):
    for rom, ref in (('1-chip8-logo.ch8', 'chip-8-logo.png'), ('2-ibm-logo.ch8', 'ibm-logo.png'),
                     ('3-corax+.ch8', 'corax+.png'), ('4-flags.ch8', 'flags.png')):
        check(NAMES[pf] + ' ' + rom, run(rom, pf, 400, tag=rom + str(pf)), ref)
    check(NAMES[pf] + ' 5-quirks.ch8', run('5-quirks.ch8', pf, 900, poke=pf + 1, tag='quirks' + str(pf)), 'quirks.png',
          left=0 if pf == 0 else 57)  # other platforms: same ticks, different ON/OFF words

# keypad: Ex9E / ExA1 holding keys 1 and 6, then Fx0A press and release of key 5
for pf in (0, 1, 2):
    held = hex(1 << 1 | 1 << 6)[2:]
    check(NAMES[pf] + ' 6-keypad Ex9E', run('6-keypad.ch8', pf, 200, poke=1, keys=['60:' + held], tag='kdown%d' % pf),
          'keypad-down.png')
    check(NAMES[pf] + ' 6-keypad ExA1', run('6-keypad.ch8', pf, 200, poke=2, keys=['60:' + held], tag='kup%d' % pf),
          'keypad-up.png')
    check(NAMES[pf] + ' 6-keypad Fx0A', run('6-keypad.ch8', pf, 300, poke=3, keys=['60:20', '90:0'], tag='kget%d' % pf),
          'keypad-getkey.png')

# beep: manual mode, hold key B
run('7-beep.ch8', 0, 20, keys=['5:800'], tag='beep0')

for label, pf, poke, ref in (('S-CHIP lores (modern)', 1, 1, 'lores-scrolling.png'),
                             ('S-CHIP hires', 1, 3, 'hires-scrolling.png'),
                             ('XO-CHIP lores', 2, 4, 'lores-scrolling.png'),
                             ('XO-CHIP hires', 2, 5, 'hires-scrolling.png')):
    im = run('8-scrolling.ch8', pf, 400, poke=poke, tag='scroll%d' % poke)
    if pf == 1:
        check('8-scrolling ' + label, im, ref)
    else:   # XO adds a fourth (scroll up) box and has no reference picture
        print('8-scrolling %s: inspect %s/scroll%d.png (all four arrows boxed)' % (label, OUT, poke))

for label, ref, d in results:
    print('%-38s vs %-20s %s' % (label, ref, 'MATCH' if not d else '%d pixels differ' % d))
sys.exit(1 if any(d for _, _, d in results) else 0)
