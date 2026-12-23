#!/usr/bin/env bash
# Runs every check. Each step can also be run alone:  ./check.sh suite favorites
#
#   ./check.sh                 all steps
#   ./check.sh vipercheck      only the listed steps
#
# Needs, as environment variables:
#   MPY         desktop MicroPython 1.24 or later (default: micropython)
#   ENGINE      a checkout of TinyCircuits-Tiny-Game-Engine (the simulator takes its font from it)
#   SUITE       a checkout of Timendus/chip8-test-suite
#   ROMLIST_DIR optional: an install folder holding c8app.py, c8core.py and a roms/ folder with the
#               whole CHIP-8 Archive, with any config files you like. Without it the romlist step is skipped.
# Python needs Pillow and mpy-cross (pip install pillow mpy-cross==1.24.0.post2).
#
# Steps:
#   vipercheck  no viper/native function reaches 4 KB of machine code (see the note in c8core.py)
#   build       compiles the .mpy files and zips, and regenerates simbuild/ (tools/build.py)
#   suite       Timendus test suite against the core, all three platforms        (tests/run_suite.py)
#   indicator   sound indicator bars follow the sound timer like Octo's            (tests/test_indicator.py)
#   vibration   the vibration motor follows the sound indicator, and is off after a game (tests/test_vibration.py)
#   favorites   favorites list: order, saving, pruning                             (tests/test_favorites.py)
#   favtour     favorites on screen, checked from screenshots                      (tests/sim/tour_favs.txt)
#   menu        in-game menu: pausing, what each row changes, the graph            (tests/test_menu.py)
#   menutour    in-game menu and performance counter on screen, from screenshots   (tests/sim/tour_menu.txt)
#   files       readme/settings format and names, sample configs                   (tests/test_files.py)
#   fonts       the four fonts: memory contents and Fx29/Fx30 (tests/test_fonts.py)
#   quirks      each of the seven quirk flags, both states, all three instruction sets (tests/test_quirks.py)
#   rules       key-test rule (register above 15) and font address, as in Octo   (tests/test_rules.py)
#   config      config keys: "platform", "quirks", "tickrate", "font", colors and buttons   (tests/test_config.py)
#   romlist     every ROM reads with the whole archive on a small heap             (tests/test_romlist.py)
#   tour        scripted tour of menus, details and games                          (tests/sim/tour.txt)
#   portable    the web simulator's plain Python core against the device core      (tests/test_portable.py)
cd "$(dirname "$0")"
MPY=${MPY:-micropython}
STEPS=${*:-vipercheck build files suite indicator vibration favorites favtour menu menutour config rules quirks fonts romlist tour portable}
WORK=$(mktemp -d -t c8check-XXXXXX)
failed=()

install_dir() {                     # a fresh "device folder" with the sample games
    rm -rf "$WORK/inst" && mkdir -p "$WORK/inst/roms"
    cp src/c8app.py src/c8core.py "$WORK/inst/"
    cp src/roms/* "$WORK/inst/roms/"
}
sim() {                             # sim <install dir> <script> <out dir>
    python3 tests/run_sim.py "${ENGINE:?set ENGINE}" "$1" "$2" "$3" "$MPY"
}

for step in $STEPS; do
    echo "=== $step"
    case $step in
        vipercheck) python3 tools/vipercheck.py ;;
        build)      python3 tools/build.py >/dev/null ;;
        suite)      C8_OUT="$WORK/suite" python3 tests/run_suite.py "${SUITE:?set SUITE}" "$MPY" | tee "$WORK/suite.txt" &&
                    ! grep -q 'differ' "$WORK/suite.txt" ;;
        indicator)  install_dir && sim "$WORK/inst" tests/test_indicator.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'indicator checks passed' "$WORK/o.txt" ;;
        vibration)  install_dir && sim "$WORK/inst" tests/test_vibration.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'vibration checks passed' "$WORK/o.txt" ;;
        favorites)  install_dir && sim "$WORK/inst" tests/test_favorites.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'favorites checks passed' "$WORK/o.txt" ;;
        favtour)    install_dir && sim "$WORK/inst" tests/sim/tour_favs.txt "$WORK/out" >/dev/null &&
                    python3 tests/check_favs_tour.py "$WORK/out" ;;
        menu)       install_dir && sim "$WORK/inst" tests/test_menu.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'menu checks passed' "$WORK/o.txt" ;;
        menutour)   install_dir && sim "$WORK/inst" tests/sim/tour_menu.txt "$WORK/out" >/dev/null &&
                    python3 tests/check_menu_tour.py "$WORK/out" ;;
        files)      python3 tests/test_files.py src ;;
        config)     install_dir && sim "$WORK/inst" tests/test_config.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'config checks passed' "$WORK/o.txt" ;;
        rules)      "$MPY" tests/test_rules.py src | tee "$WORK/o.txt" &&
                    grep -q 'core rules checks passed' "$WORK/o.txt" ;;
        quirks)     "$MPY" tests/test_quirks.py src | tee "$WORK/o.txt" &&
                    grep -q 'quirk checks passed' "$WORK/o.txt" ;;
        fonts)      "$MPY" tests/test_fonts.py src | tee "$WORK/o.txt" &&
                    grep -q 'font checks passed' "$WORK/o.txt" ;;
        romlist)    if [ -z "$ROMLIST_DIR" ]; then echo "skipped: set ROMLIST_DIR"; continue; fi
                    cp src/c8app.py src/c8core.py "$ROMLIST_DIR/" &&
                    C8_HEAP=${C8_HEAP:-450k} sim "$ROMLIST_DIR" tests/test_romlist.py "$WORK/out" | tee "$WORK/o.txt" &&
                    grep -q 'rom list checks passed' "$WORK/o.txt" ;;
        tour)       install_dir && sim "$WORK/inst" tests/sim/tour.txt "$WORK/tour" | tee "$WORK/o.txt" &&
                    ! grep -q 'Error' "$WORK/o.txt" ;;
        portable)   python3 tests/test_portable.py "$MPY" | tee "$WORK/o.txt" &&
                    grep -q 'portable core checks passed' "$WORK/o.txt" ;;
        *)          echo "unknown step: $step"; false ;;
    esac || { echo "FAILED: $step"; failed+=("$step"); }
done

echo
if [ ${#failed[@]} -eq 0 ]; then echo "ALL CHECKS PASSED (output kept in $WORK)"; else echo "FAILED: ${failed[*]} (output in $WORK)"; exit 1; fi
