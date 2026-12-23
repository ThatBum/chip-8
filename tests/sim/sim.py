# Desktop stand-in for the Thumby Color: runs the unmodified app logic under
# MicroPython with a virtual clock, scripted buttons and screen captures.
# usage: micropython sim.py <install dir> <script file> <output dir> <font.bin>
# A script ending in .py is a test: it runs with c8app's globals instead of main().
import gc
import os
import sys
from array import array
import framebuf

home, script_path, out, font_path = sys.argv[1:5]


class Mod:
    def __init__(self, name):
        self.__name__ = name


SIO = array('i', [0, -1])
PINS = {'up': 1, 'down': 3, 'left': 0, 'right': 2, 'a': 21, 'b': 25, 'l': 6, 'r': 22, 'menu': 26}
script = []
for line in ([] if script_path.endswith('.py') else open(script_path)):
    p = line.split()
    if p and p[0][0] != '#':
        script.append((int(p[0]), p[1], p[2:]))
now = 0
log = open(out + '/log.txt', 'w')


def note(*a):
    log.write(' '.join(str(x) for x in (now // 1000,) + a) + '\n')
    log.flush()


def advance(us):
    global now
    now += us
    while script and script[0][0] * 1000 <= now:
        _, cmd, args = script.pop(0)
        if cmd == 'hold':
            m = -1
            for b in args:
                m &= ~(1 << PINS[b])
            SIO[1] = m
        elif cmd == 'shot':
            with open(out + '/' + args[0] + '.raw', 'wb') as f:
                f.write(front[0])
        elif cmd == 'end':
            note('script ended')
            raise SystemExit


indicator = [0, 0]      # game frames seen with the sound timer off / on


def game_sleep(us):
    # only the game loop sleeps in microseconds: the screen must always show the
    # letterbox color that matches the sound timer
    core = sys.modules['c8core']
    on = core.buzzing()         # what the bars should show
    c = core.PAL[5] if on else core.PAL[4]
    # The performance counter draws over the bars: its text in rows 0-28 and its graph in rows 96-127
    perf = g['_perf']
    rows = tuple(range(29 if perf else 0, 32)) + (() if perf == 2 else tuple(range(96, 128)))
    bar = bytes((c & 255, c >> 8)) * 128
    for y in rows:
        assert front[0][y * 256:y * 256 + 256] == bar, 'letterbox out of step with ST (row %d)' % y
    indicator[on] += 1
    advance(us)


t = Mod('time')
t.sleep_ms = lambda ms: advance(ms * 1000)
t.sleep_us = lambda us: game_sleep(us)
t.ticks_ms = lambda: now // 1000
t.ticks_us = lambda: now
t.ticks_add = lambda a, b: a + b
t.ticks_diff = lambda a, b: a - b
sys.modules['time'] = t

# two swapping screen buffers, pre-filled with junk like real RAM could be
bufs = [bytearray(b'\xaa' * 32768), bytearray(b'\x55' * 32768)]
back = [0]
front = [bytes(32768)]
font = open(font_path, 'rb').read()
WIDTHS = [4 if chr(32 + i) in ',.1:I[]il' else 6 if chr(32 + i) in '-/2;KZ^jm' else 5 for i in range(94)]
OFFS = [sum(WIDTHS[:i]) for i in range(94)]


def text(fnt, s, color, x, y, ls, lines, alpha):
    fb = bufs[back[0]]
    cx = int(x)
    for ch in s:
        i = ord(ch) - 32
        assert 0 <= i < 94, 'unprintable %r' % ch
        for gy in range(7):
            for gx in range(WIDTHS[i]):
                px, py = cx + gx, int(y) + gy
                o = (gy * 480 + OFFS[i] + gx) * 2
                if 0 <= px < 128 and 0 <= py < 128 and (font[o] or font[o + 1]):
                    d = (py * 128 + px) * 2
                    fb[d] = color & 255
                    fb[d + 1] = color >> 8
        cx += WIDTHS[i]


def update():
    front[0] = bytes(bufs[back[0]])
    back[0] ^= 1


d = Mod('engine_draw')
d.back_fb_data = lambda: bufs[back[0]]
d.back_fb = lambda: framebuf.FrameBuffer(bufs[back[0]], 128, 128, framebuf.RGB565)
d.text = text
d.update = update
sys.modules['engine_draw'] = d


def reset():
    note('engine.reset')
    raise SystemExit


e = Mod('engine')
e.freq = lambda hz: note('freq', hz)
e.setting_volume = lambda: 1.0
e.reset = reset
sys.modules['engine'] = e
sys.modules['engine_main'] = Mod('engine_main')


def rumble(intensity):
    assert 0 <= intensity <= 1
    io.calls.append((now, intensity))
    note('rumble', intensity)


io = Mod('engine_io')
io.calls = []           # (time in us, intensity) of every call, for tests/test_vibration.py
io.rumble = rumble
sys.modules['engine_io'] = io


class Mem32(dict):
    def __setitem__(self, k, v):
        if k == 0x50000440:
            rate = 250000000 * (v >> 16) / (v & 0xFFFF)
            note('dma timer: x=%d y=%d -> %.1f samples/s' % (v >> 16, v & 0xFFFF, rate))


m = Mod('machine')
m.mem32 = Mem32()
sys.modules['machine'] = m


class DMA:
    def __init__(self):
        self.busy = False

    def __str__(self):
        return 'DMA(5)'

    def pack_ctrl(self, **kw):
        return kw

    def config(self, read, write, count, ctrl, trigger):
        assert read % 2048 == 0 and write == 0x400A8048 and ctrl['ring_size'] == 11 and ctrl['chain_to'] == 5
        self.busy = True
        import uctypes
        words = array('H', uctypes.bytearray_at(read, 2048))
        note('dma start, levels', min(words), max(words), 'high samples', sum(1 for w in words if w > 256))

    def active(self, v=None):
        if v is None:
            return self.busy
        if self.busy and not v:
            note('dma stop')
        self.busy = bool(v)

    def close(self):
        note('dma close')


r = Mod('rp2')
r.DMA = DMA
sys.modules['rp2'] = r

src = open(home + '/c8app.py').read()
assert 'ptr32(0xD0000000)' in src
# Compiled ahead, so that neither the source text nor the parser's leftovers sit in the heap of a test on a
# small one (C8_HEAP): the device loads a compiled .mpy
code = compile(src.replace('ptr32(0xD0000000)', 'ptr32(SIO)'), 'c8app.py', 'exec')
del src
gc.collect()
# The launcher runs the game with its folder as the working directory and '' on
# sys.path, so c8app sees a bare __file__ and finds c8core and roms/ by relative path.
os.chdir(home)
sys.path.insert(0, '')
g = {'SIO': SIO, '__file__': 'c8app.py', '__name__': 'c8test'}     # c8test: importing doesn't start main()
try:
    exec(code, g)
    if script_path.endswith('.py'):
        exec(open(script_path).read(), g)
    else:
        g['main']()
except SystemExit:
    pass
note('game frames: quiet %d, buzz %d' % tuple(indicator))
