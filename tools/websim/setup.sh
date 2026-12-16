#!/usr/bin/env bash
# Builds a local stand-in for the Thumby Color web simulator: TinyCircuits' MicroPython "engine" branch,
# webassembly port, with the Tiny Game Engine as a user C module.
#   tools/websim/setup.sh <work dir>      -> <work dir>/mp-web/ports/webassembly/build-standard/micropython.mjs
# Needs git, make, node and python3. Fetches emsdk (Emscripten) into <work dir>/emsdk.
set -e
W=$(realpath "${1:?work dir}")
mkdir -p "$W" && cd "$W"
[ -d emsdk ] || git clone -q --depth 1 https://github.com/emscripten-core/emsdk.git
(cd emsdk && ./emsdk install latest && ./emsdk activate latest) >/dev/null
source emsdk/emsdk_env.sh >/dev/null 2>&1
[ -d mp-web ] || git clone -q --depth 1 -b engine https://github.com/TinyCircuits/micropython.git mp-web
cd mp-web
git submodule update --init --depth 1 TinyCircuits-Tiny-Game-Engine
(cd TinyCircuits-Tiny-Game-Engine && git submodule update --init --depth 1 --recursive)
make -C mpy-cross -j8 >/dev/null
cd ports/webassembly
make submodules >/dev/null
# Newer clang rejects the engine's deliberate null write (its debug breakpoint), and the harness
# reads the screen from the wasm heap, so HEAPU8 has to be exported.
grep -q Wno-null-dereference Makefile ||
    sed -i 's/^CFLAGS += -std=c99 -Werror -Wfloat-conversion/CFLAGS += -std=c99 -Werror -Wno-null-dereference -Wfloat-conversion/' Makefile
grep -q 'HEAPU8,' Makefile ||
    sed -i 's/^EXPORTED_RUNTIME_METHODS_EXTRA += ,\\$/EXPORTED_RUNTIME_METHODS_EXTRA += ,\\\n\tHEAPU8,\\/' Makefile
make -j8 USER_C_MODULES=../../TinyCircuits-Tiny-Game-Engine >/dev/null
echo "built $PWD/build-standard/micropython.mjs"
