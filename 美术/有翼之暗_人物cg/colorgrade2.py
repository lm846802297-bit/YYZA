import os, shutil, glob, json
import numpy as np
from PIL import Image

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
BAK = '/data/workspace/pack/有翼之暗_立绘项目/08_旧风格立绘存档/任务I_20260910调色前备份'

rows = json.load(open('/data/workspace/style_rows.json'))   # 刚重扫的真实数据
by = {r['name']: r for r in rows}

LUMA_MEAN, LUMA_STD = 61.16, 18.12
LUMA_TARGET = 84.0      # 压暗目标（约 +1.25σ）
WARM_TARGET = -3.0      # 冷调图回温目标，保留一点冷意


def luma255(a):
    return float((0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]).mean() * 255)


def warm255(a):
    return float((a[..., 0].mean() - a[..., 2].mean()) * 255)


def gamma_to(a, target):
    """二分搜索 gamma，使 0-1 数组的 luma(0-255) 逼近 target"""
    lo, hi = 1.0, 3.2
    for _ in range(26):
        mid = (lo + hi) / 2
        if luma255(np.clip(a, 0, 1) ** mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# 1) 基于真实数据筛选
target = {}
for r in rows:
    kinds = []
    if r['luma'] > LUMA_MEAN + 1.8 * LUMA_STD:
        kinds.append('bright')
    if r['warm'] < -8.0:
        kinds.append('cold')
    if kinds:
        target[r['name']] = '+'.join(kinds)

print('待处理：%d 个槽位（亮场 %d / 冷调 %d）' % (
    len(target),
    sum(1 for v in target.values() if 'bright' in v),
    sum(1 for v in target.values() if 'cold' in v)))

# 2) 备份（若备份中尚无则补）
os.makedirs(BAK, exist_ok=True)
nbak = 0
for name in target:
    role = by[name]['role']
    src = os.path.join(DEST, role, name)
    d = os.path.join(BAK, role)
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, name)
    if os.path.exists(src) and not os.path.exists(dst):
        shutil.copy2(src, dst)
        nbak += 1
print('新备份 %d 张' % nbak)

# 3) 处理
ok = 0
for name, kind in sorted(target.items()):
    role = by[name]['role']
    p = os.path.join(DEST, role, name)
    if not os.path.exists(p):
        print('  MISS', name)
        continue
    arr = np.asarray(Image.open(p).convert('RGB')).astype(np.float32) / 255.0
    l0, w0 = luma255(arr), warm255(arr)

    g = 1.0
    if 'bright' in kind and l0 > LUMA_TARGET:
        g = gamma_to(arr, LUMA_TARGET)
        arr = np.clip(arr, 0, 1) ** g

    k = 0.0
    if 'cold' in kind and w0 < WARM_TARGET:
        R, B = arr[..., 0].mean() * 255, arr[..., 2].mean() * 255
        k = float(np.clip((WARM_TARGET - warm255(arr)) / max(R + B, 1.0), -0.15, 0.20))
        arr[..., 0] = np.clip(arr[..., 0] * (1 + k), 0, 1)
        arr[..., 2] = np.clip(arr[..., 2] * (1 - k), 0, 1)

    out = (np.clip(arr, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(out).save(p, 'JPEG', quality=90, subsampling=0)
    ok += 1
    print('  %-40s %-12s luma %6.1f→%6.1f  warm %6.1f→%6.1f  (γ%.2f k%+.3f)' % (
        name[:40], kind, l0, luma255(out / 255.0), w0, warm255(out / 255.0), g, k))

print('\n完成 %d 张' % ok)
