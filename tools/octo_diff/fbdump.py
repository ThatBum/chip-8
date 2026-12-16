import sys
import json
sys.path.insert(0, __file__.rsplit('/', 1)[0] + '/../../src')    # this checkout's core
import c8core as core
name, pf, frame = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rate = int(json.loads(open('/tmp/work/chip8Archive/programs.json').read())[name]['options']['tickrate'])
keys = [int(v) for v in open('script0.txt').read().split('\n')]
core.reset(pf, open('/tmp/work/chip8Archive/roms/%s.ch8' % name, 'rb').read(), 1234)
for f in range(frame + 1):
    core.frame(keys[f], rate)
open('fb_ours.bin', 'wb').write(bytes([core.R[5]]) + core.FB[:core.R[5] * core.R[6]])
open('mem_ours.bin', 'wb').write(core.MEM)
