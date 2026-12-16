# Emulated ARM checks

Runs the real compiled files (`c8app.mpy`, `c8core.mpy`) on MicroPython for an emulated Cortex-M4F with
hardware float (QEMU `mps2-an386`), which loads the same `.mpy` format as the Thumby Color (6.3, `armv7emsp`),
and compares the results with desktop MicroPython running the source. Not part of `check.sh`.

## Setup (Ubuntu)

```
sudo apt install qemu-system-arm gcc-arm-none-eabi libnewlib-arm-none-eabi
# the firmware the device runs: ThumbyOne's MicroPython slot, and the stock TinyCircuits firmware
git clone --depth 1 -b thumbyone-slot https://github.com/austinio7116/micropython.git mp-t1
git clone --depth 1 -b engine-1.24.0  https://github.com/TinyCircuits/micropython.git mp-tc
tools/armemu/setup.sh mp-tc
QEMU_PORT_SRC=mp-tc/ports/qemu tools/armemu/setup.sh mp-t1
```

`setup.sh` adds an `MPS2_AN386` board to the tree's qemu port and builds it with `.mpy` loading, `os` and
import from the filesystem switched on, a 2 MB heap (second argument, in KB) and the FPU enabled at reset.
The ThumbyOne tree has no `ports/qemu`, so the port glue (and the semihosting helper it needs) is copied
from the stock tree; the compiler, native emitters and `.mpy` loader stay the tree's own.

## Use

```
# the core: every ROM on all three instruction sets, with the platform's quirks, all off and all on
python3 tools/armemu/compare_core.py <desktop micropython> src dist/CHIP-8/c8core.mpy \
    mp-t1/ports/qemu/build-MPS2_AN386/firmware.elf mp-tc/ports/qemu/build-MPS2_AN386/firmware.elf -- @romlist.txt
# the app: a simulator script (tour or .py test) on ARM and desktop, screenshots and logs compared
python3 tools/armemu/run_app.py mp-t1/ports/qemu/build-MPS2_AN386/firmware.elf dist/CHIP-8 . \
    tests/sim/tour.txt /tmp/armtour <desktop micropython> <engine repo>
```

`board.py` talks to the firmware through its raw REPL and mounts a RAM filesystem written in Python, since
the firmware has none. `run_app.py` changes one thing in its copy of `c8app.mpy`: the address `pad()` reads
the buttons from (`0xD0000000`, the RP2350's GPIO_IN, stored in the `.mpy` as the constant `3489660928`) is
pointed at RAM (`0x20000000`) where the simulator writes the button state, as the desktop simulator does in
the source. The rest of the device (screen, DMA audio, engine) is the simulator's stand-in on both sides.
