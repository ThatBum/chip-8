import sys
import json
import binascii
sys.path.insert(0, sys.argv[1])
import c8core as core
archive, work = '/tmp/work/chip8Archive', '/tmp/work/cfg'
programs = json.loads(open(archive + '/programs.json').read())
mode = json.loads(open(work + '/mode.json').read())
scripts = [[int(v) for v in open('%s/script%d.txt' % (work, s)).read().split('\n')] for s in range(4)]
bad = []
for name, p in programs.items():
    ref = json.loads(open('%s/ref/%s.json' % (work, name)).read())
    rom = open('%s/roms/%s.ch8' % (archive, name), 'rb').read()
    rate = int(p.get('options', {}).get('tickrate', 20))
    same = total = 0
    for s in range(4):
        core.reset(mode[name], rom, 1234)
        for f, want in enumerate(ref[s]):
            sig = core.frame(scripts[s][f], rate)
            same += binascii.crc32(core.FB[:core.R[5] * core.R[6]]) & 0xFFFFFFFF == want
            if sig & 1:
                break
        total += len(ref[s])
    if same != total:
        bad.append((name, same, total))
print(sys.argv[1].split('/')[-1], 'inexact:', bad)
