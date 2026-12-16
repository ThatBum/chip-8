#!/usr/bin/env python3
"""Drive the whole app in the simulator and turn screen captures into PNGs.
usage: run_sim.py <engine repo> <install dir> <script> <outdir> [micropython]"""
import os
import re
import subprocess
import sys
from PIL import Image

engine, home, script, out = sys.argv[1:5]
mpy = sys.argv[5] if len(sys.argv) > 5 else 'micropython'
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(out, exist_ok=True)

# the engine's built-in font, pulled out of its C source
src = open(os.path.join(engine, 'src/resources/engine_font_resource.c')).read()
data = re.search(r'font_texture_data = \{.*?\(uint8_t\[\]\)\{(.*?)\}', src, re.S).group(1)
font = os.path.join(out, 'font.bin')
open(font, 'wb').write(bytes(int(v) for v in data.split(',') if v.strip()))

# every run starts without a favorites list
fav = os.path.join(home, 'c8app.sav')
if os.path.exists(fav):
    os.remove(fav)

for f in os.listdir(out):
    if f.endswith(('.raw', '.png')):
        os.remove(os.path.join(out, f))
res = subprocess.run([mpy, '-X', 'heapsize=' + os.environ.get('C8_HEAP', '4M'), os.path.join(here, 'sim/sim.py'),
                      os.path.abspath(home), os.path.abspath(script), os.path.abspath(out), font])
print(open(os.path.join(out, 'log.txt')).read())
for f in sorted(os.listdir(out)):
    if f.endswith('.raw'):
        d = open(os.path.join(out, f), 'rb').read()
        im = Image.new('RGB', (128, 128))
        px = []
        for i in range(0, 32768, 2):
            v = d[i] | d[i + 1] << 8
            px.append(((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31))
        im.putdata(px)
        im.resize((384, 384), Image.NEAREST).save(os.path.join(out, f[:-4] + '.png'))
sys.exit(res.returncode)
