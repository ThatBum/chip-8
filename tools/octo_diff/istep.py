import sys
import json
import binascii
sys.path.insert(0, __file__.rsplit('/', 1)[0] + '/../../src')    # this checkout's core
import c8core as core
name, pf, fr = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rate = int(json.loads(open('/tmp/work/chip8Archive/programs.json').read())[name]['options']['tickrate'])
keys = [int(v) for v in open('script0.txt').read().split('\n')]
core.reset(pf, open('/tmp/work/chip8Archive/roms/%s.ch8' % name, 'rb').read(), 1234)
R = core.R
for f in range(fr):
    core.frame(keys[f], rate)
R[9] = keys[fr]
if R[3]:
    R[3] -= 1
out = open('steps_ours.txt', 'w')
for z in range(rate):
    pc = R[0]
    op = core.MEM[pc] << 8 | core.MEM[pc + 1]
    n = R[5] * R[6]
    out.write('%x %04x %d %d %d\n' % (pc, op, R[1], R[7], binascii.crc32(core.FB[:n]) & 0xFFFFFFFF))
    if core.run(1):
        break
