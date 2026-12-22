# CHIP-8 / S-CHIP / XO-CHIP interpreter for the Thumby Color: menus, config
# files, audio and the game loop. Compiled to c8app.mpy; main.py only imports it, which starts the program
# (see the end of this file).
import engine_main     # noqa: F401  (imported only for its side effect: it boots the Tiny Game Engine)
import engine
import engine_draw
import engine_io
import gc
import json
import os
import micropython
from micropython import const
from array import array
from machine import mem32
from time import sleep_ms, sleep_us, ticks_add, ticks_diff, ticks_ms, ticks_us
import rp2
import uctypes

engine.freq(250000000)


# The launcher runs from this folder (working directory and sys.path), so a bare
# __file__ like 'c8app.mpy' means the current directory.
HOME = __file__[:__file__.rfind('/')] if '/' in __file__ else '.'
ROMS = HOME + '/roms'
gc.collect()
import c8core as core

# ---------------------------------------------------------------- buttons
_UP = const(1)
_DOWN = const(2)
_LEFT = const(4)
_RIGHT = const(8)
_A = const(16)
_B = const(32)
_L = const(64)
_R = const(128)
_MENU = const(256)
_NAMES = ('up', 'down', 'left', 'right', 'a', 'b', 'l', 'r')
_PINS = b'\x01\x03\x00\x02\x15\x19\x06\x16\x1a'   # GPIO for the above + MENU
_prev = 0
_repeat = 0


@micropython.viper
def pad() -> int:
    sio = ptr32(0xD0000000)
    pins = ptr8(_PINS)
    gpio = sio[1]               # GPIO_IN, buttons pull low
    m = 0
    i = 0
    while i < 9:
        if not gpio & (1 << pins[i]):
            m |= 1 << i
        i += 1
    return m


@micropython.viper
def keys_for(b: int, table) -> int:
    t = ptr16(table)
    k = 0
    i = 0
    while i < 8:
        if b & (1 << i):
            k |= t[i]
        i += 1
    return k


def sync():
    global _prev
    _prev = pad()


def pressed():
    """Newly pressed buttons, with auto-repeat on the d-pad."""
    global _prev, _repeat
    b = pad()
    new = b & ~_prev
    now = ticks_ms()
    if new & 15:
        _repeat = ticks_add(now, 400)
    elif b & 15 and ticks_diff(now, _repeat) >= 0:
        new |= b & 15
        _repeat = ticks_add(now, 90)
    _prev = b
    return new


# ---------------------------------------------------------------- drawing
_WHITE = const(0xFFFF)
_ACCENT = const(0xFB20)
_FAV = const(0xFFE0)            # favorites are drawn in yellow
_GREY = const(0x3186)


def fill(x, y, w, h, c):
    engine_draw.back_fb().fill_rect(x, y, w, h, c)


def text(s, x, y, c):
    engine_draw.text(None, s, c, x, y, 0, 0, 1.0)


def width(s):
    # glyph widths of the engine's default font
    w = 5 * len(s)
    for ch in s:
        if ch in ',.1:I[]il':
            w -= 1
        elif ch in '-/2;KZ^jm':
            w += 1
    return w


def clean(s):
    """The built-in font only has printable ASCII."""
    out = []
    for ch in str(s):
        if ch == '\n' or ' ' <= ch <= '}':
            out.append(ch)
        elif ch in '‘’':
            out.append("'")
        elif ch in '“”':
            out.append('"')
        elif ch in '–—~':
            out.append('-')
        elif ch == '…':
            out.append('...')
        elif ch == '\t':
            out.append(' ')
        elif ch != '\r':
            out.append('?')
    return ''.join(out)


def wrap(s, limit):
    out = []
    for para in s.split('\n'):
        line = None
        for word in para.split(' '):
            longer = word if line is None else line + ' ' + word
            if width(longer) <= limit:
                line = longer
                continue
            if line and line.strip():
                out.append(line)
            while width(word) > limit:
                n = len(word) - 1
                while width(word[:n]) > limit:
                    n -= 1
                out.append(word[:n])
                word = word[n:]
            line = word
        out.append(line or '')
    return out


def marquee(s, w, x, y, room, c, since):
    if w <= room:
        text(s, x, y, c)
        return
    step = w + 24
    t = ticks_diff(ticks_ms(), since) % (1200 + step * 33)
    x -= max(0, t - 1200) // 33         # 30 px/s after a short pause
    text(s, x, y, c)
    text(s, x + step, y, c)


def frame_ui(title, since, left, right, top, shown, total, mid=''):
    """Scroll bar, title bar and button legend (left, middle, right), then show the screen."""
    if total > shown:
        fill(126, 13, 2, 102, _GREY)
        fill(126, 13 + 102 * top // total, 2, max(4, 102 * shown // total), _ACCENT)
    fill(0, 0, 128, 11, _ACCENT)
    w = width(title)
    if w <= 124:
        text(title, (128 - w) // 2, 2, 0)
    else:
        marquee(title, w, 2, 2, 124, 0, since)
        fill(0, 0, 2, 11, _ACCENT)
        fill(126, 0, 2, 11, _ACCENT)
    fill(0, 117, 128, 11, _GREY)
    text(left, 3, 119, _WHITE)
    x = 125 - width(right)
    if mid:                     # centred in the space between the other two
        text(mid, (3 + width(left) + x - width(mid)) // 2, 119, _WHITE)
    text(right, x, 119, _WHITE)
    engine_draw.update()
    sleep_ms(25)


# ---------------------------------------------------------------- config
def config(name):
    try:
        with open(ROMS + '/' + name + '.json') as f:
            c = json.loads(f.read().lstrip('﻿'))
        if isinstance(c, dict):
            return c
    except OSError:
        return {}
    except ValueError:
        pass
    return {'desc': 'Config file error: not valid JSON.'}


# The platforms a config can name: the instruction set to run (core's CHIP8/SCHIP/XOCHIP) and
# whether it starts with the original machine's quirks (Classic) or none (Modern).
PLATFORMS = ('CHIP-8 Classic', 'CHIP-8 Modern', 'S-CHIP Classic', 'S-CHIP Modern', 'XO-CHIP')
_SET = (0, 0, 1, 1, 2)
_CLASSIC = (1, 0, 1, 0, 0)
# Octo's names for the quirk options a config can override, with the flags they set
_QUIRKS = (('shift', core.Q_SHIFT), ('loadstore', core.Q_LOADSTORE), ('clip', core.Q_CLIP),
           ('jump', core.Q_JUMP), ('logic', core.Q_LOGIC), ('vblank', core.Q_VBLANK),
           ('vforder', core.Q_VFORDER))
# The fonts a config can name, in core's FONT_ order, and the one each platform starts with
_FONTS = ('octo', 'vip', 'hp48', 'fish')
_FONT_DEFAULT = (core.FONT_VIP, core.FONT_OCTO, core.FONT_HP48, core.FONT_OCTO, core.FONT_OCTO)


def platform_of(cfg, rom):
    """Returns (index into PLATFORMS, True if it was detected rather than named)."""
    t = str(cfg.get('platform')).upper().replace('-', '').replace(' ', '').replace('_', '')
    for i, name in enumerate(PLATFORMS):
        if t == name.upper().replace('-', '').replace(' ', ''):
            return i, False
    return (0, 3, 4)[core.detect(rom)], True


def quirks_of(cfg, i):
    """The quirk flags to run with: the platform's, changed by the config's "quirks" if it has any."""
    q = core.CLASSIC[_SET[i]] if _CLASSIC[i] else 0
    over = cfg.get('quirks')
    if isinstance(over, dict):
        for name, flag in _QUIRKS:
            v = over.get(name)
            if v is True or v is False:
                q = (q | flag) if v else (q & ~flag)
    return q


def font_of(cfg, i):
    """The font to run with: the config's "font" if it names one, otherwise the platform's."""
    t = str(cfg.get('font')).lower()
    if t in _FONTS:
        return _FONTS.index(t)
    return _FONT_DEFAULT[i]


def key_table(cfg):
    keys = cfg.get('keys')
    if not isinstance(keys, dict) or not keys:
        keys = {'up': 5, 'down': 8, 'left': 7, 'right': 9, 'a': 4, 'b': 6, 'l': 1, 'r': 2}
    table = array('H', [0] * 8)
    for name in keys:
        v = keys[name]
        try:
            if isinstance(v, str):
                v = int(v, 16)
            if 0 <= v < 16:
                table[_NAMES.index(name.lower())] = 1 << int(v)
        except (ValueError, TypeError):
            pass
    return table


# Octo's six palette presets, in PAL order: background, foreground, foreground2, foreground3,
# borderquiet, bordersound. The first is also the default for colours a config does not give.
PALETTES = (('Octo Classic', (0x996600, 0xFFCC00, 0xFF6600, 0x662200, 0x000000, 0xFFAA00)),
            ('LCD', (0xF9FFB3, 0x3D8026, 0xABCC47, 0x00131A, 0x000000, 0xF9FFB3)),
            ('Hot Dog', (0x000000, 0xFF0000, 0xFFFF00, 0xFFFFFF, 0x330000, 0x990000)),
            ('Gray', (0xAAAAAA, 0x000000, 0xFFFFFF, 0x666666, 0x000000, 0x666666)),
            ('CGA 0', (0x000000, 0x00FF00, 0xFF0000, 0xFFFF00, 0x333300, 0x999900)),
            ('CGA 1', (0x000000, 0xFF00FF, 0x00FFFF, 0xFFFFFF, 0x330033, 0x990099)))
_NAMES_PAL = ('background', 'foreground', 'foreground2', 'foreground3', 'borderquiet', 'bordersound')


def rgb565(v):
    return (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


def use_palette(colors):
    for i in range(6):
        core.PAL[i] = rgb565(colors[i])


def set_palette(cfg, pf, base=PALETTES[0][1]):
    """Load the config's colours over base (Octo Classic, or the config's "palette" preset).
    Returns the result if the config gave any colour (for the Fn mode palette list), else None."""
    colors = cfg.get('colors')
    if not isinstance(colors, dict):
        colors = {}
    pal = list(base)
    given = False
    for i, name in enumerate(_NAMES_PAL):
        # the two second-bitplane colors only apply to XO-CHIP
        if i not in (2, 3) or pf == core.XOCHIP:
            try:
                s = colors[name].lstrip('#')
                if len(s) == 6:
                    pal[i] = int(s, 16)
                    given = True
            except (KeyError, ValueError, AttributeError):
                pass
    use_palette(pal)
    return pal if given else None


def palette_of(cfg):
    """The preset the config's "palette" names (its name, any case, spaces optional), as an index
    into PALETTES, else -1."""
    t = str(cfg.get('palette')).lower().replace(' ', '')
    for i in range(len(PALETTES)):
        if PALETTES[i][0].lower().replace(' ', '') == t:
            return i
    return -1


def start_palette(cfg, pf):
    """Sets the colours a game starts with: the config's "palette" preset (else Octo Classic) with
    the config's colours over it. Returns the Fn mode palette list (that mix first, if the config
    gives any colour, then the six presets, unchanged) and the index of the one in use."""
    i = palette_of(cfg)
    own = set_palette(cfg, pf, PALETTES[i if i >= 0 else 0][1])
    if own is not None:
        return (('Config', own),) + PALETTES, 0
    return PALETTES, i if i >= 0 else 0


# default instructions per frame, per platform (same order as PLATFORMS)
_TICKS = (15, 15, 30, 100, 1000)


def tickrate_of(cfg, plat):
    try:
        s = int(cfg['tickrate'])
        if s > 0:
            return min(s, 100000)
    except (KeyError, ValueError, TypeError):
        pass
    return _TICKS[plat]


# ---------------------------------------------------------------- favorites
# The list is kept in c8app.sav next to the program, one ROM file name per line.
FAVFILE = HOME + '/c8app.sav'
FAVS = set()


def rom_ok(name):
    try:
        return 2 <= os.stat(ROMS + '/' + name)[6] <= 65024
    except OSError:
        return False


def save_favs():
    try:
        with open(FAVFILE, 'w') as f:
            f.write('\n'.join(sorted(FAVS)) + '\n')
    except OSError:
        pass


def load_favs(found):
    """Reads the list. ROMs that are gone or unusable are dropped from it, and from the file."""
    FAVS.clear()
    try:
        with open(FAVFILE, 'rb') as f:
            lines = f.read().split(b'\n')
    except OSError:
        return
    dropped = False
    for line in lines:
        line = line.rstrip(b'\r')
        if line:
            try:
                name = str(line, 'utf-8')
            except ValueError:          # not text: the file is damaged
                name = ''
            if name in found and rom_ok(name):
                FAVS.add(name)
            else:
                dropped = True
    if dropped:
        save_favs()


def toggle_fav(name):
    """Adds or removes a favorite and saves the list. Returns True if it is now a favorite."""
    if name in FAVS:
        FAVS.discard(name)
    elif rom_ok(name):
        FAVS.add(name)
    else:
        return False
    save_favs()
    return name in FAVS


def order(game):
    """Sort key: favorites first, each group alphabetical."""
    return (game[2] not in FAVS, game[0], game[1], game[2])


def resort(games, name):
    """Sorts the list again and returns where the named ROM ended up."""
    games.sort(key=order)
    for i, g in enumerate(games):
        if g[2] == name:
            return i
    return 0


def scan():
    games = []
    found = set()
    try:
        files = os.listdir(ROMS)
    except OSError:
        files = []
    for name in files:
        if name[0] != '.' and name[name.rfind('.') + 1:].lower() in ('ch8', 'sc8', 'xo8', 'c8'):
            title = clean(config(name).get('title') or name).replace('\n', ' ')
            games.append((title.lower(), title, name))
            found.add(name)
            # Parsing a config leaves temporary objects between the titles being kept, and a
            # collection only frees them. Collecting often lets the next titles fill the
            # holes, so the free memory stays in a few big blocks instead of thousands of
            # small ones.
            if len(games) & 7 == 0:
                gc.collect()
    load_favs(found)
    games.sort(key=order)
    return games


# ---------------------------------------------------------------- vibration
# With "vibration": true in a config the motor runs while the bars show bordersound. A sound of up to
# _SHORT ticks is one tap of _TAP frames, like a phone's key press: games use those for things that happen
# all the time (a dot eaten, a ball bouncing). The next length games use is about 15 ticks. A longer sound
# is a tap every _BEAT frames, a pulsing rumble, which feels better than a steady buzz (the idea came
# from the lightning in An Evening to Die For). Taps never come faster than that, however often a game beeps.
_SHORT = const(10)
_TAP = const(2)
_BEAT = const(4)
_POWER = 0.75                   # 0 to 1


# ---------------------------------------------------------------- audio
# The engine already runs the speaker pin (GP23, PWM slice 3) with a 0..512
# range and leaves it alone while it has no sounds of its own. A DMA channel,
# paced by DMA timer 0, loops the 128-bit sound pattern straight into the PWM
# compare register, 8 samples per bit.
_CC = const(0x400A8048)         # PWM slice 3 compare register
_TIMER0 = const(0x50000440)     # RP2350 DMA pacing timer 0


@micropython.viper
def _expand(dst: int, amp: int):
    out = ptr16(dst)
    pat = ptr8(core.PAT)
    i = 0
    while i < 128:
        level = 256 - amp
        if pat[i >> 3] & (0x80 >> (i & 7)):
            level = 256 + amp
        j = i << 3
        end = j + 8
        while j < end:
            out[j] = level
            j += 1
        i += 1


class Sound:
    def __init__(self):
        self.raw = bytearray(4096)
        # the DMA read ring needs a 2048-byte aligned buffer
        self.addr = (uctypes.addressof(self.raw) + 2047) & ~2047
        self.dma = rp2.DMA()
        # chain_to = own channel means "no chaining". Set it explicitly: the pack_ctrl
        # default in MicroPython 1.24 puts it in the wrong bits on the RP2350.
        self.ctrl = self.dma.pack_ctrl(size=1, inc_read=True, inc_write=False,
                                       ring_size=11, ring_sel=False, treq_sel=0x3B,
                                       chain_to=int(str(self.dma)[4:-1]))

    def load(self):
        """Call when the pattern or pitch changes."""
        _expand(self.addr, int(engine.setting_volume() * 160))
        # bits/s = 4000 * 2^((pitch-64)/48), as a fraction of the 250 MHz clock
        ratio = 32000 * 2 ** ((core.R[12] - 64) / 48) / 250000000
        x = max(1, int(ratio * 65535))
        mem32[_TIMER0] = x << 16 | min(65535, int(x / ratio + 0.5))

    def set(self, on):
        if on:
            if not self.dma.active():
                self.dma.config(read=self.addr, write=_CC, count=0x0FFFFFFF,
                                ctrl=self.ctrl, trigger=True)
        elif self.dma.active():
            self.dma.active(False)
            mem32[_CC] = 0x01000100     # rest at mid level

    def close(self):
        self.set(False)
        self.dma.close()
        mem32[_CC] = 0


# ---------------------------------------------------------------- screens
def picker(games, sel):
    sync()
    since = ticks_ms()
    n = len(games)
    ok = n and rom_ok(games[sel][2])    # can the highlighted game be a favorite?
    top = 0
    while True:
        k = pressed()
        if k & _MENU:
            return -1
        if n:
            old = sel
            if k & _UP:
                sel = (sel - 1) % n
            if k & _DOWN:
                sel = (sel + 1) % n
            if k & _LEFT:
                sel = max(0, sel - 10)
            if k & _RIGHT:
                sel = min(n - 1, sel + 10)
            if sel != old:
                since = ticks_ms()
                ok = rom_ok(games[sel][2])
            if k & _A:
                return sel
            if k & _B and ok:
                name = games[sel][2]
                toggle_fav(name)
                sel = resort(games, name)
        top = max(0, min(sel, max(top, sel - 9), n - 10))
        fill(0, 0, 128, 128, 0)
        for i in range(top, min(n, top + 10)):
            title = games[i][1]
            y = 14 + 10 * (i - top)
            c = _FAV if games[i][2] in FAVS else _WHITE
            if i == sel:
                fill(0, y, 128, 10, c)
                marquee(title, width(title), 3, y + 2, 120, 0, since)
                fill(0, y, 3, 10, c)
                fill(123, y, 5, 10, c)
            else:
                text(title, 3, y + 2, c)
                fill(123, y, 5, 10, 0)
        mid = ''
        if ok:
            mid = 'B:Unfav' if games[sel][2] in FAVS else 'B:Fav'
        if not n:
            for i, line in enumerate(['No ROMs found.', '', 'Copy .ch8 files to:'] + wrap(ROMS, 120)):
                text(line, 3, 16 + 9 * i, _WHITE)
        frame_ui('CHIP-8 GAMES', since, 'A:Select' if n else '', 'MENU:Quit', top, 10, n, mid)


def read_rom(name):
    """Reads a ROM into core.MEM at 0x200. Returns (size, error message or None)."""
    try:
        path = ROMS + '/' + name
        size = os.stat(path)[6]
        if not 2 <= size <= 65024:
            return 0, 'ROM is empty or too large.'
        # Read straight into the interpreter's memory. A separate buffer would need one
        # big free block, which a fragmented heap often cannot give.
        with open(path, 'rb') as f:
            if f.readinto(memoryview(core.MEM)[0x200:0x200 + size]) == size:
                return size, None
    except (OSError, MemoryError):
        pass
    return 0, 'Could not read ROM.'


def details(title, name):
    """Returns (rom size, platform, config) to play, or None to go back. The ROM is left in core.MEM."""
    cfg = config(name)
    n, error = read_rom(name)
    plat, auto = platform_of(cfg, memoryview(core.MEM)[0x200:0x200 + n])
    lines = wrap('Platform: ' + PLATFORMS[plat] + (' (auto)' if auto else ''), 120)   # wraps if too wide
    head = len(lines)                    # these lines are drawn in the accent colour
    lines += [''] + wrap(error or clean(cfg.get('desc') or 'No information available.'), 120)
    last = max(0, len(lines) - 11)
    top = 0
    sync()
    since = ticks_ms()
    while True:
        k = pressed()
        if k & _MENU:
            return None
        if k & _A and not error:
            return n, plat, cfg
        if k & _B and not error:
            toggle_fav(name)
        if k & _UP:
            top -= 1
        if k & _DOWN:
            top += 1
        if k & _LEFT:
            top -= 10
        if k & _RIGHT:
            top += 10
        top = max(0, min(last, top))
        fill(0, 0, 128, 128, 0)
        for i in range(top, min(len(lines), top + 11)):
            text(lines[i], 3, 15 + 9 * (i - top), _ACCENT if i < head else _WHITE)
        mid = ''
        if not error:
            mid = 'B:Unfav' if name in FAVS else 'B:Fav'
        frame_ui(title, since, '' if error else 'A:Play', 'MENU:Back', top, 11, len(lines), mid)


# ---------------------------------------------------------------- in-game controls and overlay
# In a game, MENU never reaches the program. Held for a second it returns to the list (a bar fills the
# bottom border meanwhile). A shorter press turns Fn mode on or off ("Fn" in the top left corner).
# In Fn mode no button reaches the game (the game keeps running) and these work instead:
#   A        performance overlay on/off (stays as set until the program is restarted)
#   UP/DOWN  raise/lower the tickrate one step (held: repeats). For testing: it starts from the
#            config or the platform default each time a game starts, and is never saved.
#   RIGHT/LEFT  next/previous colour palette: the config's own (its "palette" preset, or Octo
#            Classic, with its colours over it; only if it gives any colour), then Octo's six
#            presets as they are. Not saved: each game starts on the config's own palette.
#   B        vibration on/off. Not saved: each game starts with the config's "vibration".
# Fn mode is off at the start of each game.
# The overlay, top right of the top border, is updated once a second:
#   FPS   frames run per second (60 is full speed)
#   CPU   time spent on each frame (interpreter, drawing, saving) against the 16.7 ms a frame has
#   IDLE  headroom: the share of the tickrate budget left over in the busiest frame of the second
#         (left over = the rest of a frame after it ended early on a display wait, jump to self or
#         key wait, or after the game started polling a running delay timer). 0% means at least one
#         frame used every instruction, so the game stalled there and a higher tickrate would help.
#         Not the average: a game that steps every few frames idles through most of them even
#         when its step frames are starved. The label says how the game keeps time:
#           IDLE      the delay timer (or it waits for a key): more tickrate past the point where
#                     it idles does not speed it up
#           SYNC      the vblank quirk is on, so it draws at most once a frame: locked to 60 Hz
#                     the same way, and slow in busy scenes whatever the tickrate
#           N/A IDLE  it neither waited nor set the timer in the last second: it runs as fast as
#                     it gets instructions, so the tickrate is its speed
_HOLD = const(1000)             # ms MENU must be held to quit (the firmware quits any app at 5 s)
_SPARE = const(18)              # core.R slot the core adds idle instructions to
_PACE = const(19)               # and how the game kept time (see c8core)
_perf = False
# Tickrate steps, about x1.5 each, up to the config limit
_LADDER = (1, 2, 3, 5, 7, 10, 15, 20, 30, 50, 70, 100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000,
           5000, 7000, 10000, 15000, 20000, 30000, 50000, 70000, 100000)


def tick_step(t, up):
    if up:
        for s in _LADDER:
            if s > t:
                return s
    else:
        for s in reversed(_LADDER):
            if s < t:
                return s
    return t


def shade(x, y, w, h):
    # 50% black over the border, which is one colour (the same rule core.blit uses)
    c = core.PAL[5] if core.buzzing() else core.PAL[4]
    fill(x, y, w, h, (c >> 1) & 0x7BEF)


def perf_draw(lines):
    w = 0
    for s in lines:
        w = max(w, width(s))
    shade(124 - w, 0, w + 4, 2 + 9 * len(lines))
    y = 2
    for s in lines:
        text(s, 126 - width(s), y, _WHITE)
        y += 9


def save_flags(path, old):
    new = bytes(core.FLAGS)
    if new != old:
        try:
            with open(path, 'wb') as f:
                f.write(new)
        except OSError:
            return old
    return new


def play(name, game, sound):
    global _perf
    size, plat, cfg = game
    pf = _SET[plat]
    core.reset(pf, size, ticks_us(), quirks_of(cfg, plat), font_of(cfg, plat))     # the ROM is already in core.MEM
    pals, pal_i = start_palette(cfg, pf)
    table = key_table(cfg)
    tickrate = tickrate_of(cfg, plat)
    path = ROMS + '/' + name + '.sav'
    try:
        with open(path, 'rb') as f:
            data = f.read(16)
        core.FLAGS[:len(data)] = data
    except OSError:
        pass
    saved = bytes(core.FLAGS)
    unsaved = False
    saved_at = ticks_add(ticks_ms(), -1000)
    shown = None                # sound indicator on screen; None forces a first paint
    vib = cfg.get('vibration') is True
    motor = False               # is it running?
    tap = False                 # is a tap due?
    long = False                # is the current sound longer than _SHORT?
    beat = _BEAT                # frames since the last tap began
    last_st = 0                 # sound timer a frame ago
    sound.load()
    gc.collect()
    held = pad()                # ignore the A press that started the game
    last = held
    menu_at = -1                # ticks_ms when MENU went down; -1: not held
    fn = False                  # Fn mode
    bar = 0                     # width of the quit bar on screen
    rep = 0                     # Fn UP/DOWN button being held for repeat, and when it next repeats
    rep_at = 0
    msg = ''                    # shown bottom left until msg_until (ticks_ms); -1: nothing shown
    msg_until = -1
    due = ticks_us()
    core.R[_SPARE] = 0
    core.R[_PACE] = 0
    p_lines = ('-- FPS', '--% CPU', '--% IDLE')
    p_start = due
    p_frames = 0
    p_busy = 0
    p_min = 100                 # least idle % of any frame this second
    redraw = False
    p_reset = False
    while True:
        t0 = ticks_us()
        b = pad()
        new = b & ~last
        last = b
        held &= b
        want = 0
        if b & _MENU and not held & _MENU:
            if new & _MENU:
                menu_at = ticks_ms()
            t = ticks_diff(ticks_ms(), menu_at)
            if t >= _HOLD:
                break
            want = 1 + t * 127 // _HOLD
        elif menu_at >= 0:              # released before the hold: Fn mode on/off
            menu_at = -1
            fn = not fn
            redraw = True
        if fn:
            hit = new & 255
            held |= b & 255             # no button reaches the game, until it is released
            step = 0
            if hit & _A:
                _perf = not _perf
                redraw = True
            if hit & (_LEFT | _RIGHT):
                pal_i = (pal_i + (1 if hit & _RIGHT else -1)) % len(pals)
                use_palette(pals[pal_i][1])
                msg = 'PALETTE ' + pals[pal_i][0]
                msg_until = ticks_add(ticks_ms(), 2000)
                redraw = True
            if hit & _B:
                vib = not vib
                msg = 'VIBRATION ' + ('ON' if vib else 'OFF')
                msg_until = ticks_add(ticks_ms(), 2000)
                redraw = True
            if hit & (_UP | _DOWN):
                rep = hit & (_UP | _DOWN)
                rep_at = ticks_add(ticks_ms(), 400)
                step = rep
            elif rep and b & rep and ticks_diff(ticks_ms(), rep_at) >= 0:
                rep_at = ticks_add(ticks_ms(), 120)
                step = rep
            if step:
                t = tick_step(tickrate, step & _UP)
                if t != tickrate:
                    tickrate = t
                    p_reset = True      # the overlay measures afresh from the end of this frame
                msg = 'TICKRATE %d' % tickrate
                msg_until = ticks_add(ticks_ms(), 2000)
                redraw = True
        if not b & rep:
            rep = 0
        if msg_until >= 0 and ticks_diff(ticks_ms(), msg_until) >= 0:
            msg_until = -1
            redraw = True
        if want != bar:
            bar = want
            redraw = True
        b &= ~held
        sig = core.frame(keys_for(b, table), tickrate)
        if sig & 1:             # 00FD
            break
        if sig & 4:
            sound.load()
        sound.set(core.R[4] > 0)    # every tick of ST is audible
        buzz = core.buzzing()       # bars: the same rule core.blit uses
        st = core.R[4]
        if buzz and st != last_st - 1:      # not just counting down: a sound started
            tap = True
            long = st > _SHORT
        last_st = st
        beat += 1
        if not buzz:
            tap = False
        elif tap and beat >= _BEAT:
            beat = 0
            tap = long                      # a long sound keeps tapping
        on = vib and buzz and beat < _TAP
        if on != motor:
            motor = on
            engine_io.rumble(_POWER if on else 0)
        # repaint when the picture changed or the letterbox bars need recolouring
        if core.R[14] or buzz != shown or redraw:
            core.R[14] = 0
            shown = buzz
            redraw = False
            core.blit(engine_draw.back_fb_data())
            if _perf:
                perf_draw(p_lines)
            if fn:
                shade(0, 0, 14, 11)
                text('Fn', 2, 2, _WHITE)
            if msg_until >= 0:
                shade(0, 110, width(msg) + 4, 11)
                text(msg, 2, 112, _WHITE)
            if bar:                 # white bar filling a 50% black track along the bottom
                shade(0, 121, 128, 7)
                fill(2, 123, bar * 124 // 128, 3, _WHITE)
            engine_draw.update()
        if sig & 2:
            unsaved = True
        # at most one flash write per second, for games that save constantly
        if unsaved and ticks_diff(ticks_ms(), saved_at) >= 1000:
            saved = save_flags(path, saved)
            saved_at = ticks_ms()
            unsaved = False
        now = ticks_us()
        p_busy += ticks_diff(now, t0)
        p_frames += 1
        idle = core.R[_SPARE] * 100 // tickrate
        core.R[_SPARE] = 0
        if idle < p_min:
            p_min = idle
        span = ticks_diff(now, p_start)
        if p_reset:
            p_reset = False
            core.R[_PACE] = 0
            p_start = now
            p_frames = 0
            p_busy = 0
            p_min = 100
            p_lines = ('-- FPS', '--% CPU', '--% IDLE')
            redraw = redraw or _perf
        elif span >= 1000000:
            pace = core.R[_PACE]
            core.R[_PACE] = 0
            if not pace:
                idle = 'N/A IDLE'
            else:
                idle = ('%d%% SYNC' if core.R[16] & core.Q_VBLANK else '%d%% IDLE') % p_min
            p_lines = ('%d FPS' % ((p_frames * 1000000 + span // 2) // span),
                       '%d%% CPU' % ((p_busy * 100 + span // 2) // span),
                       idle)
            p_start = now
            p_frames = 0
            p_busy = 0
            p_min = 100
            redraw = redraw or _perf
        due = ticks_add(due, 16667)
        wait = ticks_diff(due, ticks_us())
        if wait > 0:
            sleep_us(wait)
        elif wait < -50000:
            due = ticks_us()
    sound.set(False)
    engine_io.rumble(0)
    save_flags(path, saved)


def main():
    sound = Sound()
    try:
        games = scan()
        sel = 0
        while True:
            choice = picker(games, sel)
            if choice < 0:
                break
            sel = choice
            name = games[sel][2]
            game = details(games[sel][1], name)
            sel = resort(games, name)       # the details screen can change favorites
            if game:
                play(name, game, sound)
                game = None
                gc.collect()
    finally:
        sound.close()
        engine_io.rumble(0)     # in case a game stopped on an error
    while pad():                # don't leak the MENU press to the launcher
        sleep_ms(20)
    engine.reset()


# Importing this module starts the program, so main.py is one import line. The tests load it under the
# name c8test instead, to call main() or their own code themselves.
if __name__ != 'c8test':
    main()
