import os, subprocess, sys
from PIL import Image

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
TMP = '/data/workspace/tmp_g'
os.makedirs(TMP, exist_ok=True)

JOBS = [
    ('今镜雾绘', '14', '捧读外文书', 'http://yb.woa.com/9L7b5iE2CHw'),
    ('山部民生', '09', '面对询问支吾其词', 'http://yb.woa.com/FRzqd7tMUGn'),
    ('山部民生', '14', '喝茶歇息', 'http://yb.woa.com/JTEJEI1GzQI'),
    ('今镜加奈绘', '08', '闹别扭噘嘴侧头', 'http://yb.woa.com/6fU8BqMOBal'),
    ('今镜万里绘', '20', '歪头微笑', 'http://yb.woa.com/pvnj4gMtW3'),
]

results = []
for role, num, scene, url in JOBS:
    tmp = os.path.join(TMP, f'b2_{num}.bin')
    r = subprocess.run(['curl', '-sSL', '--max-time', '180', '-o', tmp, url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        results.append((num, scene, 'FAIL curl', ''))
        continue
    size = os.path.getsize(tmp)
    if size < 10000:
        results.append((num, scene, 'FAIL small %d' % size, ''))
        continue
    with open(tmp, 'rb') as f:
        magic = f.read(8)
    if not (magic[:3] == b'\xff\xd8\xff' or magic[:8] == b'\x89PNG\r\n\x1a\n'):
        results.append((num, scene, 'FAIL magic', str(magic)))
        continue
    try:
        im = Image.open(tmp)
        im.load()
        w0, h0 = im.size
    except Exception as e:
        results.append((num, scene, 'FAIL decode %s' % e, ''))
        continue
    im = im.convert('RGB')
    w, h = im.size
    if max(w, h) != 1400:
        s = 1400.0 / max(w, h)
        im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
    final = os.path.join(DEST, role, f'{role}_{num}_{scene}.jpg')
    im.save(final, 'JPEG', quality=90)
    out = Image.open(final).size
    results.append((num, scene, 'OK', f'{w0}x{h0} -> {out[0]}x{out[1]}'))

print('%-4s %-24s %-6s %s' % ('NUM', 'SCENE', 'STATUS', 'DETAIL'))
for num, scene, st, dt in results:
    print('%-4s %-24s %-6s %s' % (num, scene, st, dt))
fails = [r for r in results if not r[2].startswith('OK')]
print('\nfailed:', len(fails))
sys.exit(1 if fails else 0)
