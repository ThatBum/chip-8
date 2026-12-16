# The four fonts: what is in memory after reset, and where Fx29 / Fx30 point.
#   micropython tests/test_fonts.py <src dir>
import sys
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else 'src')
import c8core as core

# first row of glyph 1 and the whole of glyph 0, for the small and the big font of each style
SMALL = {core.FONT_OCTO: (b'\xf0\x90\x90\x90\xf0', b'\x20\x60\x20\x20\x70'),
         core.FONT_VIP: (b'\xf0\x90\x90\x90\xf0', b'\x60\x20\x20\x20\x70'),
         core.FONT_HP48: (b'\xf0\x90\x90\x90\xf0', b'\x20\x60\x20\x20\x70'),
         core.FONT_FISH: (b'\x60\xa0\xa0\xa0\xc0', b'\x40\xc0\x40\x40\xe0')}
BIG = {core.FONT_OCTO: (b'\xff\xff\xc3\xc3\xc3\xc3\xc3\xc3\xff\xff', b'\x18\x78\x78\x18\x18\x18\x18\x18\xff\xff',
                        b'\xff\xff\xc0\xc0\xff\xff\xc0\xc0\xc0\xc0'),
       core.FONT_VIP: (bytes(10), bytes(10), bytes(10)),
       core.FONT_HP48: (b'\x3c\x7e\xe7\xc3\xc3\xc3\xc3\xe7\x7e\x3c', b'\x18\x38\x58\x18\x18\x18\x18\x18\x18\x3c',
                        bytes(10)),
       core.FONT_FISH: (b'\x7c\xc6\xce\xde\xd6\xf6\xe6\xc6\x7c\x00', b'\x10\x30\xf0\x30\x30\x30\x30\x30\xfc\x00',
                        b'\xfe\x66\x62\x64\x7c\x64\x60\x60\xf0\x00')}
# V0 = 1 then Fx29 / Fx30 with x = 0, V1 = 0xF1 (only the low nibble counts), V2 = 15
ROM = bytes([0x60, 0x01, 0xF0, 0x29, 0x80, 0x00, 0xA3, 0x00, 0x12, 0x00])
for pf in (0, 1, 2):
    for font in range(4):
        core.reset(pf, ROM, 1, -1, font)
        s0, s1 = SMALL[font]
        assert bytes(core.MEM[0:5]) == s0 and bytes(core.MEM[5:10]) == s1, ('small', pf, font)
        assert len(core.MEM) == 65536
        b0, b1, bf = BIG[font]
        assert bytes(core.MEM[0x50:0x5A]) == b0 and bytes(core.MEM[0x5A:0x64]) == b1, ('big', pf, font)
        assert bytes(core.MEM[0x50 + 150:0x50 + 160]) == bf, ('big F', pf, font)
        assert bytes(core.MEM[0x50 + 160:0x50 + 164]) == bytes(4), 'nothing after the big font'
    # the default font is Octo's
    core.reset(pf, ROM, 1)
    assert bytes(core.MEM[5:10]) == SMALL[core.FONT_OCTO][1]

# Fx29 / Fx30 point at the glyph for the low nibble of VX


def point(op, vx, pf):
    core.reset(pf, bytes([0x60, vx, op >> 8, op & 255, 0x12, 0x04]), 1)
    core.frame(0, 3)
    return core.R[1]


for pf in (0, 1, 2):
    for vx in (0, 1, 9, 15, 0x1F, 0xF1):
        assert point(0xF029, vx, pf) == (vx & 15) * 5, ('fx29', pf, vx)
for pf in (1, 2):
    for vx in (0, 1, 9, 15, 0xF1):
        assert point(0xF030, vx, pf) == 0x50 + (vx & 15) * 10, ('fx30', pf, vx)
assert point(0xF030, 3, 0) == 0, 'CHIP-8 has no Fx30'
print('font checks passed')
