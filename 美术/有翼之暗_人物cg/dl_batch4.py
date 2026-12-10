import os, subprocess, sys
from PIL import Image

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
TMP = '/data/workspace/tmp_i'
os.makedirs(TMP, exist_ok=True)

JOBS = [
    ('麦卡托鲇', '18', '失态拐杖掉地脸色苍白', 'http://yb.woa.com/1sKQx0TbbV6'),
    ('麦卡托鲇', '07', '地下石廊举火把', 'http://yb.woa.com/EcwsYSBDAh1'),
    ('麦卡托鲇', '17', '湖畔望向小船', 'http://yb.woa.com/Lj1GJiVWLqX'),
    ('香月实朝', '17', '置棺室最终对质', 'http://yb.woa.com/94FqurveTqM'),
    ('香月实朝', '10', '湖畔夜雾独行', 'http://yb.woa.com/7ApXm0PuFJF'),
    ('今镜静马', '09', '餐桌嘲讽', 'http://yb.woa.com/FlTrya1y8Ay'),
    ('今镜椎月', '04', '怀抱婴儿', 'http://yb.woa.com/D1zwr1CajLF'),
    ('山部民生', '11', '眺望苍鸦城', 'http://yb.woa.com/Hy4lWh1V2To'),
]

results = []
for role, num, scene, url in JOBS:
    tmp = os.path.join(TMP, f'{role}_{num}.bin')
    r = subprocess.run(['curl', '-sSL', '--max-time', '180', '-o', tmp, url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        results.append((role, num, scene, 'FAIL curl', ''))
        continue
    size = os.path.getsize(tmp)
    if size < 10000:
        results.append((role, num, scene, 'FAIL small %d' % size, ''))
        continue
    with open(tmp, 'rb') as f:
        magic = f.read(8)
    if not (magic[:3] == b'\xff\xd8\xff' or magic[:8] == b'\x89PNG\r\n\x1a\n'):
        results.append((role, num, scene, 'FAIL magic', str(magic)))
        continue
    try:
        im = Image.open(tmp)
        im.load()
        w0, h0 = im.size
    except Exception as e:
        results.append((role, num, scene, 'FAIL decode %s' % e, ''))
        continue
    im = im.convert('RGB')
    w, h = im.size
    if max(w, h) != 1400:
        s = 1400.0 / max(w, h)
        im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
    final = os.path.join(DEST, role, f'{role}_{num}_{scene}.jpg')
    im.save(final, 'JPEG', quality=90)
    out = Image.open(final).size
    results.append((role, num, scene, 'OK', f'{w0}x{h0} -> {out[0]}x{out[1]}'))

print('%-8s %-4s %-18s %-6s %s' % ('ROLE', 'NUM', 'SCENE', 'STATUS', 'DETAIL'))
for role, num, scene, st, dt in results:
    print('%-8s %-4s %-18s %-6s %s' % (role, num, scene, st, dt))
fails = [r for r in results if not r[3].startswith('OK')]
print('\nfailed:', len(fails))
sys.exit(1 if fails else 0)
