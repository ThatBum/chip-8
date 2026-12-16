# Octo differential testing

Runs every CHIP-8 Archive ROM in Octo's own emulator and in `src/c8core.py` with identical
scripted key presses, and compares the framebuffer CRC after every frame. See the verification record
in the project's `readme.md` for what it found.

These scripts are scratch tools: paths at the top of each file point at `/tmp/work/...`
(Octo checkout, CHIP-8 Archive checkout, and a work folder). Edit them first. The core comes from this
checkout's `src/` (or the `<src dir>` argument).

Setup (once):
1. `git clone https://github.com/JohnEarnest/Octo` (tested at 76f816c) and
   `git clone https://github.com/JohnEarnest/chip8Archive` (tested at 761e3ff).
2. Make a work folder with a `ref/` subfolder and copy `mode.json` into it.
3. `python3 keys.py <work>` writes the four input scripts `script0..3.txt` (1800 frames each).
4. `node octo_ref.js <Octo>/js/emulator.js <archive> <work>` writes `ref/<game>.json` (Octo's CRCs).
   It also writes `st_octo.json` (per-frame border state) and `info.json`.
5. `node extract_fonts.js <Octo>/js/emulator.js <this folder>/fonts.json` (the data for Octo's "fish" font, which the core does not have).

Using it:
- `micropython all.py <src dir>` lists every game that is not frame-exact in the mode chosen in `mode.json`.
- `micropython ours.py <src> <archive> <work>` scores every game in all three modes.
- `micropython one.py <src> <game> <mode 0|1|2> [quirks]` scores one game; `quirks` is the sum of c8core's `Q_` flags
  (1 shift, 2 loadstore, 4 clip, 8 jump, 16 logic, 32 vblank, 64 vforder) to run with instead of the platform's own.
- `bash trace.sh <game> <mode>`: first frame where CPU state or screen differs.
- `ONE=<game> STEP=1 FRAME=<n> node octo_ref.js ...` then `micropython istep.py <game> <mode> <n>`:
  per-instruction trace of one frame, to find the first differing instruction.
- `ONE=<game> FRAME=<n> node octo_ref.js ...` then `micropython fbdump.py <game> <mode> <n>` and
  `python3 cmp.py`: pixel and memory diff at one frame.

Pitfalls this harness hit (both are fixed in `octo_ref.js`; see readme.md, note 5):
- Octo's page ignores `enableXO: false`; honouring it truncated memory to 4 KB.
- Octo's default `importFlags` returns zeros; the real page keeps the flag registers between loads.
