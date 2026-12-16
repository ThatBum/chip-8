# Each of the seven quirk flags, in both states, on all three instruction sets, with tiny hand-made programs;
# and the quirks a platform starts with when none are given.
#   micropython tests/test_quirks.py <src dir>
import sys
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else 'src')
import c8core as core

Q = {'shift': core.Q_SHIFT, 'loadstore': core.Q_LOADSTORE, 'clip': core.Q_CLIP, 'jump': core.Q_JUMP,
     'logic': core.Q_LOGIC, 'vblank': core.Q_VBLANK, 'vforder': core.Q_VFORDER}


def run(rom, quirks, pf, frames=3, ipf=20):
    core.reset(pf, bytes(rom), 1, quirks)
    for _ in range(frames):
        core.frame(0, ipf)


def prog(*words):
    out = []
    for w in words:
        out += [w >> 8, w & 255]
    return out


def each(check):
    """check(pf, flag set?) is run for every platform with the flag clear and set."""
    for pf in (0, 1, 2):
        for on in (False, True):
            check(pf, on)


def q(name, on):
    return Q[name] if on else 0

# shift: V0 = 0x80, V1 = 3; 8016 then 801E (shifted in two separate programs)


def t_shift(pf, on):
    run(prog(0x6080, 0x6103, 0x8016, 0x1208), q('shift', on), pf)
    assert (core.V[0], core.V[15]) == ((0x40, 0) if on else (1, 1)), ('shr', pf, on, core.V[0], core.V[15])
    run(prog(0x6080, 0x6103, 0x801E, 0x1208), q('shift', on), pf)
    assert (core.V[0], core.V[15]) == ((0, 1) if on else (6, 0)), ('shl', pf, on, core.V[0], core.V[15])


each(t_shift)

# loadstore: A300 F265 / F255 leave I at 0x300 when the flag is set, 0x303 when clear


def t_ls(pf, on):
    for op in (0xF265, 0xF255):
        run(prog(0xA300, op, 0x1204), q('loadstore', on), pf)
        assert core.R[1] == (0x300 if on else 0x303), ('loadstore', hex(op), pf, on, hex(core.R[1]))


each(t_ls)

# clip: draw 0xFF at x = 62 on the 64 wide screen; clipped leaves 2 pixels, wrapped lights 8


def t_clip(pf, on):
    run(prog(0x603E, 0x6100, 0xA20A, 0xD011, 0x1208) + [0xFF], q('clip', on), pf)
    lit = sum(1 for i in range(64) if core.FB[i])
    assert lit == (2 if on else 8), ('clip', pf, on, lit)


each(t_clip)

# jump: V0 = 4, V2 = 8, B230. Clear lands on 0x234 (V0), set on 0x238 (V2, the top digit of 230 is 2)


def t_jump(pf, on):
    rom = prog(0x6004, 0x6208, 0xB230) + [0] * 0x3A
    rom[0x34:0x38] = prog(0x6B01, 0x1234)
    rom[0x38:0x3C] = prog(0x6C01, 0x1238)
    run(rom, q('jump', on), pf)
    assert (core.V[11], core.V[12]) == ((0, 1) if on else (1, 0)), ('jump', pf, on, core.V[11], core.V[12])


each(t_jump)

# logic: V0 | V1 with VF = 1 beforehand; set clears VF, clear leaves it. Same for AND and XOR.


def t_logic(pf, on):
    for op in (0x8011, 0x8012, 0x8013):
        run(prog(0x6F01, 0x6001, 0x6102, op, 0x1208), q('logic', on), pf)
        assert core.V[15] == (0 if on else 1), ('logic', hex(op), pf, on, core.V[15])


each(t_logic)

# vblank: a loop of draw, V1 += 1. After two frames the display wait has allowed one pass, without it many.


def t_vblank(pf, on):
    run(prog(0xA20C, 0xD001, 0x7101, 0x1202) + [0, 0, 0, 0, 0xFF], q('vblank', on), pf, frames=2)
    assert (core.V[1] == 1) if on else (core.V[1] > 4), ('vblank', pf, on, core.V[1])


each(t_vblank)

# vforder: VF = VF + V1 writes the result 8 and the carry 0 to VF. The flag wins when clear, the result when set.


def t_vf(pf, on):
    for op, want in ((0x8F14, 8), (0x8F15, 2)):
        run(prog(0x6F05, 0x6103, op, 0x1208), q('vforder', on), pf)
        flag = 0 if op == 0x8F14 else 1          # no carry for the add; no borrow for 5 - 3 so the flag is 1
        assert core.V[15] == (want if on else flag), ('vforder', hex(op), pf, on, core.V[15])


each(t_vf)

# a platform with no quirks given starts with the original interpreter's
assert core.CLASSIC == (core.Q_CLIP | core.Q_LOGIC | core.Q_VBLANK,
                        core.Q_SHIFT | core.Q_LOADSTORE | core.Q_CLIP | core.Q_JUMP, 0)
for pf in (0, 1, 2):
    core.reset(pf, bytes([0x12, 0x00]), 1)
    assert core.R[16] == core.CLASSIC[pf], (pf, core.R[16])
    core.reset(pf, bytes([0x12, 0x00]), 1, 0)
    assert core.R[16] == 0, 'explicit quirks of 0 means every flag clear'
print('quirk checks passed')
