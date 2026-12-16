import json
import sys
o = json.load(open('/tmp/work/cfg/st_octo.json'))
u = {l.split()[0]: l.split()[1:] for l in open('/tmp/work/cfg/st_ours_%s.txt' % sys.argv[1]).read().split('\n') if l}
tot = bad = lit = 0
badgames = {}
for k in o:
    for a, b in zip(o[k], u[k]):
        n = min(len(a), len(b))
        tot += n
        lit += a[:n].count('1')
        d = sum(1 for i in range(n) if a[i] != b[i])
        bad += d
        if d:
            badgames[k] = badgames.get(k, 0) + d
print('threshold', sys.argv[1], ': %d frames compared, %d frames where Octo shows the buzz colour, '
      '%d differ in %d games'
      % (tot, lit, bad, len(badgames)))
print(sorted(badgames.items(), key=lambda x: -x[1])[:8])
