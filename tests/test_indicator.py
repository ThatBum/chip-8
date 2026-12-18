# Sound indicator checks. Runs inside the simulator, which has loaded c8app:
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_indicator.py <outdir> [micropython]
from array import array

buf = bytearray(32768)
Q, Z = 0x1234, 0xBEEF       # quiet and buzz marker colours


def bars():
    px = array('H', buf)
    top, bottom = set(px[:4096]), set(px[12288:])
    assert top == bottom and len(top) == 1, 'bars not uniform'
    return top.pop()


def run(pf, code, frames, ipf=20):
    """Returns (frames with ST > 0, frames with the buzz colour on screen)."""
    core.reset(pf, bytes(code), 1)
    core.PAL[4], core.PAL[5] = Q, Z
    sounding = buzzing = 0
    for _ in range(frames):
        core.frame(0, ipf)
        core.blit(buf)
        # Octo checks ST after its own end-of-frame tick. This core ticks at the start
        # of the next frame, so the same moment is "ST above 1" here. Sounds of two ticks
        # or less never light the bars.
        assert bars() == (Z if core.buzzing() else Q), 'bar colour does not follow buzzing()'
        assert core.buzzing() == (core.R[4] > 1 and core.R[17] != 0)
        sounding += core.R[4] > 0
        buzzing += bars() == Z
    return sounding, buzzing


# ST := 48, wait 120 frames on DT, repeat
beep = [0x60, 0x30, 0xF0, 0x18, 0x61, 0x78, 0xF1, 0x15, 0xF2, 0x07, 0x32, 0x00, 0x12, 0x08, 0x12, 0x00]
assert run(0, beep, 240) == (96, 94)
assert run(1, beep, 240) == (96, 94)


def blip(n):
    # ST := n, DT := 10, wait for DT to run out, repeat
    return [0x60, n, 0xF0, 0x18, 0x61, 0x0A, 0xF1, 0x15, 0xF2, 0x07, 0x32, 0x00, 0x12, 0x08, 0x12, 0x00]


for pf in (0, 1, 2):
    for n in (1, 2, 3, 4, 10):
        sounding, buzzing = run(pf, blip(n), 120)
        beeps = sounding // n
        assert sounding == beeps * n and beeps >= 8, (pf, n, sounding)
        # every tick of ST is heard, but the bars skip the last one (Octo's order),
        # and a sound of one or two ticks, like Skyward's jump, never lights them
        assert buzzing == (beeps * (n - 1) if n > 2 else 0), (pf, n, sounding, buzzing)

# a short sound set in the middle of a long one replaces it: the bars follow the new one
#   ST := 48, 5 frames later ST := 2
swap = [0x60, 0x30, 0xF0, 0x18, 0x61, 0x05, 0xF1, 0x15, 0xF2, 0x07, 0x32, 0x00, 0x12, 0x08,
        0x60, 0x02, 0xF0, 0x18, 0x12, 0x12]
for pf in (0, 1, 2):
    sounding, buzzing = run(pf, swap, 20)
    assert (sounding, buzzing) == (7, 5), (pf, sounding, buzzing)   # 5 frames of the long sound, then 2 unlit ticks

# XO-CHIP: an all-zero (inaudible) pattern and a moving pitch change nothing
#   i := 0x300 (zeros), audio, then keep writing the pitch register while ST runs
xo = [0xA3, 0x00, 0xF0, 0x02, 0x60, 0x30, 0xF0, 0x18, 0x71, 0x07, 0xF1, 0x3A, 0x12, 0x08]
assert run(2, xo, 120) == (48, 47)
# pitch/pattern writes with ST == 0 never light the bars
assert run(2, [0xA2, 0x00, 0xF0, 0x02, 0x71, 0x07, 0xF1, 0x3A, 0x12, 0x00], 60) == (0, 0)


def rgb(h):
    v = int(h, 16)
    return (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


def palette(cfg, pf):
    set_palette(cfg, pf)
    return list(core.PAL)


names = ('background', 'foreground', 'foreground2', 'foreground3', 'borderquiet', 'bordersound')
defaults = [rgb(c) for c in ('996600', 'FFCC00', 'FF6600', '662200', '000000', 'FFAA00')]   # Octo Classic
six = ['#112233', '#445566', '#778899', '#AABBCC', '#00FF00', '#0000FF']
full = [rgb(c[1:]) for c in six]
colors = dict(zip(names, six))
for pf in (0, 1, 2):
    assert palette({}, pf) == defaults
    want = full if pf == 2 else full[:2] + defaults[2:4] + full[4:]
    assert palette({'colors': colors}, pf) == want
    # any single colour can be given on its own
    for i, name in enumerate(names):
        want = list(defaults)
        if pf == 2 or i not in (2, 3):
            want[i] = full[i]
        assert palette({'colors': {name: six[i]}}, pf) == want, name
    # bad values, unknown names and the old list form fall back to the defaults
    bad = {'background': 'bad', 'foreground': 5, 'foreground2': None, 'foreground3': '', 'borderquiet': '#12'}
    assert palette({'colors': bad}, pf) == defaults
    assert palette({'colors': {'fill3': '#00FF00'}}, pf) == defaults
    assert palette({'colors': six}, pf) == defaults
    # the names from before the rename mean nothing now
    old = {'bg': '#112233', 'fill1': '#445566', 'fill2': '#778899', 'blend': '#AABBCC', 'quiet': '#00FF00',
           'buzz': '#0000FF', 'bitplane0': '#445566', 'bitplane1': '#778899', 'bitplane0+1': '#AABBCC',
           'quietcolor': '#00FF00', 'buzzcolor': '#0000FF', 'border': '#00FF00', 'foreground1': '#445566'}
    assert palette({'colors': old}, pf) == defaults
# set_palette returns the config's colours only when it gave a valid one (for the Fn mode palette list)
assert set_palette({}, 2) is None
assert set_palette({'colors': {'fill3': '#00FF00'}}, 2) is None
assert set_palette({'colors': {'foreground2': '#00FF00'}}, 0) is None     # ignored outside XO-CHIP
got = set_palette({'colors': {'background': '#112233'}}, 0)
assert got[0] == 0x112233 and got[1:] == list(PALETTES[0][1][1:]), got
assert len(PALETTES) == 6 and PALETTES[0][0] == 'Octo Classic'
print('indicator checks passed')
