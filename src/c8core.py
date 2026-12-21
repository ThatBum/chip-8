# CHIP-8 / S-CHIP / XO-CHIP interpreter core. No hardware access in here, so
# the same file runs on the device and under desktop MicroPython for testing.
from array import array
import micropython
from micropython import const

# The instruction set a program may use. Behaviour that differs between interpreters is not tied to
# this: it is the seven quirk flags below, which each platform presets and a config can override.
CHIP8 = const(0)
SCHIP = const(1)
XOCHIP = const(2)

# Quirk flags, in the bits of R[_Q]. The names and meanings are Octo's (and the CHIP-8 Archive's).
# A flag that is clear is Octo's default behaviour.
Q_SHIFT = const(1)      # 8XY6/8XYE shift VX in place and ignore VY (clear: VY is shifted into VX)
Q_LOADSTORE = const(2)  # FX55/FX65 leave I alone (clear: I advances past the registers)
Q_CLIP = const(4)       # sprites are cut off at the screen edge (clear: they wrap around)
Q_JUMP = const(8)       # BNNN jumps to NNN + VX, X being the top digit of NNN (clear: NNN + V0)
Q_LOGIC = const(16)     # 8XY1/8XY2/8XY3 reset VF to 0
Q_VBLANK = const(32)    # a sprite draw waits for the next frame (the VIP's display wait)
Q_VFORDER = const(64)   # the result beats the flag when 8XY4-8XYE write to VF (clear: the flag wins)

# Quirks that reset(platform, ...) uses when it is given none: the original interpreter for each
# instruction set (CHIP-8 on the VIP, S-CHIP on the HP 48). Octo's own defaults are all clear.
CLASSIC = (Q_CLIP | Q_LOGIC | Q_VBLANK, Q_SHIFT | Q_LOADSTORE | Q_CLIP | Q_JUMP, 0)

# indexes into the state array R
_PC = const(0)
_I = const(1)
_SP = const(2)
_DT = const(3)
_ST = const(4)
_W = const(5)
_H = const(6)
_PL = const(7)      # selected bitplanes (XO-CHIP)
_PF = const(8)      # platform
_KEYS = const(9)    # bit n set = keypad key n held
_WAIT = const(10)   # Fx0A: latched key + 1
_SIG = const(11)    # 1 = 00FD exit, 2 = flags written, 4 = audio changed
_PITCH = const(12)
_RNG = const(13)
_DIRTY = const(14)  # screen changed
_MSK = const(15)    # address mask
_Q = const(16)      # quirk flags
_LOUD = const(17)   # the last Fx18 was longer than _BLIP ticks: only those sounds light the bars
# For the app's performance overlay, which reads and zeroes them (see run()):
#   _SPARE  instructions of the tickrate budget the game spent idle, summed by run()
#   _PACE   set when the game kept time: it set or waited on the delay timer, or a frame ended early
#           (display wait, key wait, jump to self, exit)
_SPARE = const(18)
_PACE = const(19)
_BLIP = const(2)    # sounds of up to this many ticks are heard but never light the bars

R = array('i', [0] * 20)
V = bytearray(16)
STK = array('H', [0] * 64)
FLAGS = bytearray(16)
PAT = bytearray(16)             # XO-CHIP audio pattern
PAL = array('H', [0] * 6)       # RGB565: 4 plane colours, quiet bars, buzz bars
FB = bytearray(128 * 64)        # one byte per pixel, bit n = plane n
MEM = bytearray(65536)

# Fonts, Octo's tables. A font is a small one (glyphs 0-F, 5 bytes each) at address 0 followed by a big one
# (glyphs 0-F, 10 bytes each) at 0x50 for Fx30. VIP has no big font and the HP 48 one has digits only.
FONT_OCTO = const(0)
FONT_VIP = const(1)
FONT_HP48 = const(2)        # the small glyphs are Octo's
FONT_FISH = const(3)        # from Fish 'N' Chips, a DOS interpreter
_SMALL_OCTO = (b'\xf0\x90\x90\x90\xf0\x20\x60\x20\x20\x70\xf0\x10\xf0\x80\xf0\xf0\x10\xf0\x10\xf0'
               b'\x90\x90\xf0\x10\x10\xf0\x80\xf0\x10\xf0\xf0\x80\xf0\x90\xf0\xf0\x10\x20\x40\x40'
               b'\xf0\x90\xf0\x90\xf0\xf0\x90\xf0\x10\xf0\xf0\x90\xf0\x90\x90\xe0\x90\xe0\x90\xe0'
               b'\xf0\x80\x80\x80\xf0\xe0\x90\x90\x90\xe0\xf0\x80\xf0\x80\xf0\xf0\x80\xf0\x80\x80')
_SMALL_VIP = (b'\xf0\x90\x90\x90\xf0\x60\x20\x20\x20\x70\xf0\x10\xf0\x80\xf0\xf0\x10\xf0\x10\xf0'
              b'\xa0\xa0\xf0\x20\x20\xf0\x80\xf0\x10\xf0\xf0\x80\xf0\x90\xf0\xf0\x10\x10\x10\x10'
              b'\xf0\x90\xf0\x90\xf0\xf0\x90\xf0\x10\xf0\xf0\x90\xf0\x90\x90\xf0\x50\x70\x50\xf0'
              b'\xf0\x80\x80\x80\xf0\xf0\x50\x50\x50\xf0\xf0\x80\xf0\x80\xf0\xf0\x80\xf0\x80\x80')
_SMALL_FISH = (b'\x60\xa0\xa0\xa0\xc0\x40\xc0\x40\x40\xe0\xc0\x20\x40\x80\xe0\xc0\x20\x40\x20\xc0'
               b'\x20\xa0\xe0\x20\x20\xe0\x80\xc0\x20\xc0\x40\x80\xc0\xa0\x40\xe0\x20\x60\x40\x40'
               b'\x40\xa0\x40\xa0\x40\x40\xa0\x60\x20\x40\x40\xa0\xe0\xa0\xa0\xc0\xa0\xc0\xa0\xc0'
               b'\x60\x80\x80\x80\x60\xc0\xa0\xa0\xa0\xc0\xe0\x80\xc0\x80\xe0\xe0\x80\xc0\x80\x80')
_BIG_OCTO = (b'\xff\xff\xc3\xc3\xc3\xc3\xc3\xc3\xff\xff\x18\x78\x78\x18\x18\x18\x18\x18\xff\xff'
             b'\xff\xff\x03\x03\xff\xff\xc0\xc0\xff\xff\xff\xff\x03\x03\xff\xff\x03\x03\xff\xff'
             b'\xc3\xc3\xc3\xc3\xff\xff\x03\x03\x03\x03\xff\xff\xc0\xc0\xff\xff\x03\x03\xff\xff'
             b'\xff\xff\xc0\xc0\xff\xff\xc3\xc3\xff\xff\xff\xff\x03\x03\x06\x0c\x18\x18\x18\x18'
             b'\xff\xff\xc3\xc3\xff\xff\xc3\xc3\xff\xff\xff\xff\xc3\xc3\xff\xff\x03\x03\xff\xff'
             b'\x7e\xff\xc3\xc3\xc3\xff\xff\xc3\xc3\xc3\xfc\xfc\xc3\xc3\xfc\xfc\xc3\xc3\xfc\xfc'
             b'\x3c\xff\xc3\xc0\xc0\xc0\xc0\xc3\xff\x3c\xfc\xfe\xc3\xc3\xc3\xc3\xc3\xc3\xfe\xfc'
             b'\xff\xff\xc0\xc0\xff\xff\xc0\xc0\xff\xff\xff\xff\xc0\xc0\xff\xff\xc0\xc0\xc0\xc0')
_BIG_HP48 = (b'\x3c\x7e\xe7\xc3\xc3\xc3\xc3\xe7\x7e\x3c\x18\x38\x58\x18\x18\x18\x18\x18\x18\x3c'
             b'\x3e\x7f\xc3\x06\x0c\x18\x30\x60\xff\xff\x3c\x7e\xc3\x03\x0e\x0e\x03\xc3\x7e\x3c'
             b'\x06\x0e\x1e\x36\x66\xc6\xff\xff\x06\x06\xff\xff\xc0\xc0\xfc\xfe\x03\xc3\x7e\x3c'
             b'\x3e\x7c\xe0\xc0\xfc\xfe\xc3\xc3\x7e\x3c\xff\xff\x03\x06\x0c\x18\x30\x60\x60\x60'
             b'\x3c\x7e\xc3\xc3\x7e\x7e\xc3\xc3\x7e\x3c\x3c\x7e\xc3\xc3\x7f\x3f\x03\x03\x3e\x7c')
_BIG_FISH = (b'\x7c\xc6\xce\xde\xd6\xf6\xe6\xc6\x7c\x00\x10\x30\xf0\x30\x30\x30\x30\x30\xfc\x00'
             b'\x78\xcc\xcc\x0c\x18\x30\x60\xcc\xfc\x00\x78\xcc\x0c\x0c\x38\x0c\x0c\xcc\x78\x00'
             b'\x0c\x1c\x3c\x6c\xcc\xfe\x0c\x0c\x1e\x00\xfc\xc0\xc0\xc0\xf8\x0c\x0c\xcc\x78\x00'
             b'\x38\x60\xc0\xc0\xf8\xcc\xcc\xcc\x78\x00\xfe\xc6\xc6\x06\x0c\x18\x30\x30\x30\x00'
             b'\x78\xcc\xcc\xec\x78\xdc\xcc\xcc\x78\x00\x7c\xc6\xc6\xc6\x7c\x18\x18\x30\x70\x00'
             b'\x30\x78\xcc\xcc\xcc\xfc\xcc\xcc\xcc\x00\xfc\x66\x66\x66\x7c\x66\x66\x66\xfc\x00'
             b'\x3c\x66\xc6\xc0\xc0\xc0\xc6\x66\x3c\x00\xf8\x6c\x66\x66\x66\x66\x66\x6c\xf8\x00'
             b'\xfe\x62\x60\x64\x7c\x64\x60\x62\xfe\x00\xfe\x66\x62\x64\x7c\x64\x60\x60\xf0\x00')
_SMALL = (_SMALL_OCTO, _SMALL_VIP, _SMALL_OCTO, _SMALL_FISH)
_BIG = (_BIG_OCTO, b'', _BIG_HP48, _BIG_FISH)
_FA = const(0)      # small font address (Octo's layout: a few games read the font as sprite data from I = 0)
_BA = const(0x50)   # big font address


# detect() and reset() run once per game, so they are plain bytecode: it is a fraction of the size of
# native code in the .mpy, and fast enough (detect() takes some tens of ms on the device for a big ROM).
def detect(rom):
    """Guess the platform by following the program flow from 0x200 and looking
    for extension opcodes, so that sprite data is not mistaken for code."""
    n = len(rom)
    if n > 3584:
        return XOCHIP
    seen = bytearray(n)
    todo = [0]
    found = CHIP8
    while todo:
        a = todo.pop()
        while 0 <= a < n - 1 and not seen[a]:
            seen[a] = 1
            op = rom[a] << 8 | rom[a + 1]
            k = op >> 12
            x = op >> 8 & 15
            nn = op & 255
            z = op & 15
            if (op == 0xF000 or op == 0xF002 or (op & 0xFFF0 == 0x00D0 and z)
                    or (k == 5 and (z == 2 or z == 3))
                    or (k == 15 and (nn == 0x3A or (nn == 1 and 0 < x < 4)))):
                return XOCHIP
            if (0x00FB <= op <= 0x00FF or (op & 0xFFF0 == 0x00C0 and z)
                    or (k == 13 and not z)
                    or (k == 15 and nn in (0x30, 0x75, 0x85))):
                found = SCHIP
            t = (op & 0xFFF) - 0x200
            if k == 1:
                a = t
                continue
            if k == 2:
                todo.append(a + 2)
                a = t
                continue
            if k == 11:             # jump table
                todo.append(t)
                t += 2
                while 0 <= t < n - 1 and rom[t] >> 4 == 1:
                    todo.append(t)
                    t += 2
                break
            if k == 0 and op not in (0x00E0, 0x00FB, 0x00FC, 0x00FE, 0x00FF) and op & 0xFFF0 != 0x00C0:
                break               # return, exit, or we ran into data
            if (k in (3, 4, 9) or (k == 5 and not z)
                    or (k == 14 and (nn == 0x9E or nn == 0xA1))):
                long = a + 3 < n and rom[a + 2] == 0xF0 and rom[a + 3] == 0
                todo.append(a + (6 if long else 4))
            a += 2
    return found


@micropython.viper
def zero(buf, a: int, b: int):
    """Clears bytes a..b-1 of buf."""
    p = ptr8(buf)
    while a < b:
        p[a] = 0
        a += 1


def reset(platform, rom, seed=1, quirks=-1, font=0):
    """rom is the program as bytes, or an int n when the program (n bytes) has already
    been read into MEM at 0x200, which saves allocating a second copy of it.
    quirks is the Q_ flags to run with; -1 means the classic ones for the platform.
    font is one of the FONT_ constants."""
    if isinstance(rom, int):
        n = rom
        zero(MEM, 0, 0x200)
        zero(MEM, 0x200 + n, 65536)
    else:
        n = len(rom)
        zero(MEM, 0, 65536)
    zero(FB, 0, 8192)
    zero(V, 0, 16)
    zero(FLAGS, 0, 16)
    for i in range(20):
        R[i] = 0
    for i in range(64):         # a game that returns more often than it calls must not
        STK[i] = 0              # find the previous game's addresses
    for i in range(16):
        PAT[i] = 0x0F               # default beep: 500 Hz square wave
    f = _SMALL[font]
    MEM[_FA:_FA + len(f)] = f
    f = _BIG[font]
    MEM[_BA:_BA + len(f)] = f
    if not isinstance(rom, int):
        MEM[0x200:0x200 + n] = rom
    R[_PC] = 0x200
    R[_W] = 64
    R[_H] = 32
    R[_PL] = 1
    R[_PF] = platform
    R[_Q] = CLASSIC[platform] if quirks < 0 else quirks
    R[_PITCH] = 64
    R[_RNG] = (seed & 0xFFFF) or 1
    R[_DIRTY] = 1
    R[_MSK] = 0xFFFF if platform == XOCHIP or n > 3584 else 0xFFF


@micropython.viper
def scroll(nn: int):
    r = ptr32(R)
    fb = ptr8(FB)
    w = r[_W]
    h = r[_H]
    p = r[_PL]
    keep = 3 ^ p
    dx = 0
    dy = 0
    if nn == 0xFB:
        dx = 4
    elif nn == 0xFC:
        dx = -4
    elif nn & 0xF0 == 0xC0:
        dy = nn & 15
    else:
        dy = 0 - (nn & 15)
    # walk away from the direction of travel so sources are read before
    # they are overwritten
    back = dy > 0 or dx > 0
    j = 0
    total = w * h
    while j < total:
        o = total - 1 - j if back else j
        sx = o % w - dx
        sy = o // w - dy
        c = 0
        if sx >= 0 and sx < w and sy >= 0 and sy < h:
            c = fb[sy * w + sx] & p
        fb[o] = (fb[o] & keep) | c
        j += 1
    r[_DIRTY] = 1


@micropython.viper
def draw(op: int):
    r = ptr32(R)
    v = ptr8(V)
    fb = ptr8(FB)
    mem = ptr8(MEM)
    w = r[_W]
    h = r[_H]
    msk = r[_MSK]
    wrap = (r[_Q] & Q_CLIP) == 0
    x0 = v[(op >> 8) & 15] & (w - 1)
    y0 = v[(op >> 4) & 15] & (h - 1)
    n = op & 15
    wide = 0
    if n == 0 and r[_PF]:
        n = 16
        wide = 1
    a = r[_I]
    planes = r[_PL]
    hit = 0
    p = 1
    while p < 3:
        if planes & p:
            row = 0
            while row < n:
                bits = mem[a & msk] << 8
                a += 1
                if wide:
                    bits |= mem[a & msk]
                    a += 1
                y = y0 + row
                row += 1
                if y >= h:
                    if not wrap:
                        continue
                    y -= h
                base = y * w
                x = x0
                while bits:
                    if bits & 0x8000:
                        if x >= w:
                            if not wrap:
                                break
                            x -= w
                        o = base + x
                        c = fb[o]
                        if c & p:
                            hit = 1
                        fb[o] = c ^ p
                    bits = (bits << 1) & 0xFFFF
                    x += 1
        p <<= 1
    v[15] = hit
    r[_DIRTY] = 1


# NOTE: keep every viper function below 4 KB of machine code. MicroPython up
# to 1.26 mis-assembles longer conditional branches on ARM (upstream commit
# bd413d3d), which hangs the device. tools/vipercheck.py checks the limit, and it
# is why the opcode groups below are separate functions.

@micropython.viper
def alu(op: int):
    """8xy_ register arithmetic"""
    v = ptr8(V)
    x = (op >> 8) & 15
    f = op & 15
    a = v[x]
    b = v[(op >> 4) & 15]
    q = int(R[_Q])
    if f < 4:
        if f == 0:
            v[x] = b
            return
        if f == 1:
            v[x] = a | b
        elif f == 2:
            v[x] = a & b
        else:
            v[x] = a ^ b
        if q & Q_LOGIC:
            v[15] = 0
        return
    if f == 4:
        a = a + b
        c = a >> 8
    elif f == 5:
        c = 0
        if a >= b:
            c = 1
        a = a - b
    elif f == 6:
        if not q & Q_SHIFT:
            a = b
        c = a & 1
        a = a >> 1
    elif f == 7:
        c = 0
        if b >= a:
            c = 1
        a = b - a
    elif f == 14:
        if not q & Q_SHIFT:
            a = b
        c = a >> 7
        a = a << 1
    else:
        return
    if q & Q_VFORDER:
        v[15] = c
        v[x] = a        # the result is written last, so it wins when x is 15
    else:
        v[x] = a
        v[15] = c       # the flag is written last, so it wins when x is 15 (and vF as an operand still works)


@micropython.viper
def sys0(op: int) -> int:
    """00__ opcodes but 00EE (run() does that one). Returns 1 to end the frame."""
    r = ptr32(R)
    pf = r[_PF]
    nn = op & 255
    if op & 0x0F00:
        return 0            # 0nnn machine code call: ignored
    if nn == 0xE0:          # clear the selected planes
        fb = ptr8(FB)
        keep = 3 ^ r[_PL]
        o = r[_W] * r[_H]
        while o > 0:
            o -= 1
            fb[o] = fb[o] & keep
        r[_DIRTY] = 1
    elif pf:
        if nn == 0xFD:
            r[_SIG] = r[_SIG] | 1
            r[_PC] = r[_PC] - 2
            return 1
        if nn >= 0xFE:      # 00FE/00FF: low/high resolution, which clears the screen
            fb = ptr8(FB)
            r[_W] = 64 << (nn & 1)
            r[_H] = 32 << (nn & 1)
            o = 8192
            while o > 0:
                o -= 1
                fb[o] = 0
            r[_DIRTY] = 1
        elif nn == 0xFB or nn == 0xFC or nn & 0xF0 == 0xC0 or (pf == XOCHIP and nn & 0xF0 == 0xD0):
            scroll(nn)
    return 0


@micropython.viper
def misc(op: int) -> int:
    """Fx__ opcodes. Returns 1 to end the frame."""
    r = ptr32(R)
    v = ptr8(V)
    mem = ptr8(MEM)
    msk = r[_MSK]
    pf = r[_PF]
    i = r[_I]
    x = (op >> 8) & 15
    nn = op & 255
    if nn == 0x1E:
        r[_I] = (i + v[x]) & 0xFFFF
    elif nn == 0x07:
        v[x] = r[_DT]
    elif nn == 0x15:
        r[_DT] = v[x]
    elif nn == 0x65 or nn == 0x55:
        j = 0
        while j <= x:
            if nn == 0x55:
                mem[(i + j) & msk] = v[j]
            else:
                v[j] = mem[(i + j) & msk]
            j += 1
        if not r[_Q] & Q_LOADSTORE:
            r[_I] = (i + x + 1) & 0xFFFF
    elif nn == 0x29:
        r[_I] = _FA + (v[x] & 15) * 5
    elif nn == 0x33:
        a = v[x]
        mem[i & msk] = a // 100
        mem[(i + 1) & msk] = a // 10 % 10
        mem[(i + 2) & msk] = a % 10
    elif nn == 0x0A:        # wait for a key to be pressed and released
        keys = r[_KEYS]
        held = r[_WAIT]
        if held and not keys & (1 << (held - 1)):
            v[x] = held - 1
            r[_WAIT] = 0
            return 0
        if not held:
            j = 0
            while j < 16:
                if keys & (1 << j):
                    r[_WAIT] = j + 1
                    break
                j += 1
        r[_PC] = r[_PC] - 2
        return 1
    elif nn == 0x18:
        r[_ST] = v[x]
        r[_LOUD] = 0
        if v[x] > _BLIP:
            r[_LOUD] = 1
    elif pf:
        if nn == 0x30:
            r[_I] = _BA + (v[x] & 15) * 10
        elif nn == 0x75 or nn == 0x85:
            fl = ptr8(FLAGS)
            j = 0
            while j <= x:
                if nn == 0x75:
                    fl[j] = v[j]
                else:
                    v[j] = fl[j]
                j += 1
            if nn == 0x75:
                r[_SIG] = r[_SIG] | 2
        elif pf == XOCHIP:
            if op == 0xF000:
                pc = r[_PC]
                r[_I] = (mem[pc] << 8) | mem[(pc + 1) & msk]
                r[_PC] = (pc + 2) & msk
            elif nn == 0x01:
                r[_PL] = x & 3
            elif op == 0xF002:
                pat = ptr8(PAT)
                j = 0
                while j < 16:
                    pat[j] = mem[(i + j) & msk]
                    j += 1
                r[_SIG] = r[_SIG] | 4
            elif nn == 0x3A:
                r[_PITCH] = v[x]
                r[_SIG] = r[_SIG] | 4
    return 0


def frame(keys, n):
    """Run one 60 Hz frame of n instructions and return the event flags it raised.
    Plain bytecode (smaller than viper, and it runs once a frame); run() is the interpreter."""
    R[_KEYS] = keys
    if R[_DT]:
        R[_DT] -= 1
    if R[_ST]:
        R[_ST] -= 1
    run(n)
    sig = R[_SIG]
    R[_SIG] = 0
    return sig


@micropython.viper
def run(n: int):
    mem = ptr8(MEM)
    v = ptr8(V)
    r = ptr32(R)
    pc = r[_PC]
    i = r[_I]
    msk = r[_MSK]
    pf = r[_PF]
    e = 0               # instructions left when the frame ended early (idle count)
    w = -1              # instructions left at the first Fx07 that read a non-zero delay timer
    p = 0               # Fx07 reads of a non-zero delay timer this frame
    pace = 0            # see _PACE
    while n > 0:
        n -= 1
        op = (mem[pc] << 8) | mem[(pc + 1) & msk]
        pc = (pc + 2) & msk
        k = op >> 12
        x = (op >> 8) & 15
        nn = op & 255
        skip = 0
        if k == 6:
            v[x] = nn
        elif k == 7:
            v[x] = v[x] + nn
        elif k == 10:
            i = op & 0xFFF
        elif k == 3:
            skip = int(v[x] == nn)
        elif k == 4:
            skip = int(v[x] != nn)
        elif k == 1:
            t = op & 0xFFF
            if t == pc - 2:     # jump to self: nothing left to do this frame
                e = n
                n = 0
                pace = 1
            pc = t
        elif k == 13:
            r[_I] = i
            draw(op)
            if r[_Q] & Q_VBLANK:    # display wait
                e = n
                n = 0
                pace = 1
        elif k == 8:
            alu(op)
        elif k == 2:
            st = ptr16(STK)
            sp = r[_SP]
            st[sp] = pc
            r[_SP] = (sp + 1) & 63
            pc = op & 0xFFF
        elif k == 0:
            if op == 0x00EE:    # return
                st = ptr16(STK)
                t = (r[_SP] - 1) & 63
                r[_SP] = t
                pc = st[t]
                continue
            r[_PC] = pc
            if sys0(op):
                e = n
                n = 0
                pace = 1
            pc = r[_PC] & msk
        elif k == 15:
            r[_PC] = pc
            r[_I] = i
            if misc(op):
                e = n
                n = 0
                pace = 1
            elif nn == 7 and v[x] != 0:
                p += 1
                if w < 0:
                    w = n
            elif nn == 0x15 and v[x] != 0:
                pace = 1
            pc = r[_PC] & msk
            i = r[_I]
        elif k == 14:
            t = 0               # a register above 15 names no key, so it is never pressed (as in Octo)
            if v[x] < 16:
                t = (r[_KEYS] >> v[x]) & 1
            if nn == 0x9E:
                skip = t
            elif nn == 0xA1:
                skip = t ^ 1
        elif k == 9:
            skip = int(v[x] != v[(op >> 4) & 15])
        elif k == 5:
            t = op & 15
            if t == 0:
                skip = int(v[x] == v[(op >> 4) & 15])
            elif pf == XOCHIP and (t == 2 or t == 3):
                # 5xy2 / 5xy3: save or load vx..vy at I (either direction)
                y = (op >> 4) & 15
                d = 1
                if y < x:
                    d = -1
                a = i
                while True:
                    if t == 2:
                        mem[a & msk] = v[x]
                    else:
                        v[x] = mem[a & msk]
                    if x == y:
                        break
                    x += d
                    a += 1
        elif k == 11:
            if not r[_Q] & Q_JUMP:
                x = 0
            pc = ((op & 0xFFF) + v[x]) & msk
        else:                   # Cxnn: 16-bit xorshift
            t = r[_RNG]
            t ^= (t << 7) & 0xFFFF
            t ^= t >> 9
            t ^= (t << 8) & 0xFFFF
            r[_RNG] = t
            v[x] = t & nn
        if skip:
            # F000 nnnn is four bytes long and must be skipped whole
            if pf == XOCHIP and mem[pc] == 0xF0 and mem[(pc + 1) & msk] == 0:
                pc = (pc + 4) & msk
            else:
                pc = (pc + 2) & msk
    r[_PC] = pc
    r[_I] = i
    # Idle: the rest of the frame after it ended early, or after the game started polling a
    # running delay timer (two or more non-zero reads, so one read for animation doesn't count)
    if p > 1:
        e = w
        pace = 1
    r[_SPARE] = r[_SPARE] + e
    if pace:
        r[_PACE] = 1


def buzzing():
    """Should the bars show the buzz colour? Octo lights them while ST > 0 after its
    end-of-frame tick, which is ST > 1 here: this core ticks at the start of the next
    frame, and a one-tick sound is never lit. Short sounds (Fx18 with _BLIP or less,
    such as a jump) are heard but do not light the bars either: in Octo they are a
    flash too brief to see, here they would read as flicker."""
    return R[_ST] > 1 and R[_LOUD] != 0


@micropython.viper
def blit(dst):
    """Paint the whole 128x128 RGB565 buffer: FB on rows 32..95, and the letterbox
    bars above and below in the quiet colour (PAL[4]) or, while a sound is playing,
    the buzz colour (PAL[5]). See buzzing() for what counts as playing.
    Writes two pixels at a time (the left one in the low half of the word)."""
    s = ptr32(dst)
    fb = ptr8(FB)
    pal = ptr16(PAL)
    r = ptr32(R)
    c = pal[4]
    # Same rule as buzzing(), written out because this function is viper
    if r[_ST] > 1 and r[_LOUD]:
        c = pal[5]
    c |= c << 16
    o = 0
    while o < 2048:             # rows 0..31 and 96..127
        s[o] = c
        s[o + 6144] = c
        o += 1
    o = 0
    if r[_W] == 128:
        while o < 4096:
            s[o + 2048] = pal[fb[o << 1]] | pal[fb[(o << 1) + 1]] << 16
            o += 1
    else:
        d = 2048
        while o < 2048:         # each pixel twice across and twice down
            c = pal[fb[o]]
            c |= c << 16
            s[d] = c
            s[d + 64] = c
            o += 1
            d += 1
            if not o & 63:
                d += 64
