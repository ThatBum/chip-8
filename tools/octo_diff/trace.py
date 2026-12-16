# usage: micropython trace.py <src> <archive> <work> <name> <platform>
import sys
import json
import binascii
sys.path.insert(0, sys.argv[1])
import c8core as core
archive, work, name, pf = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
p = json.loads(open(archive + '/programs.json').read())[name]
keys = [int(v) for v in open(work + '/script0.txt').read().split('\n')]
core.reset(pf, open('%s/roms/%s.ch8' % (archive, name), 'rb').read(), 1234)
R = core.R
with open(work + '/trace_ours.txt', 'w') as out:
    for f, k in enumerate(keys):
        sig = core.frame(k, int(p.get('options', {}).get('tickrate', 20)))
        out.write('%d %d %d %d %s %d %d\n' % (f, R[0], R[1], R[3], binascii.hexlify(core.V).decode(),
                  binascii.crc32(core.FB[:R[5] * R[6]]) & 0xFFFFFFFF, 1 if R[10] else 0))
        if sig & 1:
            break
