#!/usr/bin/env bash
# Builds MicroPython for an emulated Cortex-M4F (QEMU mps2-an386) from a given MicroPython tree,
# with .mpy loading enabled for armv7emsp (the Thumby Color's .mpy format).
#   setup.sh <micropython tree> [heap KB]
# The qemu port is taken from the tree if it has ports/qemu, otherwise from $QEMU_PORT_SRC
# (a ports/qemu folder of a MicroPython 1.24 tree); only the port glue comes from there, the
# compiler, emitters and .mpy loader are the tree's own.
set -e
TREE=$(realpath "$1"); HEAP=${2:-2048}
if [ ! -d "$TREE/ports/qemu" ]; then cp -r "${QEMU_PORT_SRC:?set QEMU_PORT_SRC}" "$TREE/ports/qemu"; rm -rf "$TREE"/ports/qemu/build-*
    S=$(dirname "$(dirname "$(realpath "$QEMU_PORT_SRC")")")     # semihosting glue the port expects
    cp "$S"/shared/runtime/semihosting_arm.[ch] "$TREE/shared/runtime/"; fi
P=$TREE/ports/qemu
cat > "$P/boards/MPS2_AN386.mk" <<MK
QEMU_ARCH = arm
QEMU_MACHINE = mps2-an386
CFLAGS += -mthumb -mcpu=cortex-m4 -mfpu=fpv4-sp-d16 -mfloat-abi=hard
CFLAGS += -DQEMU_SOC_MPS2
CFLAGS += -DMICROPY_HW_MCU_NAME='"Cortex-M4F"'
CFLAGS += -DMICROPY_PERSISTENT_CODE_LOAD=1 -DHEAP_SIZE='($HEAP * 1024)'
LDSCRIPT = mcu/arm/mps2.ld
SRC_BOARD_O = shared/runtime/gchelper_native.o shared/runtime/gchelper_thumb2.o
MPY_CROSS_FLAGS += -march=armv7emsp
MK
# heap size from the board file
sed -i 's/^#define HEAP_SIZE (100 \* 1024)$/#ifndef HEAP_SIZE\n#define HEAP_SIZE (100 * 1024)\n#endif/' "$P/main.c"
# switch the FPU on before anything uses it (the comment it looks for is MicroPython's: keep the spelling)
grep -q CPACR "$P/mcu/arm/startup.c" || sed -i 's|^    // jump to board initialisation$|    #if defined(__ARM_FP)\n    *(volatile uint32_t *)0xE000ED88 \|= 0xF << 20; // CPACR: full access to CP10/CP11\n    __asm volatile ("dsb\\n isb");\n    #endif\n    // jump to board initialisation|' "$P/mcu/arm/startup.c"
# Python file objects need io.IOBase to act as streams (importing .mpy from the RAM filesystem)
sed -i 's/^#define MICROPY_PY_IO_IOBASE        (0)$/#define MICROPY_PY_IO_IOBASE        (1)/' "$P/mpconfigport.h"
# import modules from the filesystem: drop the port's "no files" lexer stub
grep -q 'if !MICROPY_READER_VFS' "$P/main.c" || sed -i 's/^mp_lexer_t \*mp_lexer_new_from_file(qstr filename) {$/#if !MICROPY_READER_VFS\n&/; /^    mp_raise_OSError(MP_ENOENT);$/{n;s/^}$/}\n#endif/}' "$P/main.c"
make -C "$TREE/mpy-cross" -j"$(nproc)" >/dev/null
make -C "$P" BOARD=MPS2_AN386 submodules >/dev/null
make -C "$P" BOARD=MPS2_AN386 FROZEN_MANIFEST= CFLAGS_EXTRA="-DMICROPY_PY_OS=1 -DMICROPY_READER_VFS=1" -j"$(nproc)" >/dev/null
echo "built $P/build-MPS2_AN386/firmware.elf"
