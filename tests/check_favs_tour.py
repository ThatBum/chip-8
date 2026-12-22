#!/usr/bin/env python3
"""Checks the screenshots of tests/sim/tour_favs.txt: favorites are yellow and on top, others white.
usage: check_favs_tour.py <outdir of the tour>"""
import sys

out = sys.argv[1]
YELLOW, WHITE = 0xFFE0, 0xFFFF


def shot(name):
    d = open('%s/%s.raw' % (out, name), 'rb').read()
    return [d[i] | d[i + 1] << 8 for i in range(0, len(d), 2)]


def row(px, i, colour):
    """Pixels of the given colour in picker row i (rows are 10 px tall from y=14)."""
    y = 14 + 10 * i
    return sum(px[(y + dy) * 128 + x] == colour for dy in range(10) for x in range(128))


def legend_mid(px):
    """Something is drawn in the middle of the legend bar."""
    return any(px[y * 128 + x] == WHITE for y in range(117, 128) for x in range(46, 82))


s = shot('01_picker_none')
assert all(row(s, i, YELLOW) == 0 for i in range(3)), 'no favorites yet, nothing yellow'
assert legend_mid(s), 'B:Fav shows for a playable game'

s = shot('02_fav_moved_to_top')
assert row(s, 0, YELLOW) > 128 * 8, 'the new favorite is the top row, selected (yellow bar)'
assert row(s, 1, YELLOW) == 0 and row(s, 2, YELLOW) == 0

s = shot('03_two_favs')
assert row(s, 0, YELLOW) > 128 * 8, 'selected favorite: yellow bar'
assert 0 < row(s, 1, YELLOW) < 128 * 4, 'second favorite: yellow text'
assert row(s, 2, YELLOW) == 0 and row(s, 2, WHITE) > 0, 'a normal game stays white'

s = shot('06_back_in_picker')
assert row(s, 0, YELLOW) > 0 and row(s, 1, YELLOW) == 0, 'one favorite left, on top'
assert row(s, 2, WHITE) > 128 * 8, 'the un-favorited game is the selected white bar, below it'

s = shot('07_unfav_in_picker')
assert row(s, 0, YELLOW) > 0 and row(s, 1, YELLOW) > 0, 'both favorites on top again'
print('favorites tour screenshots ok')
