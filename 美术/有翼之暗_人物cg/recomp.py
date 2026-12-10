import os, glob, json
import numpy as np
import cv2

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
paths = sorted(glob.glob(os.path.join(DEST, '*', '*.jpg')))

rows = []
for p in paths:
    bgr = cv2.imread(p)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    sm = cv2.GaussianBlur(gray, (0, 0), 8)
    sal = np.abs(gray.astype(float) - sm.astype(float))
    ys, xs = np.mgrid[0:h, 0:w]
    tot = sal.sum() + 1e-6
    cy = float((sal * ys).sum() / tot / h)
    cx = float((sal * xs).sum() / tot / w)
    # 上半 vs 下半亮度（辅助判断主体位置）
    top = float(gray[:h // 2].mean())
    bot = float(gray[h // 2:].mean())
    rows.append(dict(name=os.path.basename(p),
                     role=os.path.basename(os.path.dirname(p)),
                     cx=cx, cy=cy, top=top, bot=bot))

json.dump(rows, open('/data/workspace/comp_rows.json', 'w'))
cy = np.array([r['cy'] for r in rows])
cx = np.array([r['cx'] for r in rows])

print('槽位:', len(rows))
print('cy  mean=%.4f std=%.4f  min=%.3f  max=%.3f' % (cy.mean(), cy.std(), cy.min(), cy.max()))
print('cx  mean=%.4f std=%.4f' % (cx.mean(), cx.std()))
print()
for th, lab in [(0.48, 'cy<0.48 偏上(符合锚点)'), (0.52, 'cy>=0.52 偏下'), (0.55, 'cy>=0.55 明显偏下')]:
    n = (cy >= th).sum() if '>=' in lab else (cy < th).sum()
    print('  %-24s %3d 张' % (lab, n))

print()
print('=' * 76)
print('【主体最偏下的 25 张（cy 越大越偏下）】')
order = np.argsort(-cy)
for i in order[:25]:
    r = rows[i]
    print('  cy=%.3f  cx=%.3f  %s' % (r['cy'], r['cx'], r['name']))

print()
print('=' * 76)
print('【主体最偏上的 8 张（cy 最小，符合锚点，供参照）】')
order2 = np.argsort(cy)
for i in order2[:8]:
    r = rows[i]
    print('  cy=%.3f  cx=%.3f  %s' % (r['cy'], r['cx'], r['name']))

print()
print('=' * 76)
print('【横向偏离：cx 离 0.5 最远的 10 张】')
order3 = np.argsort(-np.abs(cx - 0.5))
for i in order3[:10]:
    r = rows[i]
    print('  cx=%.3f  cy=%.3f  %s' % (r['cx'], r['cy'], r['name']))
