# Config file basics: platform, font, quirks, keys, tickrate and palette, as c8app reads them.
#   python3 tests/run_sim.py <engine repo> <install dir> tests/test_config.py <outdir> [micropython]
rom = bytes([0x12, 0x00])                      # one jump instruction: platform detection has nothing to go on
CC, CM, SC, SM, XO = range(5)
assert PLATFORMS == ('CHIP-8 Classic', 'CHIP-8 Modern', 'S-CHIP Classic', 'S-CHIP Modern', 'XO-CHIP')
for text, want in (('CHIP-8 Classic', CC), ('chip-8 modern', CM), ('CHIP8MODERN', CM), ('S-CHIP Classic', SC),
                   ('s-chip_modern', SM), ('schip classic', SC), ('xo-chip', XO), ('XOCHIP', XO)):
    assert platform_of({'platform': text}, rom) == (want, False), text
for alias in ('CHIP-8', 'S-CHIP', 'chip8', 'schip'):
    assert platform_of({'platform': alias}, rom) == (CC, True), 'no plain-name aliases: ' + alias
assert platform_of({}, rom) == (CC, True)                                    # AUTO cannot tell Modern from Classic
assert platform_of({'platform': 'nonsense'}, rom) == (CC, True)
assert platform_of({'platform': 'AUTO'}, rom) == (CC, True)
assert platform_of({}, bytes([0x00, 0xFF, 0x12, 0x00])) == (SM, True)          # hires opcode
assert platform_of({}, bytes([0xF0, 0x00, 0x12, 0x00])) == (XO, True)          # long I load

# fonts: the platform's own unless the config names one
O, VP, HP, FI = core.FONT_OCTO, core.FONT_VIP, core.FONT_HP48, core.FONT_FISH
assert [font_of({}, i) for i in (CC, CM, SC, SM, XO)] == [VP, O, HP, O, O]
for text, want in (('octo', O), ('vip', VP), ('hp48', HP), ('fish', FI), ('FISH', FI), ('Vip', VP)):
    assert [font_of({'font': text}, i) for i in (CC, CM, SC, SM, XO)] == [want] * 5, text
for bad in ('schip', 'nonsense', 5, None, True):
    assert font_of({'font': bad}, SC) == HP and font_of({'font': bad}, CM) == O, bad

# quirks: the platform's own, then the config's overrides (true/false only, Octo's names)
S, L, C, J, G, V, F = (core.Q_SHIFT, core.Q_LOADSTORE, core.Q_CLIP, core.Q_JUMP,
                       core.Q_LOGIC, core.Q_VBLANK, core.Q_VFORDER)
assert quirks_of({}, CC) == C | G | V
assert quirks_of({}, CM) == 0
assert quirks_of({}, SC) == S | L | C | J
assert quirks_of({}, SM) == 0
assert quirks_of({}, XO) == 0
assert quirks_of({'quirks': {'clip': True}}, XO) == C
assert quirks_of({'quirks': {'clip': True, 'vforder': True}}, SM) == C | F
assert quirks_of({'quirks': {'clip': False, 'logic': False}}, CC) == V
assert quirks_of({'quirks': {'shift': 0, 'loadstore': 0}}, SC) == S | L | C | J, '1 and 0 are not true/false'
assert quirks_of({'quirks': {'shift': False, 'loadstore': False}}, SC) == C | J
for name, flag in (('shift', S), ('loadstore', L), ('clip', C), ('jump', J),
                   ('logic', G), ('vblank', V), ('vforder', F)):
    assert quirks_of({'quirks': {name: True}}, XO) == flag, name
bad = {'quirks': {'shift': 'yes', 'nonsense': True, 'clip': None, 'jump': 1}}
assert quirks_of(bad, SC) == S | L | C | J, 'values that are not true/false and unknown names are ignored'
assert quirks_of({'quirks': 5}, SC) == S | L | C | J

# default buttons -> keypad keys; naming "keys" in a config replaces them all


def mapped(cfg):
    t = key_table(cfg)
    out = {}
    for i, n in enumerate(('up', 'down', 'left', 'right', 'a', 'b', 'l', 'r')):
        if t[i]:
            k = 0
            while t[i] >> (k + 1):
                k += 1
            out[n] = k
    return out


want = {'up': 5, 'down': 8, 'left': 7, 'right': 9, 'a': 4, 'b': 6, 'l': 1, 'r': 2}
assert mapped({}) == want, mapped({})
assert mapped({'keys': {}}) == want
assert mapped({'keys': {'a': 1, 'b': 'f'}}) == {'a': 1, 'b': 15}

# tickrate: the platform's default unless the config gives a positive number
assert [tickrate_of({}, i) for i in (CC, CM, SC, SM, XO)] == [15, 15, 30, 100, 1000]
assert tickrate_of({'tickrate': 50}, SM) == 50 and tickrate_of({'tickrate': '7'}, CC) == 7
assert tickrate_of({'tickrate': 10 ** 9}, XO) == 100000
for bad in (0, -5, 'fast', None, [3]):
    assert tickrate_of({'tickrate': bad}, SC) == 30, bad

# palette: a preset by name (case, spaces, hyphens and underscores don't matter); "colors" override it one by
# one, and the mix gets its own first slot in the menu's list, before the six presets (left unchanged)
for i, name in enumerate(('octoclassic', 'lcd', 'hotdog', 'gray', 'cga0', 'cga1')):
    assert palette_of({'palette': name}) == i, name
assert palette_of({'palette': 'Hot Dog'}) == 2 and palette_of({'palette': 'CGA1'}) == 5
for bad in ('nonsense', 'cga', '', 3, None, True, ['lcd']):
    assert palette_of({'palette': bad}) == -1, bad
assert palette_of({}) == -1


def rgb(v):
    return (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


for pf in (0, 1, 2):
    pals, i = start_palette({}, pf)
    assert pals is PALETTES and i == 0 and list(core.PAL) == [rgb(v) for v in PALETTES[0][1]]
    pals, i = start_palette({'palette': 'gray'}, pf)
    assert pals is PALETTES and i == 3 and list(core.PAL) == [rgb(v) for v in PALETTES[3][1]]
    own = {'colors': {'background': '#112233'}}
    pals, i = start_palette(own, pf)
    assert len(pals) == 7 and pals[0][0] == 'Config' and i == 0 and core.PAL[0] == rgb(0x112233)
    pals, i = start_palette(dict(own, palette='cga1'), pf)
    assert len(pals) == 7 and pals[0][0] == 'Config' and i == 0 and pals[1:] == PALETTES
    assert list(core.PAL) == [rgb(0x112233)] + [rgb(v) for v in PALETTES[5][1][1:]]
    # Octoma: CGA 1 with a black bordersound
    pals, i = start_palette({'palette': 'cga1', 'colors': {'bordersound': '#000000'}}, pf)
    assert i == 0 and list(pals[0][1]) == list(PALETTES[5][1][:5]) + [0]
    assert list(core.PAL) == [rgb(v) for v in PALETTES[5][1][:5]] + [0]
    # colors that do not apply on this platform leave the preset as it is
    pals, i = start_palette({'palette': 'lcd', 'colors': {'foreground2': '#00FF00'}}, pf)
    if pf == 2:
        assert len(pals) == 7 and core.PAL[2] == rgb(0x00FF00) and core.PAL[1] == rgb(PALETTES[1][1][1])
    else:
        assert pals is PALETTES and i == 1 and list(core.PAL) == [rgb(v) for v in PALETTES[1][1]]
    pals, i = start_palette(dict(own, palette='bogus'), pf)
    assert len(pals) == 7 and i == 0 and core.PAL[0] == rgb(0x112233)

# Menu tickrate steps: along the ladder, from any value, and never past either end
assert tick_step(15, True) == 20 and tick_step(15, False) == 10
assert tick_step(25, True) == 30 and tick_step(25, False) == 20, 'a config value between steps goes to the next step'
assert tick_step(1, False) == 1 and tick_step(100000, True) == 100000
t = 1
for _ in range(40):
    t = tick_step(t, True)
assert t == 100000, 'the top step is the config limit'

# flag registers: written to the .sav file only when they changed, and a failed write keeps the old copy
import os
path = './flagtest.sav'
core.FLAGS[:] = bytes(16)
assert save_flags(path, bytes(16)) == bytes(16)
try:
    os.stat(path)
    assert False, 'nothing changed, so nothing is written'
except OSError:
    pass
core.FLAGS[0] = 42
got = save_flags(path, bytes(16))
assert got == bytes(core.FLAGS) and open(path, 'rb').read() == got
os.remove(path)
assert save_flags('./no-such-dir/x.sav', bytes(16)) == bytes(16), 'a failed write returns the old copy'
core.FLAGS[:] = bytes(16)

# a ROM's config and save have its full name: a.ch8 goes with a.ch8.json and a.ch8.sav, so that games on different
# platforms can share a name (a.ch8, a.sc8, a.xo8)
ROMS = './conftest'
os.mkdir(ROMS)
for name, title in (('a.ch8.json', 'one'), ('a.sc8.json', 'two'), ('a.json', 'not read')):
    with open(ROMS + '/' + name, 'w') as f:
        f.write('{"title": "%s"}' % title)
assert config('a.ch8') == {'title': 'one'} and config('a.sc8') == {'title': 'two'}
assert config('a.xo8') == {}, 'a.json is not a config of a.xo8'
code = bytes([0x60, 0x2A, 0xF0, 0x75, 0x00, 0xFD])      # saves 42 in the first flag register, then exits
core.MEM[0x200:0x200 + len(code)] = code
play('a.sc8', (len(code), SM, {}), Sound())
assert open(ROMS + '/a.sc8.sav', 'rb').read()[0] == 42
assert sorted(os.listdir(ROMS)) == ['a.ch8.json', 'a.json', 'a.sc8.json', 'a.sc8.sav']
for f in os.listdir(ROMS):
    os.remove(ROMS + '/' + f)
os.rmdir(ROMS)
print('config checks passed')
