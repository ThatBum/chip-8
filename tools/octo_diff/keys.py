# deterministic input scripts shared by both emulators: one 16-bit key mask per frame
import random
import sys
order = [5, 7, 8, 9, 6, 4, 5, 7, 8, 9, 6, 1, 2, 3, 12, 13, 14, 15, 0, 10, 11]
for s in range(4):
    rng = random.Random(100 + s)
    out = []
    while len(out) < 1800:
        k = 1 << (order[rng.randrange(len(order))] if s else order[len(out) // 24 % len(order)])
        out += [k] * rng.randint(3, 20) + [0] * rng.randint(2, 20)
    open('%s/script%d.txt' % (sys.argv[1], s), 'w').write('\n'.join(map(str, out[:1800])))
