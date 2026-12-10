# -*- coding: utf-8 -*-
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image
import numpy as np, glob, os
from collections import defaultdict

base = r'美术\透明底人物立绘'
files = glob.glob(os.path.join(base, '**', '*_去背.png'), recursive=True)
files = [f for f in files if '表情差分' in f and 'backup' not in f and '_统一' not in f]

chars = defaultdict(lambda: {'n': 0, 'fake': 0, 'hole': 0})
for f in files:
    parent = os.path.basename(os.path.dirname(f))
    if parent.startswith('表情差分_'):
        char = parent.replace('表情差分_', '')
    else:
        char = os.path.basename(os.path.dirname(os.path.dirname(f)))
    a = np.array(Image.open(f).convert('RGBA'))[:, :, 3]
    h, w = a.shape
    chars[char]['n'] += 1
    if (a == 255).all():
        chars[char]['fake'] += 1
    center = a[int(h*0.2):int(h*0.8), int(w*0.2):int(w*0.8)]
    if (center == 0).sum() / center.size > 0.45:
        chars[char]['hole'] += 1

allok = True
for c in sorted(chars):
    d = chars[c]
    ok = d['n'] == 8 and d['fake'] == 0 and d['hole'] == 0
    if not ok:
        allok = False
    print(f"{c:<12} 张数{d['n']}  假透明{d['fake']}  破洞{d['hole']}  {'OK' if ok else '需检查'}")
print()
print('全部合格: 19角色 x 8张 = 152张' if allok and len(chars) == 19 else '存在问题')
