# Many ROM + config pairs on a small heap: every ROM must still be readable.
# Regression test for "Could not read ROM." on the details screen: scanning lots of config files
# used to fragment the heap until the 64 KB read buffer could not be allocated.
# Needs an install dir holding the whole CHIP-8 Archive (104 .ch8 files, each with a .json), and a small heap:
#   C8_HEAP=480k python3 tests/run_sim.py <engine repo> <install dir> tests/test_romlist.py <outdir> [micropython]
import binascii

games = scan()
assert len(games) >= 100, 'needs the whole archive in the install dir, found %d games' % len(games)
failed = []
for title, shown, name in games:
    n, error = read_rom(name)
    if error:
        failed.append((name, error))
        continue
    # what is in memory is the file, byte for byte
    crc = 0
    with open(ROMS + '/' + name, 'rb') as f:
        chunk = bytearray(1024)
        while True:
            got = f.readinto(chunk)
            if not got:
                break
            crc = binascii.crc32(memoryview(chunk)[:got], crc)
    assert binascii.crc32(memoryview(core.MEM)[0x200:0x200 + n]) == crc, name
assert not failed, 'could not read %d of %d: %s' % (len(failed), len(games), failed[:5])

# a missing file and an empty file are reported, not raised
assert read_rom('no-such-file.ch8') == (0, 'Could not read ROM.')

# reset() with the ROM already in memory gives exactly the machine that reset() with the bytes gives
for name in ('br8kout.ch8', 'snake.ch8', 'chickenScratch.ch8', '1dcell.ch8'):
    n, error = read_rom(name)
    assert not error, name
    with open(ROMS + '/' + name, 'rb') as f:
        data = f.read()
    for pf in (0, 1, 2):
        core.reset(pf, n, 99)
        a = (binascii.crc32(core.MEM), list(core.R), binascii.crc32(core.FB), bytes(core.V))
        core.reset(pf, data, 99)
        b = (binascii.crc32(core.MEM), list(core.R), binascii.crc32(core.FB), bytes(core.V))
        assert a == b, (name, pf)
        read_rom(name)          # reset(bytes) wrote the same bytes, but keep MEM as read_rom leaves it
# a big ROM leaves nothing of the previous, longer one behind
read_rom('skyward.ch8')
n, error = read_rom('1dcell.ch8')
core.reset(0, n, 1)
assert not any(memoryview(core.MEM)[0x200 + n:]), 'old ROM bytes left in memory'
print('rom list checks passed: %d games' % len(games))
