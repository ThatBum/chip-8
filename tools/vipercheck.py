#!/usr/bin/env python3
"""Fail if any viper/native function assembles to 4 KB or more of ARM code
(see the note above alu() in c8core.py). Needs: pip install mpy-cross
usage: vipercheck.py [file.py ...]   (none: the app and the core in src/)"""
import ast
import os
import subprocess
import sys
import tempfile

LIMIT = 4096
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')


def sizes(path):
    src = open(path).read()
    tree = ast.parse(src)
    consts = ['from micropython import const', 'import micropython']
    consts += [ast.get_source_segment(src, n) for n in tree.body
               if isinstance(n, ast.Assign) and 'const(' in ast.get_source_segment(src, n)]
    head = '\n'.join(consts) + '\n'
    with tempfile.TemporaryDirectory() as d:
        def build(body):
            p, o = os.path.join(d, 'f.py'), os.path.join(d, 'f.mpy')
            open(p, 'w').write(body)
            subprocess.run([sys.executable, '-m', 'mpy_cross', '-march=armv7emsp', '-o', o, p], check=True)
            return os.path.getsize(o)
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef):
                deco = [ast.unparse(x) for x in n.decorator_list]
                if any(x in ('micropython.viper', 'micropython.native') for x in deco):
                    seg = '@' + deco[0] + '\n' + ast.get_source_segment(src, n, padded=False) + '\n'
                    if n.col_offset:    # a method: dedent its body
                        first, *rest = ast.get_source_segment(src, n).split('\n')
                        seg = '@' + deco[0] + '\n' + '\n'.join([first] + [r[n.col_offset:] for r in rest]) + '\n'
                    yield n.name, build(head + seg)


if __name__ == '__main__':
    bad = False
    for path in sys.argv[1:] or [os.path.join(SRC, 'c8app.py'), os.path.join(SRC, 'c8core.py')]:
        for name, size in sizes(path):
            print('%-10s %-8s %5d bytes%s' % (os.path.basename(path), name, size, '  TOO BIG' if size >= LIMIT else ''))
            bad = bad or size >= LIMIT
    sys.exit(bad)
