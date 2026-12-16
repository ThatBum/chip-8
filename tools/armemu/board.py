"""Drive MicroPython on an emulated Cortex-M4F (QEMU mps2-an386) through its raw REPL.

The firmware has no filesystem, so a small RAM filesystem written in Python is mounted at "/".
Files go in and out base64-encoded over the serial line.

    with Board(firmware_elf) as b:
        b.put('/x/c8core.mpy', data)
        out = b.run('import c8core; print(c8core.detect(b"\\x00\\xe0"))')
        data = b.get('/x/out.raw')
"""
import base64
import os
import select
import subprocess

RAMFS = r'''
import vfs, os, sys, io
class _F(io.IOBase):
    def __init__(s, fs, p, mode):
        s.fs, s.p, s.b, s.pos = fs, p, 'b' in mode, 0
        s.w = 'w' in mode or 'a' in mode or '+' in mode
        if 'w' in mode:
            s.d = bytearray()
        elif p in fs.f:
            s.d = bytearray(fs.f[p]) if s.w else fs.f[p]
        elif 'a' in mode:
            s.d = bytearray()
        else:
            raise OSError(2)
        if 'a' in mode:
            s.pos = len(s.d)
        if s.w:
            fs.f[p] = bytes(s.d)
    def _out(s, x):
        return bytes(x) if s.b else str(x, 'utf-8')
    def read(s, n=-1):
        e = len(s.d) if n is None or n < 0 else min(len(s.d), s.pos + n)
        x = s.d[s.pos:e]; s.pos = e
        return s._out(x)
    def readinto(s, buf):
        n = min(len(buf), len(s.d) - s.pos)
        buf[:n] = s.d[s.pos:s.pos + n]; s.pos += n
        return n
    def readline(s):
        i = s.d.find(b'\n', s.pos)
        e = len(s.d) if i < 0 else i + 1
        x = s.d[s.pos:e]; s.pos = e
        return s._out(x)
    def __iter__(s):
        while True:
            l = s.readline()
            if not l:
                return
            yield l
    def write(s, x):
        if isinstance(x, str):
            x = x.encode()
        s.d[s.pos:s.pos + len(x)] = x; s.pos += len(x)
        return len(x)
    def seek(s, o, w=0):
        s.pos = o if w == 0 else s.pos + o if w == 1 else len(s.d) + o
        return s.pos
    def tell(s):
        return s.pos
    def ioctl(s, req, arg):
        return 0
    def flush(s):
        if s.w:
            s.fs.f[s.p] = bytes(s.d)
    def close(s):
        s.flush()
    def __enter__(s):
        return s
    def __exit__(s, *a):
        s.close()
class RamFS:
    def __init__(s):
        s.f, s.dirs, s.cwd = {}, {''}, ''
    def mount(s, ro, mkfs): pass
    def umount(s): pass
    def _p(s, p):
        parts = ([] if p.startswith('/') else s.cwd.split('/')) + p.split('/')
        out = []
        for x in parts:
            if x == '..':
                out and out.pop()
            elif x and x != '.':
                out.append(x)
        return '/'.join(out)
    def chdir(s, p):
        p = s._p(p)
        if p not in s.dirs: raise OSError(2)
        s.cwd = p
    def getcwd(s):
        return '/' + s.cwd
    def mkdir(s, p):
        p = s._p(p)
        if p in s.dirs or p in s.f: raise OSError(17)
        s.dirs.add(p)
    def rmdir(s, p):
        s.dirs.discard(s._p(p))
    def remove(s, p):
        p = s._p(p)
        if p not in s.f: raise OSError(2)
        del s.f[p]
    def rename(s, a, b):
        a, b = s._p(a), s._p(b)
        s.f[b] = s.f.pop(a)
    def stat(s, p):
        p = s._p(p)
        if p in s.dirs: return (0x4000, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        if p in s.f: return (0x8000, 0, 0, 0, 0, 0, len(s.f[p]), 0, 0, 0)
        raise OSError(2)
    def statvfs(s, p):
        return (512, 512, 4096, 2048, 2048, 0, 0, 0, 0, 255)
    def ilistdir(s, p):
        p = s._p(p)
        if p not in s.dirs: raise OSError(2)
        pre = p + '/' if p else ''
        for d in sorted(s.dirs):
            if d.startswith(pre) and d != p and '/' not in d[len(pre):]:
                yield (d[len(pre):], 0x4000, 0, 0)
        for f in sorted(s.f):
            if f.startswith(pre) and '/' not in f[len(pre):]:
                yield (f[len(pre):], 0x8000, 0, len(s.f[f]))
    def open(s, p, mode):
        p = s._p(p)
        if p in s.dirs: raise OSError(21)
        d = p.rsplit('/', 1)[0] if '/' in p else ''
        if d not in s.dirs: raise OSError(2)
        return _F(s, p, mode)
vfs.mount(RamFS(), '/')
os.chdir('/')
'''


class Board:
    def __init__(self, elf, machine='mps2-an386', timeout=600):
        self.timeout = timeout
        self.p = subprocess.Popen(
            ['qemu-system-arm', '-machine', machine, '-display', 'none', '-serial', 'stdio',
             '-monitor', 'none', '-semihosting', '-kernel', elf],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.buf = b''
        self._write(b'\r\x03\x03')
        self._until(b'>>> ')
        self._write(b'\x01')
        self._until(b'raw REPL; CTRL-B to exit\r\n>')
        out, err = self.exec(RAMFS)
        assert not err, err

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()

    def _write(self, data):
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def _until(self, end):
        while end not in self.buf:
            r, _, _ = select.select([self.p.stdout], [], [], self.timeout)
            if not r:
                raise TimeoutError('no answer from the board; got %r' % self.buf[-300:])
            chunk = os.read(self.p.stdout.fileno(), 65536)
            if not chunk:
                raise EOFError('qemu exited; got %r' % self.buf[-300:])
            self.buf += chunk
        i = self.buf.index(end) + len(end)
        got, self.buf = self.buf[:i - len(end)], self.buf[i:]
        return got

    def exec(self, code):
        """Runs code in the raw REPL. Returns (stdout, stderr) as text."""
        if isinstance(code, str):
            code = code.encode()
        for i in range(0, len(code), 256):
            self._write(code[i:i + 256])
        self._write(b'\x04')
        ok = self._until(b'OK')
        assert ok.strip(b'>') == b'', ok
        out = self._until(b'\x04')
        err = self._until(b'\x04')
        self._until(b'>')
        return out.decode('utf-8', 'replace'), err.decode('utf-8', 'replace')

    def run(self, code):
        out, err = self.exec(code)
        if err:
            raise RuntimeError(out + err)
        return out

    def mkdirs(self, path):
        parts = path.strip('/').split('/')
        for i in range(1, len(parts) + 1):
            self.run('import os\ntry:\n os.mkdir(%r)\nexcept OSError:\n pass\n' % ('/' + '/'.join(parts[:i])))

    def put(self, path, data):
        d = path.rsplit('/', 1)[0]
        if d:
            self.mkdirs(d)
        self.run('import binascii\n_f = open(%r, "wb")\n' % path)
        for i in range(0, len(data), 3072):
            self.run('_f.write(binascii.a2b_base64(%r))' % base64.b64encode(data[i:i + 3072]).decode())
        self.run('_f.close()\ndel _f')

    def get(self, path):
        n = int(self.run('import os\nprint(os.stat(%r)[6])' % path))
        out = b''
        for i in range(0, n, 3072):
            out += base64.b64decode(self.run(
                'import binascii\n_f = open(%r, "rb")\n_f.seek(%d)\n'
                'print(binascii.b2a_base64(_f.read(3072)).decode().strip())\n_f.close()' % (path, i)).strip())
        return out

    def listdir(self, path):
        return eval(self.run('import os\nprint(os.listdir(%r))' % path))
