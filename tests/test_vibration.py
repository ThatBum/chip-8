# Vibration checks ("vibration": true in a config). Runs inside the simulator, which has loaded c8app:
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_vibration.py <outdir> [micropython]
# The motor runs only while the bars show bordersound: a tap (_TAP frames) for each sound of up to _SHORT
# ticks, a tap every _BEAT frames for longer ones. The menu's Vibration row turns it on or off, with one
# tap when it goes on, and it is always off after a game.
import sys

motor = sys.modules['engine_io'].calls      # (us, intensity) of every rumble() call
FRAME = 16667
sound = Sound()
_UP, _DOWN, _LEFT, _RIGHT, _A, _B, _MENU = 1, 2, 4, 8, 16, 32, 256      # c8app's own are compiled away


def run(code, cfg):
    """Plays a program that ends itself with 00FD. Returns [(start, length)] of the motor, in frames."""
    core.MEM[0x200:0x200 + len(code)] = bytes(code)
    del motor[:]
    began = ticks_us()
    play('test.ch8', (len(code), PLATFORMS.index('S-CHIP Modern'), cfg), sound)
    calls = [(round((t - began) / FRAME), v) for t, v in motor]
    out = []
    on = None
    for t, v in calls:
        if v and on is None:
            on = t
        elif not v and on is not None:
            out.append((on, t - on))
            on = None
    assert on is None, 'the motor is still running after the game'
    return out


def beeps(*pairs):
    """A program: for each (sound timer, frames to wait), beep and wait; then exit."""
    code = []
    for st, wait in pairs:
        at = 0x200 + len(code) + 8
        code += [0x60, st, 0xF0, 0x18, 0x61, wait, 0xF1, 0x15,
                 0xF2, 0x07, 0x32, 0x00, 0x10 | at >> 8, at & 255]
    return code + [0x00, 0xFD]


def lengths(code):
    return [n for _, n in run(code, {'vibration': True})]


ON = {'vibration': True}
# off unless the config says true (and only true, like the quirks)
for cfg in ({}, {'vibration': False}, {'vibration': 1}, {'vibration': 'true'}, {'vibration': None}):
    assert run(beeps((30, 60)), cfg) == [], cfg
# a long sound: 2 frames on, 2 off, for as long as the bars show bordersound (one tick less than the sound)
got = run(beeps((31, 60)), ON)
assert [t - got[0][0] for t, _ in got] == [0, 4, 8, 12, 16, 20, 24, 28] and [n for _, n in got] == [2] * 8, got
# sounds that never light the bars never start the motor
assert lengths(beeps((1, 20), (2, 20))) == []
# up to _SHORT ticks it is a single tap; from there on the taps repeat
assert lengths(beeps((3, 20))) == [2] and lengths(beeps((5, 20))) == [2] and lengths(beeps((10, 20))) == [2]
assert lengths(beeps((11, 20))) == [2, 2, 2] and lengths(beeps((15, 30))) == [2, 2, 2, 2]
# the lightning in An Evening to Die For: ten 5-tick beeps, 5 frames apart, each felt
storm = run(beeps(*[(5, 5)] * 10), ON)
assert [t - storm[0][0] for t, _ in storm] == list(range(0, 50, 5)) and [n for _, n in storm] == [2] * 10, storm
# a beep that starts while the last one still sounds gets its own tap, though the bars never go quiet
assert lengths(beeps((10, 6), (10, 6), (10, 20))) == [2, 2, 2]
# music sets the sound timer over and over: that keeps the rhythm, and is never a steady buzz
for st in (5, 16):
    got = run(beeps(*[(st, 1)] * 40), ON)
    gaps = [got[i + 1][0] - got[i][0] for i in range(len(got) - 1)]
    assert len(got) >= 7 and max(n for _, n in got) == 2 and min(gaps) >= 4 and max(gaps) <= 6, (st, got)
# a short sound that replaces a long one ends the rumble with one tap, and the other way round
assert lengths(beeps((100, 22), (10, 20))) == [2] * 7
assert lengths(beeps((10, 5), (16, 60))) == [2] * 5
# a sound cut off by the game (sound timer set to 0) stops the motor
assert lengths(beeps((100, 22), (0, 20))) == [2] * 6
# the color of the bars doesn't matter, nor does an inaudible difference between the two
same = dict(ON, colors={'borderquiet': '#000000', 'bordersound': '#000000'})
assert [n for _, n in run(beeps((31, 60)), same)] == [2] * 8
# the motor is only told about changes, not every frame: on and off for each tap, and off at the end
got = run(beeps((200, 250)), ON)
assert len(motor) == 2 * len(got) + 1, motor
# the game ends (00FD) in the middle of a sound, and in the middle of a tap
got = run(beeps((100, 5)), ON)
assert [t - got[0][0] for t, _ in got] == [0, 4], got          # the game ends one frame into the second tap
assert len(run(beeps((5, 1)), ON)) == 1

# The menu turns vibration on or off for this run of the game, whatever the config says.
# buttons: (from ms, to ms, mask) counted from the start of the game
buttons = []


def pad():
    t = ticks_diff(ticks_ms(), began)
    m = 0
    for a, b, mask in buttons:
        if a <= t < b:
            m |= mask
    return m


def keys(at, *masks):
    """Presses one button after another, 200 ms apart."""
    return [(at + 200 * i, at + 200 * i + 100, m) for i, m in enumerate(masks)]


def press(cfg, when):
    global began
    buttons[:] = when
    began = ticks_ms()
    # four sounds, about a second apart
    return len(run(beeps((10, 60), (10, 60), (10, 60), (10, 60)), cfg))


TOGGLE = (_MENU, _DOWN, _DOWN, _DOWN, _RIGHT, _MENU)
assert press({}, []) == 0 and press(ON, []) == 4
assert press({}, keys(300, *TOGGLE)) == 1 + 3, 'turned on after the first sound'
assert press(ON, keys(300, *TOGGLE)) == 1, 'turned off after the first sound'
assert press(ON, keys(300, *TOGGLE[:4] + (_LEFT, _RIGHT, _MENU))) == 1 + 4, 'off and on again'
assert press(ON, []) == 4, 'not remembered from the last game'

# turning it on in the menu gives one tap there and then, as long as a game's; turning it off gives none
silent = beeps((0, 200))


def taps(cfg, *masks):
    """[(ms since the start, ms on)] for each tap felt in a game that makes no sound."""
    global began
    buttons[:] = keys(300, *masks)
    began = ticks_ms()
    start = ticks_us()
    run(silent, cfg)
    calls = [((t - start) / 1000, v) for t, v in motor]
    return [(t, calls[i + 1][0] - t) for i, (t, v) in enumerate(calls) if v]


for cfg, masks, at in (({}, TOGGLE, (1100,)), (ON, TOGGLE, ()), (ON, TOGGLE[:5] + (_LEFT, _MENU), (1300,)),
                       ({}, TOGGLE[:5] + (_LEFT, _LEFT, _MENU), (1100, 1500)), ({}, TOGGLE[:4] + (_MENU,), ())):
    got = taps(cfg, *masks)
    assert len(got) == len(at), (cfg, masks, got)
    for (t, ms), want in zip(got, at):
        assert 0 <= t - want < 60 and 32 <= ms <= 34, (cfg, masks, got)
# holding the button down is one change, so one tap
buttons[:] = keys(300, *TOGGLE[:4]) + [(1100, 2500, _RIGHT)] + keys(2700, _MENU)
began = ticks_ms()
assert len(run(silent, {})) == 1, motor

# opening the menu in the middle of a sound stops the motor until the game goes on
buttons[:] = keys(500, _MENU) + keys(5000, _MENU)
began = ticks_ms()
got = run(beeps((255, 250)), ON)
t0 = [round((t - motor[0][0]) / 1000) for t, _ in motor]
assert max(b - a for a, b in zip(t0, t0[1:])) > 4000 and len(got) > 50, t0
# and so does quitting from it
buttons[:] = keys(500, _MENU, _UP, _A)
began = ticks_ms()
got = run(beeps((255, 250)), ON)
assert got and motor[-1][1] == 0 and len(got) < 15, got

# an error in the middle of a sound stops it on the way out of the program
real_frame = core.frame
frames = [0]


def broken_frame(keys, n):
    frames[0] += 1
    if frames[0] > 20:
        raise ValueError('test')
    return real_frame(keys, n)


pad = lambda: 0
picker = lambda games, sel: 0
scan = lambda: [('test', 'test', 'test.ch8')]


def details(title, name):
    code = bytes(beeps((255, 250)))
    core.MEM[0x200:0x200 + len(code)] = code
    core.frame = broken_frame
    return len(code), PLATFORMS.index('S-CHIP Modern'), ON


del motor[:]
try:
    main()
    assert False, 'the error should come through'
except ValueError:
    pass
core.frame = real_frame
assert motor[0][1] > 0 and motor[-1][1] == 0, motor
print('vibration checks passed')
