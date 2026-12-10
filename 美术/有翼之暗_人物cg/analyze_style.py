import json, numpy as np
from collections import defaultdict

rows = json.load(open('/data/workspace/style_rows.json'))
keys = ['luma', 'contrast', 'warm', 'sat', 'edge', 'top', 'bot']
arrs = {k: np.array([r[k] for r in rows]) for k in keys}
roles = [r['role'] for r in rows]
names = [r['name'] for r in rows]

print('=' * 70)
print('【全库基准】')
for k in keys:
    a = arrs[k]
    print('  %-9s mean=%7.2f  std=%6.2f  min=%7.2f  max=%7.2f' % (k, a.mean(), a.std(), a.min(), a.max()))

print()
print('=' * 70)
print('【离群图：任一指标偏离全库均值 > 2.5σ】')
sig = {}
for k in keys:
    a = arrs[k]
    sig[k] = (a - a.mean()) / a.std()
flags = defaultdict(list)
for i, r in enumerate(rows):
    for k in keys:
        z = sig[k][i]
        if abs(z) > 2.5:
            flags[i].append((k, float(z), float(arrs[k][i])))
if not flags:
    print('  无')
for i in sorted(flags, key=lambda x: -max(abs(z) for _, z, _ in flags[x])):
    det = ' '.join('%s=%+.1fσ(%.1f)' % (k, z, v) for k, z, v in flags[i])
    print('  %-22s %s' % (names[i][:22], det))

print()
print('=' * 70)
print('【角色内部离散度：contrast / luma / warm 的组内 std】')
byrole = defaultdict(list)
for i, r in enumerate(rows):
    byrole[r['role']].append(i)
rank = []
for role, idxs in byrole.items():
    c = arrs['contrast'][idxs].std()
    l = arrs['luma'][idxs].std()
    w = arrs['warm'][idxs].std()
    e = arrs['edge'][idxs].std()
    rank.append((max(c / arrs['contrast'].std(), l / arrs['luma'].std(),
                     w / arrs['warm'].std()), role, c, l, w, e, len(idxs)))
rank.sort(reverse=True)
print('  %-14s %-4s %8s %8s %8s %8s' % ('角色', '张数', 'contrast', 'luma', 'warm', 'edge'))
for s, role, c, l, w, e, n in rank:
    mark = ' ⚠️' if s > 1.3 else ''
    print('  %-14s %-4d %8.2f %8.2f %8.2f %8.2f%s' % (role, n, c, l, w, e, mark))

print()
print('=' * 70)
print('【色相分布：每张图与全库平均色相直方图的 Hellinger 距离】')
H = np.array([r['hist'] for r in rows])
Hmean = H.mean(axis=0)
d = np.sqrt(((np.sqrt(H) - np.sqrt(Hmean)) ** 2).sum(axis=1)) / np.sqrt(2)
order = np.argsort(-d)
print('  距离最大的 12 张（越越偏离整体色调）：')
for i in order[:12]:
    print('    %.3f  %s' % (d[i], names[i]))
print('  全库均值 %.3f  最大 %.3f' % (d.mean(), d.max()))

# 每角色平均色相距离
print()
print('  按角色平均色相偏离：')
rr = []
for role, idxs in byrole.items():
    rr.append((d[idxs].mean(), role))
rr.sort(reverse=True)
for v, role in rr:
    print('    %.3f  %s' % (v, role))
