# Vibration checks ("vibration": true in a config). Runs inside the simulator, which has loaded c8app:
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_vibration.py <outdir> [micropython]
# The motor starts with the sound indicator (the bars turning bordersound), runs at least _PULSE frames
# so that short beeps can be felt, stops with the indicator otherwise, and is always off after a game.
import sys

motor = sys.modules['engine_io'].calls      # (us, intensity) of every rumble() call
FRAME = 16667
sound = Sound()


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
# a long sound: the motor runs exactly while the bars show bordersound (one tick less than the sound)
assert lengths(beeps((30, 60))) == [29], lengths(beeps((30, 60)))
# sounds that never light the bars never start the motor
assert lengths(beeps((1, 20), (2, 20))) == []
# short beeps are stretched to six frames, so they can be felt; seven ticks need no stretching
assert lengths(beeps((3, 20), (5, 20), (7, 20), (8, 20))) == [6, 6, 6, 7]
# a second beep while the first pulse still runs doesn't cut it short, or restart it once it is over
got = run(beeps((3, 5), (3, 20)), ON)
assert len(got) == 1 and 6 <= got[0][1] <= 8, got
# the colour of the bars doesn't matter, nor does an inaudible difference between the two
same = dict(ON, colors={'borderquiet': '#000000', 'bordersound': '#000000'})
assert [n for _, n in run(beeps((30, 60)), same)] == [29]
# the motor is only told about changes, not every frame
run(beeps((200, 250)), ON)
assert len(motor) <= 4, motor
# the game ends (00FD) in the middle of a sound, and in the middle of a stretched one
assert len(run(beeps((100, 10)), ON)) == 1
assert len(run(beeps((3, 4)), ON)) == 1

# holding MENU to quit in the middle of a sound stops it too
real_pad = pad
began = ticks_ms()


def pad():
    return 256 if ticks_diff(ticks_ms(), began) > 500 else 0


assert len(run(beeps((255, 250)), ON)) == 1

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
