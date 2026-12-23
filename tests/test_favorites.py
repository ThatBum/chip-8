# Favorites list: order, saving, loading and pruning. Runs inside the simulator, which has loaded c8app:
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_favorites.py <outdir> [micropython]
import json
import os

ROMS = './favtest'              # the module-level names the app functions look up
FAVFILE = './favtest.sav'


def exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def wipe():
    if exists(ROMS):
        for f in os.listdir(ROMS):
            os.remove(ROMS + '/' + f)
        os.rmdir(ROMS)
    if exists(FAVFILE):
        os.remove(FAVFILE)


def make(name, title, size=2):
    with open(ROMS + '/' + name, 'wb') as f:
        f.write(b'\x00\xe0' * (size // 2))
    if title:
        with open(ROMS + '/' + name + '.json', 'w') as f:
            f.write(json.dumps({'title': title}))


def titles(games):
    return [g[1] for g in games]


def saved():
    return open(FAVFILE).read().split('\n') if exists(FAVFILE) else None


wipe()
os.mkdir(ROMS)
make('z.ch8', 'Zebra')
make('a.ch8', 'apple')
make('m.ch8', 'Mango')
make('b.ch8', 'banana')

# no list yet: plain alphabetical, no file written just for looking
games = scan()
assert titles(games) == ['apple', 'banana', 'Mango', 'Zebra'], titles(games)
assert FAVS == set() and saved() is None

# favorites go to the top, each group alphabetical, and the list is saved
assert toggle_fav('z.ch8') and toggle_fav('b.ch8')
games.sort(key=order)
assert titles(games) == ['banana', 'Zebra', 'apple', 'Mango'], titles(games)
assert sorted(x for x in saved() if x) == ['b.ch8', 'z.ch8'], saved()
assert resort(games, 'm.ch8') == 3                              # the index of the game, after sorting

# un-favoriting puts it back among the others
assert toggle_fav('z.ch8') is False
games.sort(key=order)
assert titles(games) == ['banana', 'apple', 'Mango', 'Zebra'], titles(games)

# a fresh start reads the same list
games = scan()
assert FAVS == {'b.ch8'} and titles(games) == ['banana', 'apple', 'Mango', 'Zebra']

# missing and invalid ROMs are dropped from the list, and the file is rewritten without them
make('empty.ch8', 'Empty', 0)                                   # exists, but has no program
with open(FAVFILE, 'w') as f:
    f.write('b.ch8\ngone.ch8\nempty.ch8\nm.ch8\n')
games = scan()
assert FAVS == {'b.ch8', 'm.ch8'}, FAVS
assert sorted(x for x in saved() if x) == ['b.ch8', 'm.ch8'], saved()
assert titles(games)[:2] == ['banana', 'Mango']

# an invalid ROM cannot be added either
assert rom_ok('b.ch8') and not rom_ok('empty.ch8') and not rom_ok('gone.ch8')
assert not toggle_fav('empty.ch8') and 'empty.ch8' not in FAVS

# damaged list file: ignored, not a crash
with open(FAVFILE, 'wb') as f:
    f.write(b'\xff\xfe\x00junk\r\nb.ch8\r\n\r\n')
games = scan()
assert FAVS == {'b.ch8'}, FAVS

wipe()

# the three legend texts never run into each other
drawn = []
text = lambda s, x, y, c: drawn.append((s, x))
for left, right in (('A:Select', 'MENU:Quit'), ('A:Play', 'MENU:Back')):
    for mid in ('B:Fav', 'B:Unfav'):
        del drawn[:]
        frame_ui('', 0, left, right, 0, 1, 1, mid)
        a, b, c = [d for d in drawn if d[0]]
        assert (a[0], b[0], c[0]) == (left, mid, right), drawn
        assert a[1] + width(left) + 3 <= b[1] and b[1] + width(mid) + 3 <= c[1], drawn
print('favorites checks passed')
