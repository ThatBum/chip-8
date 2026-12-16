# usage: micropython runrom.py rom platform frames ipf out [poke1ff] [frame:keys ...]
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] + '/../src' if '/' in __file__ else '../src')
import c8core as core
rom = open(sys.argv[1], 'rb').read()
pf = core.detect(rom) if sys.argv[2] == 'auto' else int(sys.argv[2])
frames, ipf, out = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
core.reset(pf, rom, 1234)
events = {}
if len(sys.argv) > 6 and sys.argv[6] != '-':
    core.MEM[0x1FF] = int(sys.argv[6])
for a in sys.argv[7:]:
    f, k = a.split(':')
    events[int(f)] = int(k, 16)
keys = 0
for f in range(frames):
    keys = events.get(f, keys)
    core.frame(keys, ipf)
w, h = core.R[5], core.R[6]
with open(out, 'wb') as fp:
    fp.write(bytes([w, h]))
    fp.write(core.FB[:w * h])
