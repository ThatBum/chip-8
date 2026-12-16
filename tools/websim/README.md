# Web simulator stand-in

The Thumby Color web simulator runs MicroPython compiled to WebAssembly, which cannot run viper or native
code or the device `.mpy` files. `tools/simbuild.py` makes a plain Python copy for it (`simbuild/CHIP-8/`,
`simbuild/CHIP-8-simulator.zip`), and these tools run that copy in a local build of the same thing under node.

    tools/websim/setup.sh ~/websim                      # emsdk + TinyCircuits MicroPython engine branch, webassembly port
    python3 tools/simbuild.py
    python3 tools/websim/games.py /tmp/ws
    MP_WEB=~/websim/mp-web/ports/webassembly/build-standard/micropython.mjs \
        node tools/websim/run.mjs simbuild/CHIP-8 /tmp/ws/game0.json /tmp/ws/out0
    python3 tools/websim/topng.py /tmp/ws/out0          # PNGs and sheet.png; fps.json has the frame rate

Button bits in the scripts are the engine's: A 1, B 2, up 4, down 8, left 16, right 32, L 64, R 128, menu 256.

The real simulator (December 2026) reports `MicroPython v1.18-3181.g5b729a9d5.dirty on 2025-01-24`. Its
engine is the 2025-01-24 commit (61bf0ca); the engine calls the copy uses (`engine.tick`, `engine_io` buttons,
`engine_draw.back_fb_data`) and the web hooks are the same there as in the engine branch this builds.

Speed: the plain Python core runs about 280,000 CHIP-8 instructions a second here, so a game holds 60 fps up to
a tickrate of about 4,000. Red October V (tickrate 10000, and it uses every cycle) runs at about 22 fps; at
tickrate 2000 it runs at 60 fps and its intro plays identically, frame for frame. The sound is off: the
simulator has no audio output.

`tests/test_portable.py` (the `portable` step of `check.sh`) checks the plain Python core against the device core.

run.mjs prints `PY ERROR NULL object` when the program first sleeps: node's `runPythonAsync` gives up on the
suspended call, but the program carries on and the run ends at the script's last frame as normal.
