# Two Octo behaviours the core follows on purpose (see readme.md, note 1):
#   - EX9E/EXA1 with a register above 15 names no key: EX9E never skips, EXA1 always does.
#   - The small font lives at address 0 and the big one at 0x50, as in Octo.
#   micropython tests/test_rules.py <src dir>
import sys
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else 'src')
import c8core as core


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
print('core rules checks passed')
