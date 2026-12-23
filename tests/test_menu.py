# In-game menu checks. Runs inside the simulator, which has loaded c8app:
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_menu.py <outdir> [micropython]
# The tour (tests/sim/tour_menu.txt) checks what the menu looks like; this checks what it does.
import os
import sys

_UP, _DOWN, _LEFT, _RIGHT, _A, _B, _MENU = 1, 2, 4, 8, 16, 32, 256      # c8app's own are compiled away
sound = Sound()
FB = sys.modules['engine_draw']
buttons = []            # (from ms, to ms, mask), counted from the start of the game
seen = []               # (ms, keys, tickrate) of every frame the game ran
real_frame = core.frame


def pad():
    t = ticks_ms() - began
    m = 0
    for a, b, mask in buttons:
        if a <= t < b:
            m |= mask
    return m


def frame(keys, n):
    seen.append((ticks_ms() - began, keys, n))
    if seen[-1][0] > 12000:
        return 1                # the end of the test
    return real_frame(keys, n)


core.frame = frame


def keys(at, *masks):
    """Presses one button after another, 200 ms apart."""
    return [(at + 200 * i, at + 200 * i + 100, m) for i, m in enumerate(masks)]


def run(code, cfg, *when):
    """Plays a program with the given presses. Returns how long it was played, in ms."""
    global began
    core.MEM[0x200:0x200 + len(code)] = bytes(code)
    del seen[:]
    buttons[:] = [x for part in when for x in part]
    began = ticks_ms()
    play('test.ch8', (len(code), PLATFORMS.index('CHIP-8 Modern'), cfg), sound)
    return ticks_ms() - began


def rate():
    return seen[-1][2]


def gap():
    """The longest time the game stood still."""
    return max(b[0] - a[0] for a, b in zip(seen, seen[1:]))


LOOP = [0x12, 0x00]                                 # jumps to itself: draws nothing
POLL = [0x60, 0x3C, 0xF0, 0x15, 0x12, 0x04]         # sets the delay timer, then the same
FREE = [0x70, 0x01, 0x12, 0x00]                     # counts forever: never waits
files = sorted(os.listdir(ROMS))

# ---- pausing
assert run(LOOP, {}) > 12000 and gap() < 20 and rate() == 15
run(LOOP, {}, keys(1000, _MENU), keys(5000, _MENU))
assert 3990 < gap() < 4100, gap()
# holding MENU for long neither quits nor opens it again
assert run(LOOP, {}, [(1000, 4000, _MENU)], keys(5000, _MENU)) > 12000 and 3990 < gap() < 4100
# buttons held when the game goes on don't reach it until they are pressed again
run(LOOP, {}, keys(1000, _MENU, _MENU), [(1150, 3000, _B), (4000, 4500, _B)])
held = [t for t, k, _ in seen if k]
assert held and held[0] >= 4000 and held[-1] < 4500, held[:3]
# the sound stops, and goes on with the game
del sound.dma
calls = []


class Dma:
    on = False

    def active(self, v=None):
        if v is not None:
            self.on = v
            calls.append((ticks_ms() - began, v))
        return self.on

    def config(self, **kw):
        self.active(True)


sound.dma = Dma()
run([0x60, 0xFF, 0xF0, 0x18, 0x12, 0x04], {}, keys(1000, _MENU), keys(5000, _MENU))
assert [v for _, v in calls] == [True, False, True, False], calls
assert 990 < calls[1][0] < 1050 and 4990 < calls[2][0] < 5150, calls

# ---- Quit
assert run(LOOP, {}, keys(1000, _MENU, _UP, _A)) < 1600
assert run(LOOP, {}, keys(1000, _MENU, _DOWN, _DOWN, _DOWN, _DOWN, _A)) < 2200
# A does nothing on the other rows
for n in range(4):
    assert run(LOOP, {}, keys(1000, *(_MENU,) + (_DOWN,) * n + (_A, _MENU))) > 12000, n

# ---- tickrate
run(LOOP, {}, keys(1000, _MENU, _RIGHT, _RIGHT, _MENU))
assert rate() == 30
run(LOOP, {'tickrate': 1000}, keys(1000, _MENU, _LEFT, _MENU))
assert rate() == 700
run(LOOP, {}, keys(1000, _MENU), [(1200, 2200, _RIGHT)], keys(3000, _MENU))
assert rate() > 100, 'repeats while held'
run(LOOP, {})
assert rate() == 15, 'not remembered'

# ---- palette
CUSTOM = {'colors': {'background': '#123456'}}
run(LOOP, CUSTOM, keys(1000, _MENU, _MENU))
assert core.PAL[0] == rgb565(0x123456), 'dimming the picture leaves the colours alone'
run(LOOP, CUSTOM, keys(1000, _MENU, _DOWN, _RIGHT, _RIGHT, _MENU, _MENU))
assert list(core.PAL) == [rgb565(c) for c in PALETTES[1][1]] and gap() < 1100
run(LOOP, {}, keys(1000, _MENU, _DOWN, _LEFT, _MENU, _MENU))
assert core.PAL[1] == rgb565(PALETTES[5][1][1]), 'LEFT from the first goes around to the last'
# the bar only listens to LEFT, RIGHT and MENU
run(LOOP, {}, keys(1000, _MENU, _DOWN, _RIGHT, _DOWN, _A, _RIGHT, _MENU, _MENU))
assert core.PAL[0] == rgb565(PALETTES[2][1][0]), 'still on the palette'

# ---- performance counter
PERF = (_MENU, _DOWN, _DOWN, _RIGHT, _MENU)
assert _perf == 0
run(LOOP, {}, keys(1000, *PERF))
assert _perf == 1 and not any(RING), 'text only: no graph'
run(POLL, {}, keys(1000, *PERF))
assert _perf == 2, 'stays as set from the last game'
fps, cpu, idle = [[v for v in RING[i:i + 64]] for i in (0, 64, 128)]
assert set(fps) == {97} and all(97 <= v <= 126 for v in cpu + idle), (fps, cpu, idle)
run(FREE, {})
assert set(RING[:64]) == {97} and not RING[128 + 63], 'no IDLE line for a game that never waits'
run(LOOP, {}, keys(9000, *PERF))
assert _perf == 0, 'around to Off'
assert [row_of(v) for v in (0, 1, 50, 99, 100, 250)] == [126, 126, 111, 97, 97, 97]

# ---- the graph: every line drawn the same as with plain rectangles, wherever it starts
ring = bytearray((97 + (i * 7919 >> 3) % 30) if i % 11 else 0 for i in range(192))
for head in (0, 1, 40, 63):
    fill(0, 0, 128, 128, 0)
    graph(FB.back_fb_data(), ring, LINES, head)
    got = bytes(FB.back_fb_data())
    fill(0, 0, 128, 128, 0)
    for s in range(3):
        last = 0
        for i in range(64):
            y = ring[s * 64 + (head + i) % 64]
            if y:
                last = last or y
                fill(2 * i, min(last, y), 1, abs(last - y) + 1, LINES[s])
                fill(2 * i + 1, y, 1, 1, LINES[s])
            last = y
    assert got == bytes(FB.back_fb_data()), head
    assert not any(got[:96 * 256]), 'stays in the bottom border'

assert sorted(os.listdir(ROMS)) == files, 'nothing is saved'
print('menu checks passed')
