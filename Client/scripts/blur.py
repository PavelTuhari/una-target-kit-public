"""Acoperă zone dintr-o captură (date personale reale) cu blur puternic: python blur.py <sursă.jpg> <destinație.jpg> x0,y0,x1,y1 …"""
import sys

from PIL import Image, ImageFilter

src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert('RGB')
for box in sys.argv[3:]:
    b = tuple(int(v) for v in box.split(','))
    im.paste(im.crop(b).filter(ImageFilter.GaussianBlur(9)), b[:2])
im.save(dst, quality=88)
print('ok', dst)
