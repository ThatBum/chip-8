# CHIP-8 for the Thumby Color web simulator

This folder is a ready-to-run copy of CHIP-8 for the **Thumby Color web simulator**, for trying it out
without a Thumby Color. Nothing needs building.

- `CHIP-8-simulator.zip`: the whole `CHIP-8` folder in one download.
- `CHIP-8/`: the same files, unzipped.

Load the `CHIP-8` folder into the simulator and run its `main.py`. Five sample games are in `roms/`.

**This copy is for the simulator only.** It is plain Python, so it runs slower than the device version and
has no sound (the simulator has no audio). For the same reason the performance counter's FPS and CPU
figures (MENU, Perf counter) measure your browser, not a Thumby Color; IDLE is the same as on the device. For a real Thumby Color, use the device build: `CHIP-8.zip`
from this repository's Releases page, or CHIP-8 in the Thumby Color Arcade. The device build in turn does
not run in the simulator.

`tools/build.py` regenerates this folder every time it builds the device version, from the same source.
Don't edit the files here by hand.
