#!/usr/bin/env python3
"""Checks the screenshots of tests/sim/tour_fn.txt: the Fn label, the perf counter, palette, tickrate
and vibration messages, Fn mode off again, and the hold-to-quit back to the list.
usage: check_fn_tour.py <outdir of the tour>"""
import sys
from collections import Counter

out = sys.argv[1]
WHITE = 0xFFFF


def rgb565(v):
    return (v >> 8 & 0xF800) | (v >> 5 & 0x07E0) | (v >> 3 & 0x1F)


def shot(name):
    d = open('%s/%s.raw' % (out, name), 'rb').read()
    return [d[i] | d[i + 1] << 8 for i in range(0, len(d), 2)]


def white(px, x0, y0, x1, y1):
    return sum(px[y * 128 + x] == WHITE for y in range(y0, y1) for x in range(x0, x1))


def fn_label(px):
    return white(px, 0, 0, 14, 11)


def perf(px):
    return white(px, 80, 0, 128, 29)


def message(px):
    return [px[y * 128 + x] == WHITE for y in range(110, 121) for x in range(0, 128)]


def game_bg(px):
    return Counter(px[32 * 128:96 * 128]).most_common(1)[0][0]


s = shot('01_game')
assert not fn_label(s) and not perf(s) and not any(message(s)), 'plain game: no Fn overlays'
assert game_bg(s) == rgb565(0x001004), 'the config colours'
s = shot('02_fn_on')
assert fn_label(s) > 10, 'short MENU press shows the Fn label'
s = shot('03_perf')
assert fn_label(s) and perf(s) > 30, 'A shows the perf counter'
s = shot('04_palette')
assert game_bg(s) == rgb565(0x996600), 'RIGHT moves from the config colours to Octo Classic'
pal_msg = message(s)
assert any(pal_msg), 'palette message'
s = shot('05_tickrate')
assert any(message(s)) and message(s) != pal_msg, 'UP shows the tickrate message'
s = shot('06_message_gone')
assert not any(message(s)) and fn_label(s), 'messages go after two seconds; still in Fn mode'
s = shot('06b_vibration')
assert any(message(s)) and message(s) != pal_msg, 'B shows the vibration message'
s = shot('07_fn_off')
assert not fn_label(s) and perf(s) and game_bg(s) == rgb565(0x996600), 'Fn off; perf counter and palette stay'
s = shot('08_picker')
assert not perf(s) and white(s, 0, 14, 128, 64) > 100, 'MENU held a second: back in the list'
print('Fn mode tour screenshots ok')
