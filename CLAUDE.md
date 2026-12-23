# CLAUDE.md

Handoff brief for an AI agent picking up this project. `readme.md` is the technical reference (layout,
quirks, frame loop, sound, memory, viper limits, verification record): read it first. This file covers
what the code does not say: how releases work, the Arcade submission, the owner's preferences, and the
tooling that lives outside this repo.

## The project

A CHIP-8 / S-CHIP / XO-CHIP interpreter for the Thumby Color (RP2350, MicroPython 1.24 preview + the Tiny
Game Engine). It runs on stock firmware and on ThumbyOne. The owner is **ThatBum** (they/them), who is new
to GitHub. Status at the time of writing (2026-12): v1.0 is finished and submitted to the Thumby Color
Arcade; later work is small features and config/readme changes.

## Architecture in one screen

- `src/c8core.py`: the interpreter, no hardware access. Hot paths are `@micropython.viper`; `detect()`,
  `reset()` and `frame()` are plain bytecode (much smaller on disk; readme.md "Viper and native code" has the
  size notes). Every viper/native function must stay under 4 KB of machine code
  (`tools/vipercheck.py`, run by the build) because MicroPython up to 1.26 mis-assembles long branches on ARM.
- `src/c8app.py`: picker, details page, configs, favorites, audio (DMA to the speaker PWM), game loop. Plain
  bytecode on purpose (much smaller on disk). Importing it starts the program (`main()` is called at the end of
  the module), so `main.py` is the single line `import c8app`. The tests load it under the name `c8test`,
  which doesn't start it, and call `main()` or their own code.
- Menus: A selects, B toggles a favorite, MENU goes back/quits (ThumbyOne's convention, the owner's choice).
- In-game menu (`menu()` in `c8app.py`; it replaced Fn mode, the owner's design): MENU pauses the game and opens it over the
  dimmed picture. Rows: Tickrate (`_LADDER`, about x1.5 steps), Palette (the config's colours first, then Octo's six
  `PALETTES`), Perf counter (Off/Text/Full), Vibration, Quit. D-pad picks and changes, A only picks Quit, MENU resumes.
  Changing the palette shrinks the menu to a bar in the border, still paused; MENU goes back. **Nothing is ever saved**:
  the owner considered saving to the config from the menu and rejected it (permanent settings belong in the config
  files), so don't propose it again. Full adds a graph of FPS (red), CPU (green) and IDLE (blue) over about 5 seconds.
  The firmware itself kills any app after MENU is held 5 s.
- IDLE comes from core register `R[_SPARE]`; `R[_PACE]` records how the game kept time, which picks the
  label (`IDLE`, `SYNC` when the vblank quirk locks it to 60 Hz, `N/A` when the game is unpaced).
- A ROM's config and save drop its extension: `foo.ch8` has `foo.json` and `foo.sav` (`beside()`). Until 2026-12-23 they were
  `foo.ch8.json` and `foo.ch8.sav`; the old names are not read, on purpose (nothing had been released yet).
- Config `palette` names a preset (`palette_of()`, `start_palette()`), else Octo Classic; config `colors`
  override it one by one. That mix gets its own first slot in the menu's palette list; the six presets stay as they are.
- Config `vibration` (true/false, default false) runs the motor while the bars show `bordersound`; a sound of up
  to 10 ticks is one 2-frame tap, a longer one a tap every 4 frames (`_SHORT`, `_TAP`, `_BEAT`, strength `_POWER`, in
  `c8app.py`; readme.md "Vibration"). The owner tuned this on the device: short beeps should feel like a phone keyboard's
  key press, long ones pulse. It has no tuning keys, on purpose.
- `tools/simbuild.py` rewrites the source into plain Python for the Thumby Color **web simulator** (no viper,
  buttons via `engine_io`, no sound). Output is committed in `simbuild/`. The device build does not run in
  the simulator and the simulator copy is not the device build.

## Build and test

```
pip install mpy-cross==1.24.0.post2 pillow
python3 tools/build.py      # dist/CHIP-8/, dist/CHIP-8.zip, dist/chip8-thumby-source.zip, then simbuild/
./check.sh                  # all steps; or ./check.sh rules quirks tour
```

- `build.py` asserts the `.mpy` header is format 6.3 for armv7emsp; mpy-cross 1.24.0.post2 reproduces the
  shipped files byte for byte.
- `build.py` always regenerates `simbuild/`. **Commit `simbuild/` with every source change.** Its zip has
  fixed timestamps, so it only changes when its contents do.
- `check.sh` needs `MPY` (desktop MicroPython 1.24+, build the unix port from micropython v1.24.0),
  `ENGINE` (a clone of TinyCircuits/TinyCircuits-Tiny-Game-Engine) and `SUITE` (Timendus/chip8-test-suite).
  The `romlist` step runs only with `ROMLIST_DIR` set to a folder holding a big ROM library.
- `romlist` runs at `C8_HEAP=480k`. It was 450k; it rose because the desktop simulator compiles
  `c8app.py` from source, which needs more heap than loading the device `.mpy`. It is not a device figure:
  the real device had about 158 KB free with all 335 ROMs loaded.
- The simulator's letterbox check (`tests/sim/sim.py`) looks at every border row the performance counter does not draw on.
  `tests/test_menu.py` (step `menu`) checks what the menu does; `tests/sim/tour_menu.txt` (step `menutour`) how it looks,
  with `tests/check_menu_tour.py` checking its screenshots.
- `tests/test_files.py` (step `files`) checks readme.txt and settings.txt stay CRLF/ASCII/no tabs, that
  settings.txt's quirk and font tables use names the app knows, and that every sample config is valid.
  Run it on the owner's hand-edited files before committing them.
- `tools/armemu/` (QEMU Cortex-M4F running the real `.mpy` files) and `tools/websim/` (local WebAssembly
  simulator) are outside `check.sh`; see their READMEs.
- Nothing replaces the owner testing on a real device. Say what was and was not checked.

## Files that must stay byte-exact

- `.gitattributes` is `* -text`. `src/readme.txt` and `src/settings.txt` are **CRLF** on purpose; keep them
  CRLF. Files the owner uploads usually arrive as LF: convert before committing.
- `readme.txt`, `settings.txt` and the config files use two-space indents, no tabs (the owner's choice).

## Release workflow

1. Each batch of changes is a branch and a PR into `main` of ThatBum/chip-8. The owner merging it is the
   approval. Run the build and checks before opening it, and commit `simbuild/`.
2. Then a matching PR into the **`add-chip8`** branch of the owner's fork
   ThatBum/TinyCircuits-Thumby-Color-Games, updating its `CHIP-8/` folder from `dist/CHIP-8/` plus
   `src/arcade_description.txt` and `src/arcade_title_video.mp4` (the video's master copy has lived in
   `src/` since 2026-12-19). Text files there are **LF** (the upstream repo normalizes CRLF to LF). Name the
   chip-8 PR in the commit message.
3. `add-chip8` is the head of the upstream submission PR in TinyCircuits/TinyCircuits-Thumby-Color-Games,
   so merging into it updates the submission. Deleting the branch closes that PR (PR 31 was closed that way on
   2026-12-19 and reopened), so **don't delete or force-push `add-chip8` while its PR is open**.
   Once TinyCircuits merges it, the branch is disposable: later Arcade updates go on a fresh branch from
   the upstream `main`, with a new upstream PR. Sessions cannot attach or comment on the upstream repo (same
   name as the fork): give the owner a prefilled compare link, and the owner relays reviewer comments.
   Never open PRs upstream without the owner's go.
4. A "build" is a GitHub Release (vX.Y) with `CHIP-8.zip` attached. Agent sessions get 403 on tags and
   releases, so build the zips, hand them over, and the owner publishes the release on the web. v1.0 will be
   published once TinyCircuits approves the Arcade PR. There is no GitHub Action.

## Arcade gotchas

- The Arcade's title video must be 1024x1024.
- The Arcade download drops any file whose URL contains `.png`, `.mp4`, `.webm` or `arcade_description.txt`
  (MicroPython-Editor `app/src/Arcade.jsx`). Never ship a needed `.png` in the game folder.
- `arcade_description.txt` and `arcade_title_video.mp4` go only to the Arcade branch: `build.py` keeps them
  out of `dist/CHIP-8/`, `CHIP-8.zip` and `simbuild/` (`ARCADE_ONLY`), and the video out of the source zip.
  The description is the only file that carries the "won't run in the simulator" note; `readme.txt` has
  none, by decision.
- The device folder ships five sample ROMs in `roms/`, one per platform: Breakout (CHIP-8 Classic), Glitch
  Ghost (CHIP-8 Modern), Blinky (S-CHIP Classic), Octopeg (S-CHIP Modern), 3D Viper Maze (XO-CHIP; it
  replaced Red October, which was too heavy for the simulator). The owner keeps Glitch Ghost for variety.

## Working with the owner

- The owner is new to GitHub: explain each GitHub step plainly (where to click, what a merge does).
- The owner writes `readme.txt`, `settings.txt` and the config files by hand. Proofread them and point out
  issues; don't rewrite their voice. `readme.txt` sections are numbered ("------6. PERF COUNTER------")
  and listed under "0. CONTENTS"; cross-references use the number ("See 5. PLATFORMS"), so check both
  when a section is added or renamed.
- The owner batches changes and says when to build. Don't rebuild or release unprompted.
- "Light & fast" is the design ethos. Save states were proposed and rejected: don't propose them again.
- Keep the owner's real name and email out of everything public: no "Requested by" line or name in any PR
  body, licence and Arcade author are "ThatBum", commits go out under the agent's noreply identity.

## ROM validation and stress testing

None of this tooling is in the repo, and the shared project folder it lives in may not survive. What is
needed to rebuild it:

- Library: 335 unique ROMs, deduplicated by SHA-1, from JohnEarnest/chip8Archive @761e3ff (104),
  deathscreton/chip8 (`roms/SCHIP`, `roms/Chip8`), mir3z/chip8-emu (`roms`), kripod/chip8-roms (`games`),
  plus three zips the owner uploaded: "Octojam 6-10 ROMs missing from Archive" (74), the COSMAC VIP manual
  games (19; game 05 is 1802 code and is left out on purpose) and "CHIP-8 Classics" (43, chp8_220 GAMES +
  SGAMES). If the zips are gone, ask the owner to upload them again.
- Method (2026-12-16): c8core under desktop MicroPython 1.24.0 against Octo's `emulator.js` (JohnEarnest/Octo
  @76f816c) under Node, 4 scripted inputs x 1800 frames, framebuffer CRC per frame. Pass 1 gives both sides
  the app's own resolved settings: 330/335 exact, the 5 others are Octo halts listed in readme note 1.
  Pass 2 compares against the Archive / chip-8/chip-8-database @6952c3f settings; its suggestions went into
  `settings.txt`. `tools/octo_diff/` in this repo is the older Archive-only version of the same comparison.
- Octojam 6-10 itch.io pages give each game's real Octo tickrate, quirks and colours (some run at 20000+).
  itch.io rate-limits hard (HTTP 429): fetch slowly.
- Stress test: all 335 ROMs with a generated config each pass `romlist` at 480k in the simulator. The CHIP-8
  Archive's old config upload uses stale keys (`speed`, `CHIP-8`); write configs from readme note 4 instead.

## Firmware references

- ThumbyOne MicroPython slot: austinio7116/micropython branch `thumbyone-slot`. Stock firmware: TinyCircuits/
  micropython branch `engine-1.24.0`. Both load `.mpy` 6.3 armv7emsp.
- Web simulator: MicroPython "v1.18-3181" (2025-01-24) with engine commit 61bf0ca; no audio, no native emitter.
