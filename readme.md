# CHIP-8 / S-CHIP / XO-CHIP for the Thumby Color

An interpreter for the Thumby Color (RP2350, MicroPython + the Tiny Game Engine, as run by stock
firmware and Thumby One). ROM picker, details page, per-game config files, favorites, XO-CHIP audio, optional vibration.
The device-side user documentation is `src/readme.txt`; this file is for whoever works on the code.

## Layout

| Path | What |
|---|---|
| `src/c8core.py` | The interpreter. No hardware access, so it also runs under desktop MicroPython. Viper for the hot paths. |
| `src/c8app.py` | Everything else: buttons, menus, config files, favorites, audio, game loop. Plain bytecode, because it is not speed critical and bytecode is much smaller on disk (under 10 KB against 31 KB with `@native`), apart from three small viper functions (buttons, key mapping, sound pattern). |
| `src/main.py` | A two-line header comment and `import c8app`: importing `c8app` starts the program (the tests import it as `c8test`, which doesn't). The launchers set the working directory and `sys.path`. |
| `src/readme.txt`, `src/settings.txt`, `icon.bmp` | Shipped next to the program. |
| `src/arcade_description.txt`, `src/arcade_title_video.mp4` | The Thumby Color Arcade listing and its 1024x1024 title video. Only go into the Arcade submission: the build leaves them out of `dist/CHIP-8/`, `CHIP-8.zip` and `simbuild/`, and the video out of the source zip. |
| `tools/build.py` | Compiles `c8app.mpy` and `c8core.mpy`, builds `dist/CHIP-8/` and the zips, then runs `tools/simbuild.py`. |
| `license.txt` | MIT licence. The build copies it into the device folder and the source zip. |
| `tools/vipercheck.py` | Fails if a viper/native function reaches 4 KB of machine code. |
| `tools/octo_diff/` | Compares every CHIP-8 Archive game frame by frame against Octo. See its README. |
| `tools/simbuild.py` | Builds `simbuild/CHIP-8/` and `simbuild/CHIP-8-simulator.zip`, a plain Python copy for the Thumby Color web simulator (no viper, buttons through `engine_io`, no sound). The device build is unaffected. |
| `simbuild/` | The committed, ready-to-run web simulator copy (see its README). Generated: don't edit by hand. |
| `tools/websim/` | Runs that copy in a local WebAssembly build of MicroPython and the engine, with screenshots and frame rates. See its README. |
| `tools/armemu/` | Runs the compiled `.mpy` files on an emulated Cortex-M4F and compares with desktop. See its README. |
| `tests/` | Test suite runner, simulator, tests. `check.sh` (project root) runs them all. |
| `src/roms/` | The five sample games with their config files, one per platform. They ship in the device folder's `roms/` and the simulator tests use them. |

## Build and install

```
pip install mpy-cross==1.24.0.post2 pillow
python3 tools/build.py        # -> dist/CHIP-8/, CHIP-8.zip, chip8-thumby-source.zip, and simbuild/
python3 tools/simbuild.py     # -> simbuild/ alone (web simulator copy)
```

`simbuild/` is committed so people without a Thumby Color can try the simulator copy without building it.
The build regenerates it from the same source every time (its zip has fixed timestamps, so it only changes
when its contents do): commit it along with every source change.

Copy the `CHIP-8` folder to the device. Put ROMs (`.ch8 .sc8 .xo8 .c8`) and their `.json` files in its
`roms/` folder. When upgrading from a version that shipped `c8core.py`, delete it: a `.py` file is
imported in preference to a `.mpy` of the same name.

The `.mpy` files must match the firmware: Thumby Color firmware (MicroPython 1.24 preview) loads format 6.3 for
`armv7emsp`, which is what mpy-cross 1.24 writes. Native and viper code in them is tied to that architecture.

## Checks

```
MPY=/path/to/micropython ENGINE=/path/to/TinyCircuits-Tiny-Game-Engine SUITE=/path/to/chip8-test-suite ./check.sh
./check.sh suite favorites          # or only some steps
```

Steps: `vipercheck`, `build`, `files`, `suite`, `indicator`, `vibration`, `favorites`, `favtour`, `fntour`, `config`, `rules`, `quirks`, `fonts`, `romlist`, `tour`, `portable`. The header of
`check.sh` says what each one covers and which script it runs; each of those scripts can be run on its own.

- **Simulator** (`tests/sim/sim.py`, driven by `tests/run_sim.py`): runs the real `c8app.py` on desktop MicroPython with
  fake engine modules, a virtual clock, scripted buttons and screen captures. It starts the app the way the launcher does
  (working directory = the folder, `''` on `sys.path`). A script ending in `.py` is a test and runs with `c8app`'s
  globals. `C8_HEAP` sets the heap size (default 4M).
- **Test suite**: Timendus' chip8-test-suite on all three platforms, compared with the reference pictures. The two
  XO-CHIP scrolling pages have no reference; the runner says where the screenshots are.
- Not in `check.sh`: `tools/armemu/` runs the real `.mpy` files on an emulated Cortex-M4F (QEMU), built from ThumbyOne's
  MicroPython slot and from the stock TinyCircuits firmware's MicroPython, and compares the core and the app with the desktop.
  Nothing here has been verified against the real firmware's launcher except by the maintainer on a device.

## How it works

### Platforms and quirks
`platform` in a config is `CHIP-8 Classic`, `CHIP-8 Modern`, `S-CHIP Classic`, `S-CHIP Modern` or `XO-CHIP` (case, spaces and
hyphens do not matter; there are no shorter aliases). Without one
(AUTO), `c8core.detect()` follows the program flow from 0x200 looking for extension opcodes and picks CHIP-8 Classic,
S-CHIP Modern or XO-CHIP. It cannot tell Modern from Classic, so Classic is the default for CHIP-8 and Modern for S-CHIP; the config says when a game wants the other one.

The platform is two things. The instruction set (`pf` in the core: CHIP-8, S-CHIP or XO-CHIP) decides which opcodes exist, the
resolution (the picture is drawn at 2x while the screen is 64x32 and 1x at 128x64, whatever the platform), memory size (64 KB for XO-CHIP, or any ROM over 3584 bytes), the 16x16
sprite and the audio. The seven quirks, named and defined as in Octo, are flags in `R[_Q]` that the platform sets and a config
can override with `"quirks": {"shift": true, ...}`:

| Octo option (true means) | CHIP-8 Classic | CHIP-8 Modern | S-CHIP Classic | S-CHIP Modern | XO-CHIP |
|---|---|---|---|---|---|
| `shift`: `8xy6`/`8xyE` shift VX in place | | | yes | | |
| `loadstore`: `FX55`/`FX65` leave `I` alone | | | yes | | |
| `clip`: sprites clip at the edge (else wrap) | yes | | yes | | |
| `jump`: `Bnnn` jumps to NNN + VX | | | yes | | |
| `logic`: `8xy1-3` reset VF | yes | | | | |
| `vblank`: draw waits for the frame (one draw per frame) | yes | | | | |
| `vforder`: result beats the flag when VF is the target | | | | | |

Classic is the original machine (COSMAC VIP, HP 48); Modern and XO-CHIP are Octo's defaults. The two instruction sets that
Octo calls `schip` and `xochip` differ in nothing but extra opcodes, which is why S-CHIP Modern and XO-CHIP share a column.
Other things that differ by instruction set:

| | CHIP-8 | S-CHIP | XO-CHIP |
|---|---|---|---|
| Resolution | 64x32 only | 64x32, 128x64 after `00FF` | same as S-CHIP |
| Memory | 4 KB addressable (64 KB if the ROM is over 3584 bytes) | same | 64 KB |
| Extras | | scroll, hires, flag registers | planes, `F000`, audio, scroll up |

The font is at address 0 (big font at 0x50), and which one is loaded is the `font` config value: `octo`, `vip`, `hp48` or `fish`
(Octo's `octo`, `vip`, `schip` and `fish` styles; `hp48` is Octo's small font with the HP 48's big digits). The default follows the
platform: `vip` for CHIP-8 Classic, `hp48` for S-CHIP Classic, `octo` for the rest. `vip` has no big font, `hp48` has digits only.
The tables are Octo's. The quirk names in config are Octo's without the "Quirks" suffix, and the colour names are `background`, `foreground`,
`foreground2`, `foreground3`, `borderquiet` and `bordersound`. `EX9E`/`EXA1` with a register above 15 never see a key pressed, as in Octo.
The games that need quirk overrides or the fish font are listed in `src/settings.txt` (the games that need a platform, quirks or a font).
`tests/test_quirks.py` checks every flag in both states on all three instruction sets and `tests/test_fonts.py` the fonts.

### Frame loop
60 frames/s. Each frame: decrement `DT` and `ST`, run `tickrate` instructions (by platform: CHIP-8 Classic 15, CHIP-8 Modern 15, S-CHIP Classic 30, S-CHIP Modern 100, XO-CHIP 1000, unless the config says otherwise),
repaint if the picture changed or the sound indicator did. `Fx0A` latches a key and completes on release. The random
generator is a 16-bit xorshift.

### Sound
Audio goes by DMA straight to the speaker's PWM compare register (slice 3, `0x400A8048`), paced by DMA timer 0, looping
the 128-bit XO-CHIP pattern at 8 samples per bit; the pitch register sets the timer ratio. It plays while `ST > 0`.
`pack_ctrl` needs `chain_to` set to the channel's own number, because the 1.24 default puts it in the wrong bits on the RP2350.

The letterbox bars show `bordersound` while `ST > 1` and `borderquiet` otherwise. That is Octo's behaviour: it checks the sound
timer after its end-of-frame tick, and this core ticks at the start of the next frame, so a one-tick blip (`buzzer := 1`)
is heard but never lights the bars. Going beyond Octo, a sound set to two ticks or less (`_BLIP` in `c8core.py`, via `core.buzzing()`)
does not light them either: Octo's one-frame flash from such a sound (Skyward's jump) is too brief to see in a browser, but on
the device it reads as flicker. Of the 40 Archive games that make sound in the scripted runs, only Skyward, Red October, Knight, the three
Kesha games and (one flash) Knumber Knower are affected; they lose their two-tick flashes and no other sound changes.

### Vibration
With `"vibration": true` in a config, the motor (`engine_io.rumble()`) runs only while the bars show `bordersound`, whatever
colour that is. A sound of up to `_SHORT` (10) ticks gives a tap of `_TAP` (2) frames at the start, so frequent effects (a dot
eaten in Blinky) feel like a phone's key press; a longer one gives such a tap every `_BEAT` (4) frames until the bars go quiet, a
pulsing rumble instead of a steady buzz. The idea came from the lightning in An Evening to Die For, which beeps for 5 ticks every
5 frames. Each new sound counts, also one that starts before the last has ended, but taps are never closer than `_BEAT`. In scripted
runs of the Archive games the sounds fall into two groups, 3 to 10 ticks and 15 or more.
The setting is off by default: XO-CHIP music keeps the sound timer running, so those games (the Jub8 songs, Sk8, Super Octo
Track XO) would vibrate without a break. The motor is switched off when a game ends and, in case of an error, when the
program does. Volume does not affect it. How it feels can only be checked on a device.

### Config files
`foo.ch8` is described by `foo.ch8.json` (format in `src/readme.txt`). The details page shows the platform and `desc`.
Convention for descriptions (used for the sample ROMs): first line `By <authors>, released <date>`, then the description,
and the controls last, in Thumby buttons. S-CHIP flag registers are saved to `foo.ch8.sav`, at most once a second.

### Favorites
`B` toggles a favorite in the picker and on the details page. They are kept in `c8app.sav` in the program's folder, one
ROM file name per line, sorted first (in yellow) and alphabetically within each group. At startup the list is read and any
ROM that is missing, unreadable or an invalid size is dropped, and the file rewritten. Damaged lines are dropped the same way.

### Memory
The heap is small and MicroPython does not compact it. Two things came out of that:
- A ROM is read straight into `core.MEM` (allocated once at import) instead of into a new buffer. The old 64 KB read
  buffer could not be allocated after scanning many config files ("Could not read ROM.").
- `scan()` runs `gc.collect()` every 8 games. Parsing configs leaves temporaries between the titles being kept; collecting often
  lets later titles fill the holes, so the free memory stays in large blocks (without it the largest free block fell to 2 KB).

`tests/test_romlist.py` guards this (run with `C8_HEAP=480k` and the whole archive; the simulator compiles `c8app.py` from source, which needs more heap than loading the device's `.mpy`).

### Viper and native code
MicroPython up to 1.26 mis-assembles conditional branches over 4 KB on ARM (upstream bd413d3d), which hangs the device. So
every viper/native function stays under 4 KB (`tools/vipercheck.py`), and `run()` is split into helpers. The interpreter loop
and drawing are viper; `detect()`, `reset()` and `frame()` (once per game or per frame) are plain bytecode.

Native code takes far more room in a `.mpy` than bytecode, so the size of the files mostly comes down to how much of it
there is. What keeps them small (December 2026: `c8core.mpy` from 13.8 KB to 10.5 KB, `c8app.mpy` from 10.8 KB to 9.9 KB):
- Only hot code is viper. Each viper function also carries a fixed cost (about 150 bytes), so small helpers that only
  one function calls are written into it (`sys0()` clears the screen itself, `run()` does `00EE` and `5xy2`/`5xy3`).
- `build.py` compiles with `mpy-cross -O3`, which leaves out the line number tables: a traceback on the device names
  the function but gives no line number. Run the source (desktop simulator) to find the line.
- Constants used only inside a module are named with a leading underscore: `_X = const(1)` is compiled away,
  while `X = const(1)` also stores `X` (and its name) as a module global.
- In viper, `skip = int(a == b)` compiles to a few instructions without a branch, smaller than an `if`.

`blit()` writes two pixels per 32-bit store, which takes about a quarter fewer instructions. Repainting is most of
the work in a low-tickrate game's frame, so those run about 20% faster (instruction counts on the emulated ARM of
`tools/armemu/`, with QEMU's `-icount`).

### Buttons
In the picker and on the details page A selects, B toggles a favorite and MENU goes back, as in the other ThumbyOne slots.
`pad()` reads GPIO_IN directly (`0xD0000000`), with the pin table in `_PINS`. Config `keys` map buttons to keypad keys. If
`keys` is given, only the listed buttons do anything.

In a game MENU never reaches the program: it pauses the game and opens the menu (`menu()`), drawn over the picture at a
quarter of its brightness (the picture is repainted with darkened palette entries, so it costs nothing extra). UP/DOWN pick
a row and LEFT/RIGHT change it: the tickrate along `_LADDER`, the palette, the performance counter and vibration. A only
picks Quit, and MENU resumes. Changing the palette shrinks the menu to a bar in the bottom border, still paused, so the
colours show as they are; MENU brings the menu back. Nothing set there is ever saved. The palettes are the config's colours
first, then Octo's six presets (`PALETTES`). A config's `palette` names a preset (`palette_of()`), else Octo Classic; its
`colors` override that preset one colour at a time (`start_palette()`), and that mix is the first slot.

The performance counter (see the comment above `_PERF`) is off, text (FPS, CPU, IDLE) or full, which adds `graph()`: the
last 64 samples, one every 5 frames, in the bottom border. IDLE comes from `R[_SPARE]`, which `run()` fills at no
per-instruction cost. The time spent drawing the counter is left out of its CPU figure. `graph()` takes about 1% of a frame
(6.6% if every line zigzags over its full height): instruction counts of its ARM code in an emulator, not measured on a
device. It also makes a still picture repaint 12 times a second. The simulator's letterbox check knows which border rows
the counter draws on.

## Verification record
Against Octo (see `tools/octo_diff`), with each game on the platform, quirk overrides and font that `settings.txt` and the rules in
note 4 give it, 146 of 146 inventory ROMs (the Archive, plus the classic S-CHIP and VIP-era collections) are frame-exact (four
scripted inputs of 1800 frames each); Supersquare is left out because Octo itself halts there. A further 137 unique ROMs from four
other collections matched Octo on 134 (Modern profile) and 135 (Classic profile); the exceptions are ROMs Octo halts on and one that
reads sprite data above 4 KB. The 74 unique ROMs of Octojam 6-10 that are not in the Archive were checked against Octo run with
the CHIP-8 Database's quirks for them (eight scripted inputs of 1800 frames each): 59 are exact on the platform that is picked
automatically and the other 15 are exact with the entries in `settings.txt`. All Timendus suite pages match on the three
platforms, and the core and app give identical results on an emulated Cortex-M4. These checks are not a substitute for playing on the device.

## Notes
1. **Games that are known to go wrong, and are not core bugs.** *Supersquare*: Octo halts on a call-stack overflow (it allows 12
   levels); the core has 64 and keeps running. *Dot-Dash* (VIP manual): its main loop uses `5XYn` with a stray low nibble, which the
   COSMAC VIP decodes as `5XY0`. Octo halts there and the core ignores the unknown opcode, so the loop never ends. One game, so it was
   left alone; decoding `5XYn` as `5XY0` on the CHIP-8 instruction set would fix it. Unknown opcodes, including `0NNN` machine-code
   calls, are ignored everywhere (Octo halts); the VIP manual's Video Display Drawing and Tick-Tack-Toe as printed, Clock Program and
   Framed MK1 do this. *A-Mazing* as printed draws its maze with VIP machine code and cannot work.
2. **Octo is the reference, not real hardware.** Its font shapes and the original HP 48 and VIP behaviours it does not model are not
   tested. The real S-CHIP small font is not in Octo's tables, so `hp48` keeps Octo's small glyphs. A ROM does not say which font it
   was written for, so there is no font detection. There is also no CHIP-48 `FX55`/`FX65` variant (I advances by X, not X+1); the
   CHIP-8 Database lists only three ROMs with it (Keypad Test, Syzygy, Tetris), and testing could not show that any of them needs it.
3. **Tickrate.** The defaults (15, 15, 30, 100, 1000) come from the CHIP-8 Archive's and the CHIP-8 Database's own tickrates: most
   Archive games wait on the delay timer, so a high rate costs nothing but CPU. Some games were written for an unusual rate and want
   `"tickrate"` in their config: Danm8ku, Snek and 1D Cellular Automata ask for 1000, Tank, Piper and Glitch Ghost for 200, and a few
   Octojam titles for 7. Octo's own default is 20.
4. **Writing a config from a CHIP-8 Archive entry** (its `platform` and `options`): listed `xochip` is `XO-CHIP`; listed `schip` is
   `S-CHIP Classic` if `shiftQuirks` and `loadStoreQuirks` are both true, otherwise `S-CHIP Modern`; listed `chip8` is
   `CHIP-8 Classic` only if `vBlankQuirks` is true, otherwise `CHIP-8 Modern`. Then add a `quirks` entry for every listed option that
   differs from the platform's column. (Octojam 1 Title is listed `chip8` but uses S-CHIP opcodes; Auto detects that.) Classic S-CHIP
   games for the HP 48 are `S-CHIP Classic` and VIP-era games are `CHIP-8 Classic`, no extras.
5. **Pitfalls in `tools/octo_diff`** (both fixed in `octo_ref.js`, so they are not mistaken for core bugs). Chipcross saves its flag
   registers with `FX75` and reloads them with `FX85`; Octo's emulator class returns zeros unless the page's `importFlags` and
   `exportFlags` are set, which the harness now does. Skyward and Civiliz8n references were wrong while the harness honoured
   `enableXO: false`; Octo's page ignores that value.
