# CLAUDE.md

Handoff brief for an AI agent picking up this project. `readme.md` is the technical reference (layout, quirks, frame loop,
menu, sound, memory, viper limits, verification record): read it first. This file covers what the code does not say: how
releases work, the Arcade submission, the owner's decisions and preferences, and the tooling that lives outside this repo.

## The project

A CHIP-8 / S-CHIP / XO-CHIP interpreter for the Thumby Color (RP2350, MicroPython 1.24 preview + the Tiny Game Engine). It
runs on stock firmware and on ThumbyOne. The owner is **ThatBum** (they/them), who is new to GitHub. Status (2026-12): v1.0
is finished and submitted to the Thumby Color Arcade but not published as a release yet; later work is small features and
config/readme changes.

## Decisions that are settled

Don't propose these again, and don't "fix" them:

- **"Light & fast" is the design ethos.** Rejected: save states, multithreading, saving anything from the in-game menu
  (permanent settings belong in the config files). GitHub Actions: "not now, maybe later".
- **Menus**: A selects, B toggles a favorite, MENU goes back or quits (ThumbyOne's convention). The game list is called "the
  library" in everything users read.
- **In-game menu** (it replaced a set of Fn key combinations): MENU pauses and resumes. A only acts on Quit, though the
  documentation just says "select", to leave room for other rows that do something. Holding MENU does nothing here, but the
  firmware itself kills any app after 5 s. In the palette bar only MENU goes back; leaving it with UP/DOWN was tried and rejected.
- **Config and save names** keep the ROM's extension: `foo.ch8` has `foo.ch8.json` and `foo.ch8.sav`, so one name can be used on
  several platforms (`foo.sc8`, `foo.xo8`). Dropping it (`foo.json`) was tried for a day and reverted; `foo.json` is not read.
- **Config `colors` override the `palette` preset** one by one, not the other way round.
- **Vibration** was tuned on the device and has no settings beyond on/off: short beeps feel like a phone keyboard's key press,
  long ones pulse.
- **`-O3` in `build.py`** stays, although it drops the line numbers from tracebacks. To debug on the device, see readme.md "Build and install".
- **settings.txt sources**: a game's own Octo settings on itch.io win over the CHIP-8 Archive, which wins over the CHIP-8
  Database. Dates come from the Octojam entry. The owner tunes tickrates on the device, often below what a game asks for: not an error.
- **Sample ROMs**, one per platform: Breakout (CHIP-8 Classic), Glitch Ghost (CHIP-8 Modern), Blinky (S-CHIP Classic), Octopeg
  (S-CHIP Modern), 3D Viper Maze (XO-CHIP; Red October was too heavy for the simulator). Their files are named by
  platform: `.ch8`, `.sc8` or `.xo8`.

## Working in the code

- `c8app.py` starts the program when it is imported (`main()` is called at its end), so `main.py` is one import. The tests load it
  under the name `c8test`, which doesn't start it.
- Every viper/native function must stay under 4 KB of machine code (`tools/vipercheck.py`, run by the build): MicroPython up to
  1.26 mis-assembles long branches on ARM, which hangs the device.
- `tools/simbuild.py` rewrites the source by matching exact text, and stops the build when a match fails: update it along with the
  code it names. The device build does not run in the web simulator, and the simulator copy is not the device build.
- American spelling everywhere (color, license), except in text that has to match another project's, such as the comment
  `tools/armemu/setup.sh` looks for.

## Build and test

```
pip install mpy-cross==1.24.0.post2 pillow
python3 tools/build.py      # dist/CHIP-8/, dist/CHIP-8.zip, dist/chip8-thumby-source.zip, then simbuild/
./check.sh                  # all steps; or ./check.sh rules quirks tour
```

- **Commit `simbuild/` with every source change**; the build always regenerates it.
- `check.sh` needs `MPY` (desktop MicroPython; Ubuntu's `micropython` package, 1.22, is enough), `ENGINE` (a clone of
  TinyCircuits/TinyCircuits-Tiny-Game-Engine) and `SUITE` (Timendus/chip8-test-suite). `romlist` also needs `ROMLIST_DIR`, a
  folder with a big ROM library.
- `tools/armemu/` (the real `.mpy` files on an emulated Cortex-M4F) and `tools/websim/` (a local WebAssembly simulator) are
  outside `check.sh`; see their READMEs. Run armemu before a release: it takes a few minutes with the setup.
- Run `./check.sh files` on the owner's hand-edited files before committing them.
- Nothing replaces the owner testing on a real device. Say what was and was not checked.

## Files that must stay byte-exact

- `.gitattributes` is `* -text`. `src/readme.txt` and `src/settings.txt` are **CRLF** on purpose. Files the owner uploads
  often arrive as LF: check, and convert before committing.
- `readme.txt`, `settings.txt` and the config files use two-space indents, no tabs (the owner's choice).

## Release workflow

1. Each batch of changes is a branch and a PR into `main` of ThatBum/chip-8. The owner merging it is the approval. Run the
   build and checks before opening it.
2. Then a matching PR into the **`add-chip8`** branch of the owner's fork ThatBum/TinyCircuits-Thumby-Color-Games, making its
   `CHIP-8/` folder equal to `dist/CHIP-8/` plus `src/arcade_description.txt` and `src/arcade_title_video.mp4` (delete files that
   were renamed or dropped). Text files there are **LF** (the upstream repo normalizes CRLF to LF). Name the chip-8 PR in the
   commit message.
3. `add-chip8` is the head of the upstream submission,
   [PR 31](https://github.com/TinyCircuits/TinyCircuits-Thumby-Color-Games/pull/31), so merging into it updates the submission.
   **Don't delete or force-push `add-chip8` while that PR is open**: deleting it closes the PR. Once TinyCircuits merges it, the
   branch is disposable: later Arcade updates go on a fresh branch from the upstream `main`, with a new upstream PR. Sessions
   cannot attach or comment on the upstream repo (same name as the fork): give the owner a prefilled compare link, and the owner
   relays reviewer comments. Never open PRs upstream without the owner's go.
4. A "build" is a GitHub Release (vX.Y) with `CHIP-8.zip` attached. Agent sessions get 403 on tags and releases, so build the
   zips, hand them over, and the owner publishes the release on the web. v1.0 will be published once TinyCircuits approves the
   Arcade PR.

## Arcade gotchas

- The title video must be 1024x1024. The owner records the web simulator at 128x128; scale it with
  `ffmpeg -i in.mp4 -an -vf "fps=60,scale=1024:1024:flags=neighbor" -c:v libx264 -crf 18 -pix_fmt yuv420p out.mp4`.
- The Arcade download drops any file whose URL contains `.png`, `.mp4`, `.webm` or `arcade_description.txt`
  (MicroPython-Editor `app/src/Arcade.jsx`). Never ship a needed `.png` in the game folder.
- `arcade_description.txt` and `arcade_title_video.mp4` go only to the Arcade branch (`ARCADE_ONLY` in `build.py`). The
  description is the only file that carries the "won't run in the simulator" note; `readme.txt` has none, by decision.

## Working with the owner

- Explain each GitHub step plainly (where to click, what a merge does).
- The owner writes `readme.txt`, `settings.txt`, `arcade_description.txt` and the config files by hand. Proofread them and
  point out issues; don't rewrite their voice. `readme.txt` sections are numbered ("------06. PERF COUNTER------") and listed under
  "00. CONTENTS"; cross-references use the number ("See 05. PLATFORMS"), so check both when a section is added or renamed.
- The owner batches changes and says when to build. Don't rebuild or release unprompted.
- Keep the owner's real name and email out of everything public: no "Requested by" line or name in any PR body, license and
  Arcade author are "ThatBum", commits go out under the agent's noreply identity.

## Checking against Octo with the whole ROM library

None of this is in the repo (by decision), and the shared project folder it lives in may not survive. To rebuild it:

- **Library**: 335 unique ROMs, deduplicated by SHA-1, from JohnEarnest/chip8Archive @761e3ff, deathscreton/chip8
  (`roms/SCHIP`, `roms/Chip8`), mir3z/chip8-emu (`roms`), kripod/chip8-roms (`games`), plus three zips the owner uploaded:
  "Octojam 6-10 ROMs missing from Archive" (74), the COSMAC VIP manual games (19; game 05 is 1802 code and is left out on purpose)
  and "CHIP-8 Classics" (43, chp8_220 GAMES + SGAMES). If the zips are gone, ask the owner to upload them again.
- **Method**: c8core under desktop MicroPython against Octo's `emulator.js` (JohnEarnest/Octo @76f816c) under Node, both with the
  settings the app resolves, 4 scripted inputs x 1800 frames, framebuffer CRC per frame. It takes about 4 minutes. Results are in
  readme.md "Verification record"; run it after any change to the core. `tools/octo_diff/` is the older Archive-only version.
- **Stress test**: the same 335 ROMs with a config each as `ROMLIST_DIR` for `./check.sh romlist`.
- The CHIP-8 Archive's old config upload uses stale keys (`speed`, `CHIP-8`); write configs from readme.md note 4 instead.
- Octojam 6-10 itch.io pages give each game's real Octo tickrate, quirks and colors (some run at 20000+). itch.io rate-limits
  hard (HTTP 429): fetch slowly.

## Firmware references

- ThumbyOne MicroPython slot: austinio7116/micropython branch `thumbyone-slot`. Stock firmware: TinyCircuits/micropython
  branch `engine-1.24.0`. Both load `.mpy` 6.3 armv7emsp.
- Web simulator: MicroPython "v1.18-3181" (2025-01-24) with engine commit 61bf0ca; no audio, no native emitter.
