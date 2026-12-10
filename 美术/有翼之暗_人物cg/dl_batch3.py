import os, subprocess, sys
from PIL import Image

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
TMP = '/data/workspace/tmp_h'
os.makedirs(TMP, exist_ok=True)

JOBS = [
    ('今镜万里绘', '20', '歪头微笑', 'http://yb.woa.com/2W1FxdIMSyD'),
    ('今镜静马', '04', '房间内踱步', 'http://yb.woa.com/4S7bYJYiGHh'),
    ('今镜静马', '06', '与夕颜争执', 'http://yb.woa.com/GiL95Wq9WAk'),
    ('今镜静马', '08', '镜前系外套', 'http://yb.woa.com/2vfJQGQjNSS'),
    ('今镜静马', '15', '走廊撞见山部', 'http://yb.woa.com/J1LXKJjYOEj'),
    ('今镜静马', '18', '房间内摔门', 'http://yb.woa.com/9Qh6lGRcwO8'),
    ('今镜静马', '19', '楼梯上回头瞪视', 'http://yb.woa.com/5RXWVBd1qpw'),
]

results = []
for role, num, scene, url in JOBS:
    tmp = os.path.join(TMP, f'{num}.bin')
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

print('%-4s %-18s %-6s %s' % ('NUM', 'SCENE', 'STATUS', 'DETAIL'))
for num, scene, st, dt in results:
    print('%-4s %-18s %-6s %s' % (num, scene, st, dt))
fails = [r for r in results if not r[2].startswith('OK')]
print('\nfailed:', len(fails))
sys.exit(1 if fails else 0)
