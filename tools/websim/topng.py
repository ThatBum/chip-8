import os
import struct
import sys
from PIL import Image
d = sys.argv[1]
names = sorted(f for f in os.listdir(d) if f.endswith('.raw'))
sheet = Image.new('RGB', (130 * len(names), 128))
for i, f in enumerate(names):
    raw = open(os.path.join(d, f), 'rb').read()
    px = struct.unpack('<16384H', raw)
    im = Image.new('RGB', (128, 128))
    im.putdata([((p >> 11) << 3, ((p >> 5) & 63) << 2, (p & 31) << 3) for p in px])
    im.save(os.path.join(d, f[:-4] + '.png'))
    sheet.paste(im, (130 * i, 0))
sheet = sheet.resize((sheet.width * 2, 256), Image.NEAREST)
sheet.save(os.path.join(d, 'sheet.png'))
