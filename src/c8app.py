# CHIP-8 / S-CHIP / XO-CHIP interpreter for the Thumby Color: menus, config
# files, audio and the game loop. Compiled to c8app.mpy; main.py just imports it and calls main().
import engine_main     # noqa: F401  (imported only for its side effect: it boots the Tiny Game Engine)
import engine
import engine_draw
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
UP = const(1)
DOWN = const(2)
LEFT = const(4)
RIGHT = const(8)
A = const(16)
B = const(32)
L = const(64)
R = const(128)
MENU = const(256)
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
WHITE = const(0xFFFF)
ACCENT = const(0xFB20)
FAV = const(0xFFE0)             # favorites are drawn in yellow
GREY = const(0x3186)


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
        fill(126, 13, 2, 102, GREY)
        fill(126, 13 + 102 * top // total, 2, max(4, 102 * shown // total), ACCENT)
    fill(0, 0, 128, 11, ACCENT)
    w = width(title)
    if w <= 124:
        text(title, (128 - w) // 2, 2, 0)
    else:
        marquee(title, w, 2, 2, 124, 0, since)
        fill(0, 0, 2, 11, ACCENT)
        fill(126, 0, 2, 11, ACCENT)
    fill(0, 117, 128, 11, GREY)
    text(left, 3, 119, WHITE)
    if mid:
        text(mid, (128 - width(mid)) // 2, 119, WHITE)
    text(right, 125 - width(right), 119, WHITE)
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


def set_palette(cfg, pf):
    colors = cfg.get('colors')
    if not isinstance(colors, dict):
        colors = {}
    # listed in PAL order, which is how blit() indexes them
    for i, (name, v) in enumerate((('background', 0x000000), ('foreground', 0xFFFFFF),
                                   ('foreground2', 0xFF6600), ('foreground3', 0x662200),
                                   ('borderquiet', 0x000000), ('bordersound', 0x000000))):
        # the two second-bitplane colors only apply to XO-CHIP
        if i not in (2, 3) or pf == core.XOCHIP:
            try:
                s = colors[name].lstrip('#')
                if len(s) == 6:
                    v = int(s, 16)
            except (KeyError, ValueError, AttributeError):
                pass
        core.PAL[i] = (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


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
        if k & B:
            return -1
        if n:
            old = sel
            if k & UP:
                sel = (sel - 1) % n
            if k & DOWN:
                sel = (sel + 1) % n
            if k & LEFT:
                sel = max(0, sel - 10)
            if k & RIGHT:
                sel = min(n - 1, sel + 10)
            if sel != old:
                since = ticks_ms()
                ok = rom_ok(games[sel][2])
            if k & A:
                return sel
            if k & R and ok:
                name = games[sel][2]
                toggle_fav(name)
                sel = resort(games, name)
        top = max(0, min(sel, max(top, sel - 9), n - 10))
        fill(0, 0, 128, 128, 0)
        for i in range(top, min(n, top + 10)):
            title = games[i][1]
            y = 14 + 10 * (i - top)
            c = FAV if games[i][2] in FAVS else WHITE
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
            mid = 'R:Unfav' if games[sel][2] in FAVS else 'R:Fav'
        if not n:
            for i, line in enumerate(['No ROMs found.', '', 'Copy .ch8 files to:'] + wrap(ROMS, 120)):
                text(line, 3, 16 + 9 * i, WHITE)
        frame_ui('CHIP-8 GAMES', since, 'A:Select' if n else '', 'B:Quit', top, 10, n, mid)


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
        if k & B:
            return None
        if k & A and not error:
            return n, plat, cfg
        if k & R and not error:
            toggle_fav(name)
        if k & UP:
            top -= 1
        if k & DOWN:
            top += 1
        if k & LEFT:
            top -= 10
        if k & RIGHT:
            top += 10
        top = max(0, min(last, top))
        fill(0, 0, 128, 128, 0)
        for i in range(top, min(len(lines), top + 11)):
            text(lines[i], 3, 15 + 9 * (i - top), ACCENT if i < head else WHITE)
        mid = ''
        if not error:
            mid = 'R:Unfav' if name in FAVS else 'R:Fav'
        frame_ui(title, since, '' if error else 'A:Play', 'B:Back', top, 11, len(lines), mid)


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
    size, plat, cfg = game
    pf = _SET[plat]
    core.reset(pf, size, ticks_us(), quirks_of(cfg, plat), font_of(cfg, plat))     # the ROM is already in core.MEM
    set_palette(cfg, pf)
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
    sound.load()
    gc.collect()
    held = pad()                # ignore the A press that started the game
    due = ticks_us()
    while True:
        b = pad()
        held &= b
        b &= ~held
        if b & MENU:
            break
        sig = core.frame(keys_for(b, table), tickrate)
        if sig & 1:             # 00FD
            break
        if sig & 4:
            sound.load()
        sound.set(core.R[4] > 0)    # every tick of ST is audible
        buzz = core.buzzing()       # bars: the same rule core.blit uses
        # repaint when the picture changed or the letterbox bars need recolouring
        if core.R[14] or buzz != shown:
            core.R[14] = 0
            shown = buzz
            core.blit(engine_draw.back_fb_data())
            engine_draw.update()
        if sig & 2:
            unsaved = True
        # at most one flash write per second, for games that save constantly
        if unsaved and ticks_diff(ticks_ms(), saved_at) >= 1000:
            saved = save_flags(path, saved)
            saved_at = ticks_ms()
            unsaved = False
        due = ticks_add(due, 16667)
        wait = ticks_diff(due, ticks_us())
        if wait > 0:
            sleep_us(wait)
        elif wait < -50000:
            due = ticks_us()
    sound.set(False)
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
    while pad():                # don't leak the B press to the launcher
        sleep_ms(20)
    engine.reset()
