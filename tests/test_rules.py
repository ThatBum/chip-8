# Core behaviors checked with tiny hand-made programs:
#   - EX9E/EXA1 with a register above 15 names no key: EX9E never skips, EXA1 always does (Octo's rule,
#     readme.md note 1).
#   - The small font lives at address 0 and the big one at 0x50, as in Octo. reset() clears the call stack.
#   - reset() with the ROM already in memory, as the app does it, equals reset() with the bytes.
#   - FX75/FX85 flag registers and their save signal; the perf counter registers behind IDLE.
#   micropython tests/test_rules.py <src dir>
import sys
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else 'src')
import c8core as core
import binascii


def run(rom, keys=0, pf=0, frames=2):
    core.reset(pf, bytes(rom), 1)
    for _ in range(frames):
        core.frame(keys, 20)
    return core.V[1], core.V[2]


for pf in (0, 1, 2):
    # V0 = N; EX9E; V1 = 1; then loop
    def ex9e(n): return [0x60, n, 0xE0, 0x9E, 0x61, 0x01, 0x12, 0x06]
    def exa1(n): return [0x60, n, 0xE0, 0xA1, 0x61, 0x01, 0x12, 0x06]
    assert run(ex9e(0x10), keys=0xFFFF, pf=pf)[0] == 1, (pf, 'EX9E with V0=16 must not skip even with every key down')
    assert run(exa1(0x10), keys=0xFFFF, pf=pf)[0] == 0, (pf, 'EXA1 with V0=16 must always skip')
    assert run(ex9e(0xFF), keys=0, pf=pf)[0] == 1, pf
    assert run(exa1(0xF5), keys=0, pf=pf)[0] == 0, pf
    # an ordinary key still works
    assert run(ex9e(0x05), keys=1 << 5, pf=pf)[0] == 0, (pf, 'EX9E key 5 down skips')
    assert run(ex9e(0x05), keys=0, pf=pf)[0] == 1, (pf, 'EX9E key 5 up does not skip')
    assert run(exa1(0x05), keys=0, pf=pf)[0] == 0, (pf, 'EXA1 key 5 up skips')
    assert run(exa1(0x00), keys=1, pf=pf)[0] == 1, (pf, 'EXA1 key 0 down does not skip')

    core.reset(pf, bytes([0x12, 0x00]), 1)
    assert bytes(core.MEM[0:5]) == b'\xf0\x90\x90\x90\xf0', (pf, 'small font "0" must be at address 0')
    assert bytes(core.MEM[5:10]) == b'\x20\x60\x20\x20\x70', (pf, 'glyph 1 follows it')
    # A000: I = 0, F029 with V0 = 0 gives I = 0 ; F130 with V1 = 0 gives the big font
    core.reset(pf, bytes([0x60, 0x00, 0xF0, 0x29, 0x12, 0x04]), 1)
    core.frame(0, 20)
    assert core.R[1] == 0, (pf, 'FX29 of digit 0 is address 0')
    if pf:
        core.reset(pf, bytes([0x60, 0x01, 0xF0, 0x30, 0x12, 0x04]), 1)
        core.frame(0, 20)
        assert core.R[1] == 0x50 + 10, (pf, 'FX30 of digit 1 is 10 bytes into the big font at 0x50', core.R[1])
    # reset() clears the call stack: a game that returns without a call (00EE first) must not
    # land on an address the previous game left there. 2208 calls 0x208, which spins.
    core.reset(pf, bytes([0x22, 0x08, 0x12, 0x02, 0, 0, 0, 0, 0x12, 0x08]), 1)
    core.frame(0, 20)
    assert core.STK[0] == 0x202, (pf, 'the call pushed its return address', core.STK[0])
    core.reset(pf, bytes([0x00, 0xEE]), 1)
    assert not any(core.STK), (pf, 'reset() leaves no old return addresses')
    core.frame(0, 1)
    assert core.R[0] == 0, (pf, '00EE with nothing pushed reads a cleared entry', core.R[0])
# reset() with the ROM already in memory (what the app does) gives exactly the machine that
# reset() with the bytes gives (what every other test does), for each sample game
import os
roms = (sys.argv[1] if len(sys.argv) > 1 else 'src') + '/roms'
for name in sorted(os.listdir(roms)):
    if name.endswith('.json'):
        continue
    with open(roms + '/' + name, 'rb') as f:
        data = f.read()
    for pf in (0, 1, 2):
        core.MEM[0x200:0x200 + len(data)] = data
        core.reset(pf, len(data), 99)
        a = (binascii.crc32(core.MEM), list(core.R), binascii.crc32(core.FB), bytes(core.V))
        core.reset(pf, data, 99)
        b = (binascii.crc32(core.MEM), list(core.R), binascii.crc32(core.FB), bytes(core.V))
        assert a == b, (name, pf)

# FX75 / FX85: the flag registers the app saves to foo.ch8.sav (S-CHIP and XO-CHIP only)
for pf in (1, 2):
    # V0..V2 = 7, 8, 9; F275 (save, raises signal 2); then clear V0..V2 and F285 (load)
    core.reset(pf, bytes([0x60, 7, 0x61, 8, 0x62, 9, 0xF2, 0x75, 0x60, 0, 0x61, 0, 0x62, 0, 0xF2, 0x85, 0x12, 0x10]), 1)
    sig = core.frame(0, 4)
    assert sig & 2 and bytes(core.FLAGS[:4]) == b'\x07\x08\x09\x00', (pf, 'F275 stores V0..V2 and signals', sig)
    assert core.frame(0, 20) & 2 == 0, (pf, 'F285 alone raises no save signal')
    assert bytes(core.V[:3]) == b'\x07\x08\x09', (pf, 'F285 loads them back')
    core.reset(pf, bytes([0x12, 0x00]), 1)
    assert not any(core.FLAGS), (pf, 'reset() clears the flags; the app loads the .sav after it')
core.reset(0, bytes([0x60, 7, 0xF0, 0x75, 0x12, 0x04]), 1)
assert core.frame(0, 4) & 2 == 0 and not any(core.FLAGS), 'CHIP-8 has no FX75'

# Perf counter registers (IDLE): R[18] is what the last frame had left over, R[19] says the game kept time
SPARE, PACE = 18, 19
for pf in (0, 1, 2):
    # busy loop: never idle, unpaced (N/A IDLE)
    core.reset(pf, bytes([0x70, 0x01, 0x12, 0x00]), 1, 0)
    for _ in range(5):
        core.frame(0, 100)
    assert core.R[SPARE] == 0 and core.R[PACE] == 0, (pf, 'busy loop', core.R[SPARE], core.R[PACE])
    # jump to self: the first instruction ends every frame, and only the last frame counts
    core.reset(pf, bytes([0x12, 0x00]), 1, 0)
    for _ in range(5):
        core.frame(0, 100)
    assert core.R[SPARE] == 99 and core.R[PACE] == 1, (pf, 'jump to self', core.R[SPARE], core.R[PACE])
    # DT := 30 then poll it until it runs out: idle, paced
    core.reset(pf, bytes([0x60, 30, 0xF0, 0x15, 0xF1, 0x07, 0x31, 0x00, 0x12, 0x04, 0x12, 0x00]), 1, 0)
    for _ in range(5):
        core.frame(0, 100)
    assert core.R[SPARE] > 0 and core.R[PACE] == 1, (pf, 'delay timer wait', core.R[SPARE], core.R[PACE])
    # vblank quirk: one sprite per frame ends the frame early: idle, paced
    core.reset(pf, bytes([0xD0, 0x01, 0x12, 0x00]), 1, core.Q_VBLANK)
    for _ in range(5):
        core.frame(0, 100)
    assert core.R[SPARE] > 0 and core.R[PACE] == 1, (pf, 'vblank', core.R[SPARE], core.R[PACE])
print('core rules checks passed')
