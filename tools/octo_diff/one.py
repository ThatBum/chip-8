import sys
import json
import binascii
sys.path.insert(0, sys.argv[1])
name = sys.argv[2]
pf = int(sys.argv[3])
q = int(sys.argv[4]) if len(sys.argv) > 4 else -1     # quirk flags (c8core Q_*); -1 = the platform's own
import c8core as core
archive, work = '/tmp/work/chip8Archive', '/tmp/work/cfg'
p = json.loads(open(archive + '/programs.json').read())[name]
scripts = [[int(v) for v in open('%s/script%d.txt' % (work, s)).read().split('\n')] for s in range(4)]
ref = json.loads(open('%s/ref/%s.json' % (work, name)).read())
rom = open('%s/roms/%s.ch8' % (archive, name), 'rb').read()
rate = int(p.get('options', {}).get('tickrate', 20))
same = total = 0
first = None
for s in range(4):
    core.reset(pf, rom, 1234, q)
    for f, want in enumerate(ref[s]):
        sig = core.frame(scripts[s][f], rate)
        ok = binascii.crc32(core.FB[:core.R[5] * core.R[6]]) & 0xFFFFFFFF == want
        same += ok
        if not ok and first is None:
            first = (s, f)
        if sig & 1:
            break
    total += len(ref[s])
print(name, 'mode', pf, '%d/%d' % (same, total), 'first mismatch (script,frame)', first)
