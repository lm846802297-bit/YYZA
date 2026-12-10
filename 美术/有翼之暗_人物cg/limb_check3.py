import os, glob, json
import numpy as np
import cv2
from collections import defaultdict

BASE = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
paths = sorted(glob.glob(os.path.join(BASE, '*', '*.jpg')))


def skin_mask(bgr):
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    Y = ycrcb[..., 0].astype(np.int16)
    Cr = ycrcb[..., 1].astype(np.int16)
    Cb = ycrcb[..., 2].astype(np.int16)
    m1 = (Cr >= 138) & (Cr <= 168) & (Cb >= 85) & (Cb <= 122) & (Y >= 95)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    H = hsv[..., 0].astype(np.int16)
    S = hsv[..., 1].astype(np.int16)
    V = hsv[..., 2].astype(np.int16)
    m2 = (H <= 25) & (S >= 30) & (S <= 130) & (V >= 100)
    return ((m1 & m2).astype(np.uint8) * 255)


rows = []
for p in paths:
    bgr = cv2.imread(p)
    H, W = bgr.shape[:2]
    area = H * W
    m = skin_mask(bgr)
    mc = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mc = cv2.morphologyEx(mc, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))

    n, lab, stats, cent = cv2.connectedComponentsWithStats(mc, 8)
    # 小碎片（疑似崩手的碎块）：0.03% ~ 0.6%
    frag = 0
    elongated = []        # 细长贴边块（疑似穿出的肢体）
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        ar = a / area
        if ar < 0.0003:
            continue
        if 0.0003 <= ar <= 0.006:
            frag += 1
        if ar < 0.0015 or ar > 0.05:
            continue
        ratio = max(w, h) / max(1, min(w, h))
        touch = (x <= 3) or (y <= 3) or (x + w >= W - 4) or (y + h >= H - 4)
        if touch and ratio >= 2.0:
            elongated.append(dict(ar=float(ar), ratio=float(ratio),
                                  x=int(x), y=int(y), w=int(w), h=int(h),
                                  cx=float((x + w / 2) / W), cy=float((y + h / 2) / H)))

    # 肤色掩膜边缘复杂度：周长^2 / 面积（越大越破碎）
    cnts, _ = cv2.findContours(mc, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    peri = sum(cv2.arcLength(c, True) for c in cnts)
    sk = mc.sum() / 255
    complexity = float(peri ** 2 / max(sk, 1))

    rows.append(dict(name=os.path.basename(p), role=os.path.basename(os.path.dirname(p)),
                     frag=frag, n_comp=int(n - 1), complexity=complexity,
                     skin_ratio=float(sk / area), elongated=elongated))

# 角色内 z-score
byrole = defaultdict(list)
for i, r in enumerate(rows):
    byrole[r['role']].append(i)

for key in ['frag', 'complexity', 'n_comp']:
    v = np.array([r[key] for r in rows], dtype=float)
    for role, idxs in byrole.items():
        sub = v[idxs]
        mu, sd = sub.mean(), sub.std()
        sd = sd if sd > 1e-6 else 1e-6
        for i in idxs:
            rows[i][key + '_z'] = float((v[i] - mu) / sd)

json.dump(rows, open('/data/workspace/limb_rows3.json', 'w'))

print('=' * 74)
print('【A. 疑似手/肢体区域破碎：角色内 frag 数 z >= +2.0】')
print('    （小肤色碎片异常多，常见于手指画崩、多指、断臂）')
a = [r for r in rows if r.get('frag_z', 0) >= 2.0]
a.sort(key=lambda r: -r['frag_z'])
print('  命中 %d 张' % len(a))
for r in a[:20]:
    print('    z=%+.2f  frag=%2d  %s' % (r['frag_z'], r['frag'], r['name']))

print()
print('=' * 74)
print('【B. 肤色结构复杂度异常：角色内 complexity z >= +2.0】')
b = [r for r in rows if r.get('complexity_z', 0) >= 2.0]
b.sort(key=lambda r: -r['complexity_z'])
print('  命中 %d 张' % len(b))
for r in b[:20]:
    print('    z=%+.2f  c=%.0f  %s' % (r['complexity_z'], r['complexity'], r['name']))

print()
print('=' * 74)
print('【C. 疑似肢体穿出画面：贴边且细长(长宽比>=2)的肤色块】')
c = [(r, e) for r in rows for e in r['elongated']]
print('  命中 %d 处，涉及 %d 张' % (len(c), len(set(r['name'] for r, _ in c))))
seen = set()
for r, e in sorted(c, key=lambda x: -x[1]['ar']):
    if r['name'] in seen:
        continue
    seen.add(r['name'])
    print('    %-40s %.2f%% 长宽比%.1f @(%.2f,%.2f)' % (r['name'][:40], e['ar'] * 100, e['ratio'], e['cx'], e['cy']))
    if len(seen) >= 20:
        break

print()
print('=' * 74)
print('【综合高风险：A/B 任一项命中，按 z 之和排序（人工复核优先看这些）】')
score = {}
for r in rows:
    s = max(0, r.get('frag_z', 0)) + max(0, r.get('complexity_z', 0))
    if r['elongated']:
        s += 1.0
    score[r['name']] = s
top = sorted(score.items(), key=lambda x: -x[1])[:25]
for n, s in top:
    if s > 0:
        print('    %.2f  %s' % (s, n))
