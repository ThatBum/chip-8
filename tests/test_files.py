#!/usr/bin/env python3
"""The hand-written files that ship: readme.txt and settings.txt keep their format (CRLF, ASCII, no tabs),
every quirk and font named in settings.txt is one the app knows, and every sample game has a config that
uses only keys and values the app understands. The names come from c8app.py itself.
usage: test_files.py [src dir]"""
import ast
import json
import os
import re
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'src'
app = open(SRC + '/c8app.py').read()


def const(name):
    return ast.literal_eval(re.search(r'^%s = (\(.*?\))$' % name, app, re.M | re.S).group(1))


PLATFORMS = const('PLATFORMS')
BUTTONS = const('_NAMES')
COLORS = const('_NAMES_PAL')
FONTS = const('_FONTS')
QUIRKS = re.findall(r"\('(\w+)', core\.Q_", app)
PALETTES = [n.lower().replace(' ', '') for n in re.findall(r"\('([^']+)', \(0x[0-9A-F]{6}", app)]
assert len(QUIRKS) == 7 and len(PALETTES) == 6 and len(FONTS) == 4, (QUIRKS, PALETTES, FONTS)
bad = []

# readme.txt and settings.txt: CRLF line ends only, plain ASCII, two-space indents (no tabs)
for name in ('readme.txt', 'settings.txt'):
    data = open(SRC + '/' + name, 'rb').read()
    if data.replace(b'\r\n', b'').count(b'\n') or data.replace(b'\r\n', b'').count(b'\r'):
        bad.append(name + ': a line end that is not CRLF')
    if any(b > 126 or (b < 32 and b not in (10, 13)) for b in data):
        bad.append(name + ': a character that is not plain ASCII (or a tab)')

# settings.txt: the quirk table parses as config quirks, the font table names real fonts
text = open(SRC + '/settings.txt', newline='').read().split('\r\n')
section = None
quirks = {}
for line in text:
    if line.startswith('List of known'):
        section = 'quirks' if 'quirks' in line else 'fonts' if 'fonts' in line else 'list'
        continue
    if not line.strip():
        section = None if not line.startswith('  ') else section
        continue
    if section in ('quirks', 'fonts') and '|' in line and not line.strip().startswith(('Game', '---')):
        title, value = [s.strip() for s in line.split('|', 1)]
        if section == 'fonts':
            if value not in FONTS:
                bad.append('settings.txt: %s has font %r' % (title, value))
        else:
            if title:
                last = title
            quirks[last] = quirks.get(last, '') + ' ' + value
for title, value in quirks.items():
    try:
        q = json.loads('{' + value.strip().rstrip(',') + '}')
    except ValueError:
        bad.append('settings.txt: %s quirks are not valid JSON: %s' % (title, value.strip()))
        continue
    for k, v in q.items():
        if k not in QUIRKS or not isinstance(v, bool):
            bad.append('settings.txt: %s has "%s": %r' % (title, k, v))

# sample games: every ROM has a config, and each config uses only what the app reads
roms = SRC + '/roms'
for f in sorted(os.listdir(roms)):
    if f.endswith('.json'):
        continue
    f = f[:f.rfind('.')]
    path = roms + '/' + f + '.json'
    if not os.path.exists(path):
        bad.append(f + ': no config')
        continue
    try:
        cfg = json.load(open(path))
    except ValueError as e:
        bad.append(f + '.json: not valid JSON: %s' % e)
        continue
    known = {'title', 'platform', 'desc', 'tickrate', 'keys', 'colors', 'palette', 'quirks', 'font', 'vibration'}
    for k in set(cfg) - known:
        bad.append('%s.json: unknown key %r' % (f, k))
    if 'platform' in cfg and cfg['platform'] not in PLATFORMS + ('Auto',):
        bad.append('%s.json: platform %r' % (f, cfg['platform']))
    if 'tickrate' in cfg and not (isinstance(cfg['tickrate'], int) and 0 < cfg['tickrate'] <= 100000):
        bad.append('%s.json: tickrate %r' % (f, cfg['tickrate']))
    if 'font' in cfg and cfg['font'] not in FONTS:
        bad.append('%s.json: font %r' % (f, cfg['font']))
    if 'palette' in cfg and str(cfg['palette']).lower().replace(' ', '') not in PALETTES:
        bad.append('%s.json: palette %r' % (f, cfg['palette']))
    if not isinstance(cfg.get('vibration', False), bool):
        bad.append('%s.json: vibration %r' % (f, cfg['vibration']))
    for k, v in cfg.get('quirks', {}).items():
        if k not in QUIRKS or not isinstance(v, bool):
            bad.append('%s.json: quirk "%s": %r' % (f, k, v))
    for k, v in cfg.get('keys', {}).items():
        if k not in BUTTONS or not (isinstance(v, int) and 0 <= v < 16 or isinstance(v, str) and re.fullmatch('[0-9a-fA-F]', v)):
            bad.append('%s.json: key "%s": %r' % (f, k, v))
    for k, v in cfg.get('colors', {}).items():
        if k not in COLORS or not re.fullmatch('#[0-9a-fA-F]{6}', str(v)):
            bad.append('%s.json: color "%s": %r' % (f, k, v))
    for k in ('title', 'desc'):
        if not isinstance(cfg.get(k, ''), str) or any(ord(c) > 126 for c in cfg.get(k, '')):
            bad.append('%s.json: %s is not plain ASCII text' % (f, k))

assert not bad, '\n'.join(bad)
print('file checks passed')
