# usage: micropython stours.py <src> <archive> <work> <threshold>
# Per frame: is "ST > threshold" at the end of our frame, in the mode chosen for the game?
import sys
import json
sys.path.insert(0, sys.argv[1])
import c8core as core
archive, work, thr = sys.argv[2], sys.argv[3], int(sys.argv[4])
P = json.loads(open(archive + '/programs.json').read())
mode = json.loads(open(work + '/mode.json').read())
scripts = [[int(v) for v in open('%s/script%d.txt' % (work, s)).read().split('\n')] for s in range(4)]
out = open(work + '/st_ours_%d.txt' % thr, 'w')
for name in P:
    rom = open('%s/roms/%s.ch8' % (archive, name), 'rb').read()
    rate = int(P[name].get('options', {}).get('tickrate') or 20)
    runs = []
    for s in range(4):
        core.reset(mode[name], rom, 1234)
        seq = ''
        for f in range(len(scripts[s])):
            sig = core.frame(scripts[s][f], rate)
            seq += '1' if core.R[4] > thr else '0'
            if sig & 1:
                break
        runs.append(seq)
    out.write(name + ' ' + ' '.join(runs) + '\n')
out.close()
