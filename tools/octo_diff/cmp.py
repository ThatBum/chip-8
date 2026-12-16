a = open('fb_octo.bin', 'rb').read()
b = open('fb_ours.bin', 'rb').read()
w = a[0]
print('width octo/ours', a[0], b[0], 'sizes', len(a), len(b))
d = [(i % w, i // w, a[1+i], b[1+i]) for i in range(min(len(a), len(b))-1) if a[1+i] != b[1+i]]
print(len(d), 'differing pixels; first 12 (x,y,octo,ours):', d[:12])

m = open('mem_octo.bin', 'rb').read()
n = open('mem_ours.bin', 'rb').read()
d = [(hex(i), m[i], n[i]) for i in range(0x200, min(len(m), len(n))) if m[i] != n[i]]
print(len(d), 'memory bytes differ at/after 0x200; first 10:', d[:10])
