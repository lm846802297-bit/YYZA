import os, glob, json
import numpy as np
import cv2
from PIL import Image
import itertools

BASE = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
paths = sorted(glob.glob(os.path.join(BASE, '*', '*.jpg')))


def dhash(p, s=16):
    im = Image.open(p).convert('L').resize((s + 1, s))
    a = np.asarray(im, dtype=float)
    return (a[:, 1:] > a[:, :-1]).flatten()


rows = []
for p in paths:
    im = cv2.imread(p)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    # 清晰度：拉普拉斯方差
    lap = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # 噪点估计：高频残差
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    noise = float(np.abs(gray.astype(float) - blur.astype(float)).mean())
    h, w = gray.shape

    # 构图：暗角分析 -> 主体大致位置（用"与背景差异"的粗略显著图）
    sm = cv2.GaussianBlur(gray, (0, 0), 8)
    sal = np.abs(gray.astype(float) - sm.astype(float))
    ys, xs = np.mgrid[0:h, 0:w]
    tot = sal.sum() + 1e-6
    cy = float((sal * ys).sum() / tot / h)
    cx = float((sal * xs).sum() / tot / w)

    # 上下半亮度比（是否上亮下暗，符合"暖黄灯光与深色阴影"）
    top = float(gray[:h // 2].mean())
    bot = float(gray[h // 2:].mean())

    rows.append(dict(path=p, name=os.path.basename(p),
                     role=os.path.basename(os.path.dirname(p)),
                     lap=lap, noise=noise, cx=cx, cy=cy,
                     top=top, bot=bot))

json.dump(rows, open('/data/workspace/tech_rows.json', 'w'))

print('=' * 70)
print('【清晰度：拉普拉斯方差，越低越可能糊】')
lap = np.array([r['lap'] for r in rows])
order = np.argsort(lap)
print('  全库 mean=%.1f  min=%.1f  max=%.1f' % (lap.mean(), lap.min(), lap.max()))
print('  最糊的 10 张：')
for i in order[:10]:
    print('    %8.1f  %s' % (lap[i], rows[i]['name']))

print()
print('=' * 70)
print('【噪点：高频残差均值，越高噪点/杂色越多】')
nz = np.array([r['noise'] for r in rows])
order = np.argsort(-nz)
print('  全库 mean=%.2f  max=%.2f' % (nz.mean(), nz.max()))
print('  噪点最高的 8 张：')
for i in order[:8]:
    print('    %6.2f  %s' % (nz[i], rows[i]['name']))

print()
print('=' * 70)
print('【构图：显著重心 cx / cy（0=左上，1=右下）】')
cx = np.array([r['cx'] for r in rows])
cy = np.array([r['cy'] for r in rows])
print('  cx mean=%.3f std=%.3f    cy mean=%.3f std=%.3f' % (cx.mean(), cx.std(), cy.mean(), cy.std()))
print('  要求「人物居中偏上」→ cx≈0.5, cy<0.5。偏离较大的：')
bad = [(abs(cx[i] - .5) + max(0, cy[i] - .5), i) for i in range(len(rows))]
bad.sort(reverse=True)
for s, i in bad[:12]:
    print('    cx=%.3f cy=%.3f  %s' % (cx[i], cy[i], rows[i]['name']))

print()
print('=' * 70)
print('【重复图检测：dHash 汉明距离】')
H = {p: dhash(p) for p in paths}
dups = []
for a, b in itertools.combinations(paths, 2):
    d = int((H[a] != H[b]).sum())
    if d <= 12:
        dups.append((d, a, b))
dups.sort()
print('  距离 <= 12 的对数：%d' % len(dups))
for d, a, b in dups[:25]:
    ra = os.path.basename(os.path.dirname(a))
    rb = os.path.basename(os.path.dirname(b))
    flag = '  ⓘ同一角色' if ra == rb else '  ⚠️跨角色'
    print('    d=%3d  %s  <->  %s%s' % (d, os.path.basename(a), os.path.basename(b), flag))
