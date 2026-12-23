#!/usr/bin/env python3
"""Checks the screenshots of tests/sim/tour_menu.txt: the paused game behind the menu, the palette bar,
the performance counter's text and graph, and Quit.
usage: check_menu_tour.py <outdir of the tour>"""
import sys
from collections import Counter

out = sys.argv[1]
WHITE = 0xFFFF
ACCENT = 0xFB20
LINES = (0xFA49, 0x4708, 0x5D5F)        # FPS, CPU, IDLE
CONFIG_BG, CLASSIC_BG = 0x001004, 0x996600


def rgb565(v):
    return (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


def dim(v):
    return rgb565(v) >> 2 & 0x39E7


def shot(name):
    d = open('%s/%s.raw' % (out, name), 'rb').read()
    return [d[i] | d[i + 1] << 8 for i in range(0, len(d), 2)]


def count(px, colour, x0, y0, x1, y1):
    return sum(px[y * 128 + x] == colour for y in range(y0, y1) for x in range(x0, x1))


def background(px):
    return Counter(px[32 * 128:96 * 128]).most_common(1)[0][0]


def selected(px):
    """The highlighted row of the menu."""
    return [i for i in range(5) if count(px, WHITE, 0, 14 + 10 * i, 3, 24 + 10 * i) == 30]


def is_menu(px, row, bg):
    return count(px, ACCENT, 0, 0, 128, 11) > 1000 and selected(px) == [row] and background(px) == dim(bg)


s = shot('01_game')
assert background(s) == rgb565(CONFIG_BG) and not count(s, WHITE, 0, 0, 128, 128), 'plain game: nothing drawn over it'
s = shot('02_menu')
assert is_menu(s, 0, CONFIG_BG), 'MENU opens the menu on Tickrate, over the dimmed game'
t = shot('03_tickrate')
assert is_menu(t, 0, CONFIG_BG) and t[14 * 128:24 * 128] != s[14 * 128:24 * 128], 'RIGHT changes the tickrate'
assert t[24 * 128:] == s[24 * 128:], 'and nothing else: the game is paused'
assert is_menu(shot('04_palette_row'), 1, CONFIG_BG)
s = shot('05_palette_bar')
assert background(s) == rgb565(CLASSIC_BG), 'RIGHT moves from the config colours to Octo Classic, not dimmed'
assert not any(s[:32 * 128]) and not any(s[96 * 128:105 * 128]), 'the borders show borderquiet'
assert count(s, WHITE, 0, 105, 3, 117) == 36, 'the bar'
assert is_menu(shot('06_menu_again'), 1, CLASSIC_BG), 'MENU brings the menu back'
assert is_menu(shot('07_perf_row'), 2, CLASSIC_BG), 'A does nothing on this row'
s = shot('08_text')
assert background(s) == rgb565(CLASSIC_BG) and count(s, WHITE, 80, 0, 128, 29) > 30, 'white text'
assert not any(s[96 * 128:]), 'no graph yet'
s = shot('09_full')
for c in LINES:
    assert count(s, c, 80, 0, 128, 29) > 20 and count(s, c, 0, 96, 128, 128) > 20, 'text and line in the same colour'
assert count(s, LINES[0], 0, 97, 128, 98) > 100, '60 FPS is along the top'
assert is_menu(shot('10_quit_row'), 4, CLASSIC_BG), 'UP goes around to Quit'
s = shot('11_picker')
assert count(s, WHITE, 0, 14, 128, 64) > 100 and count(s, ACCENT, 0, 0, 128, 11) > 1000, 'back in the list'
print('menu tour screenshots ok')
