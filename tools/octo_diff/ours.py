# usage: micropython ours.py <src dir> <archive dir> <work dir>
# Same ROMs and inputs through c8core in each of its three modes.
import sys
import json
import binascii
sys.path.insert(0, sys.argv[1])
import c8core as core
archive, work = sys.argv[2], sys.argv[3]
programs = json.loads(open(archive + '/programs.json').read())
scripts = [[int(v) for v in open('%s/script%d.txt' % (work, s)).read().split('\n')] for s in range(4)]
result = {}
for name, p in programs.items():
    ref = json.loads(open('%s/ref/%s.json' % (work, name)).read())
    rom = open('%s/roms/%s.ch8' % (archive, name), 'rb').read()
    rate = int(p.get('options', {}).get('tickrate', 20))
    row = []
    for pf in (0, 1, 2):
        same = total = 0
        first = None
        for s in range(4):
            core.reset(pf, rom, 1234)
            for f, want in enumerate(ref[s]):
                sig = core.frame(scripts[s][f], rate)
                ok = binascii.crc32(core.FB[:core.R[5] * core.R[6]]) & 0xFFFFFFFF == want
                same += ok
                if not ok and first is None:
                    first = (s, f)
                if sig & 1:
                    break
            total += len(ref[s])
        row.append((same, total, first))
    result[name] = row
    print(name, ' '.join('%d/%d' % (a, b) for a, b, _ in row))
open(work + '/ours.json', 'w').write(json.dumps(result))
