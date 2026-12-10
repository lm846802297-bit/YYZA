import os, glob, json, itertools
import numpy as np
import cv2

BASE = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'


def gray(p):
    return cv2.cvtColor(cv2.resize(cv2.imread(p), (256, 256)), cv2.COLOR_BGR2GRAY).astype(np.float64)


def ssim(ga, gb):
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu1, mu2 = ga.mean(), gb.mean()
    s1, s2 = ga.std(), gb.std()
    s12 = ((ga - mu1) * (gb - mu2)).mean()
    return ((2 * mu1 * mu2 + c1) * (2 * s12 + c2)) / ((mu1 ** 2 + mu2 ** 2 + c1) * (s1 ** 2 + s2 ** 2 + c2))


results = {}
allpairs = []
for role in sorted(os.listdir(BASE)):
    d = os.path.join(BASE, role)
    if not os.path.isdir(d):
        continue
    files = sorted(glob.glob(os.path.join(d, '*.jpg')))
    g = {f: gray(f) for f in files}
    pairs = []
    for a, b in itertools.combinations(files, 2):
        s = ssim(g[a], g[b])
        pairs.append((s, os.path.basename(a), os.path.basename(b)))
        allpairs.append((s, role, os.path.basename(a), os.path.basename(b)))
    pairs.sort(reverse=True)
    results[role] = pairs[:3]

print('=' * 74)
print('【每角色内构图最雷同的 3 对（SSIM，>0.97 可视为"几乎同一张"）】')
print('=' * 74)
rank = []
for role, pairs in results.items():
    rank.append((pairs[0][0], role, pairs))
rank.sort(reverse=True)
for top, role, pairs in rank:
    flag = ' 🔴' if top > 0.985 else (' ⚠️' if top > 0.97 else '')
    print('\n%-12s 最高 %.4f%s' % (role, top, flag))
    for s, a, b in pairs:
        m = '🔴' if s > 0.985 else ('⚠️' if s > 0.97 else ' ')
        print('    %s %.4f  %s' % (m, s, a))
        print('              %s' % b)

print()
print('=' * 74)
print('【全库 SSIM > 0.97 的对数统计】')
allpairs.sort(reverse=True)
n97 = sum(1 for s, *_ in allpairs if s > 0.97)
n985 = sum(1 for s, *_ in allpairs if s > 0.985)
print('  > 0.970 : %d 对' % n97)
print('  > 0.985 : %d 对' % n985)
json.dump([[float(s), r, a, b] for s, r, a, b in allpairs[:60]],
          open('/data/workspace/ssim_top.json', 'w'))
