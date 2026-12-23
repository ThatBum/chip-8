#!/usr/bin/env python3
"""Runs the app's simulator script on emulated ARM with the real compiled files, then compares the
screenshots and log with the same script run on desktop MicroPython from source.

usage: run_app.py <firmware.elf> <dist folder with c8app.mpy, c8core.mpy> <source tree> <script> <outdir>
         [micropython] [engine repo]
The roms/ folder of the dist folder is used for both runs. The one change made to c8app.mpy is the
address it reads the buttons from (0xD0000000, the RP2350's GPIO_IN), which is pointed at RAM the
simulator writes the button state to, as the desktop simulator does with the source."""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board  # noqa: E402

BUTTONS = 0x20000000        # free RAM on mps2-an386 (SSRAM2)
TAIL = r'''
import uctypes
SIO = uctypes.struct(%d, {'v': (uctypes.ARRAY | 0, uctypes.INT32 | 2)}).v
SIO[0], SIO[1] = 0, -1
os.chdir(home)
sys.path.insert(0, '')
try:
    import c8test as c8app          # under that name importing doesn't start main()
    g = c8app.__dict__              # sim.py's name for the app's globals
    if script_path.endswith('.py'):
        exec(open(script_path).read(), g)
    else:
        c8app.main()
except SystemExit:
    pass
note('game frames: quiet %%d, buzz %%d' %% tuple(indicator))
log.close()
''' % BUTTONS


def patched_app(data):
    old = b'%d' % 0xD0000000
    new = b'%0*d' % (len(old), BUTTONS)
    assert data.count(old) == 1, 'button address not found once in c8app.mpy'
    return data.replace(old, new)


def arm_sim(src_tree):
    sim = open(os.path.join(src_tree, 'tests/sim/sim.py')).read()
    i = sim.index("src = open(home + '/c8app.py').read()")
    return sim[:i] + TAIL


def main():
    elf, dist, src_tree, script, out = sys.argv[1:6]
    mpy = sys.argv[6] if len(sys.argv) > 6 else 'micropython'
    engine = sys.argv[7] if len(sys.argv) > 7 else os.environ['ENGINE']
    arm_out, desk_out = os.path.join(out, 'arm'), os.path.join(out, 'desktop')
    for d in (arm_out, desk_out):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)

    # desktop: the source files, with the dist folder's roms
    inst = os.path.join(out, 'inst')
    shutil.rmtree(inst, ignore_errors=True)
    shutil.copytree(os.path.join(dist, 'roms'), os.path.join(inst, 'roms'))
    for m in ('c8app.py', 'c8core.py'):
        shutil.copy(os.path.join(src_tree, 'src', m), inst)
    subprocess.run([sys.executable, os.path.join(src_tree, 'tests/run_sim.py'), engine, inst, script, desk_out, mpy],
                   check=True, stdout=subprocess.DEVNULL)

    # ARM: the compiled files
    with board.Board(elf) as b:
        b.put('/inst/c8test.mpy', patched_app(open(os.path.join(dist, 'c8app.mpy'), 'rb').read()))
        b.put('/inst/c8core.mpy', open(os.path.join(dist, 'c8core.mpy'), 'rb').read())
        for name in sorted(os.listdir(os.path.join(dist, 'roms'))):
            b.put('/inst/roms/' + name, open(os.path.join(dist, 'roms', name), 'rb').read())
        b.put('/sim.py', arm_sim(src_tree).encode())
        b.put('/script', open(script, 'rb').read())
        b.put('/font.bin', open(os.path.join(desk_out, 'font.bin'), 'rb').read())
        b.mkdirs('/out')
        name = '/script.py' if script.endswith('.py') else '/script'
        if name != '/script':
            b.run("import os\nos.rename('/script', '/script.py')")
        o, e = b.exec("import sys\nsys.argv.clear()\nsys.argv.extend(['sim', '/inst', %r, '/out', '/font.bin'])\n"
                      "exec(open('/sim.py').read(), {'__name__': '__main__'})" % name)
        if o.strip():
            print(o.strip())
        if e:
            print('ARM run failed:', e)
        for f in b.listdir('/out'):
            open(os.path.join(arm_out, f), 'wb').write(b.get('/out/' + f))

    # compare
    shots = sorted(f for f in os.listdir(desk_out) if f.endswith('.raw'))
    same = [f for f in shots if os.path.exists(os.path.join(arm_out, f))
            and open(os.path.join(arm_out, f), 'rb').read() == open(os.path.join(desk_out, f), 'rb').read()]
    logs = [re.sub(r'\r', '', open(os.path.join(d, 'log.txt')).read()) for d in (desk_out, arm_out)]
    print('%s: %d of %d screenshots identical, log %s' % (
        os.path.basename(script), len(same), len(shots), 'identical' if logs[0] == logs[1] else 'DIFFERS'))
    for f in shots:
        if f not in same:
            print('  differs:', f)
    if logs[0] != logs[1]:
        import difflib
        diff = difflib.unified_diff(logs[0].splitlines(True), logs[1].splitlines(True), 'desktop', 'arm')
        print(''.join(list(diff)[:40]))
    sys.exit(0 if len(same) == len(shots) and logs[0] == logs[1] and not e else 1)


if __name__ == '__main__':
    main()
