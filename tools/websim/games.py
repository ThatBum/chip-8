#!/usr/bin/env python3
"""Writes one run.mjs script per sample game: open it from the picker, start it, play with A taps and
the d-pad for 1000 frames, and take a shot every 120 frames.  usage: games.py <out dir>"""
import json
import os
import sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
for i in range(5):                          # picker order: 3D Viper Maze, Blinky, Breakout, Glitch Ghost, Octopeg
    press, t = [], 30
    for _ in range(i):
        press.append([t, t + 3, 8])         # DOWN
        t += 10
    press.append([t, t + 3, 1])             # A: details
    t += 40
    press.append([t, t + 3, 1])             # A: play
    start = t + 20
    for j in range(40):
        f = start + 30 + j * 25
        press.append([f, f + 4, 1])
        press.append([f + 5, f + 18, [4, 8, 16, 32][j % 4]])
    json.dump({'press': press, 'shots': [start + 120 * k for k in range(1, 9)], 'end': start + 1000},
              open(os.path.join(out, 'game%d.json' % i), 'w'))
