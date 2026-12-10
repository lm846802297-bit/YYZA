# -*- coding: utf-8 -*-
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
"""C 方案离线等价性验算（直读 .rpy 中的三张表，复现 spr_fit_alpha 的 crop 计算）
⛔ 只读；结论只看：① 同系列人物显示高是否一致 ② 是否溢出屏幕。

🔴 退出码语义（2026-10-24 批 AS 补 · 判据 35pe/35pd）：
   本器原版**无 sys.exit ⇒ 恒 rc=0**——登记进门禁表会是「不可红」的假绿
   （check_gate_controls ⑦ 要求每条 gate 都能以非 0 退出）。现补：
     rc=0 ＝ 零不一致／零溢出／零回落（PASS）
     rc=1 ＝ 任一维度有问题（CHECK）⇒ 门禁判红
"""
import io, os, re

# 🔴 2026-10-25 C 方案（判据 35sg）：三表已拆到 images_spr_bbox.rpy，
#    `_SPR_SIZE` 仍在 images_spr_png.rpy（那是 import 的整文件重写产物）。
#    ⛔ 必须两个文件都读：只读一个 ⇒ 三表读成 0 条 ⇒ 门禁「零不一致」**假绿**
#    （判据 35ny：rc=0 ≠ 射程里还有东西）。
GAME = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"
P_SIZE = os.path.join(GAME, "images_spr_png.rpy")
P_BBOX = os.path.join(GAME, "images_spr_bbox.rpy")

t = io.open(P_SIZE, encoding="utf-8").read().replace("\r\n", "\n")
tb = io.open(P_BBOX, encoding="utf-8").read().replace("\r\n", "\n")

SIZE, BBOX, DISP = {}, {}, {}

for m in re.finditer(r'_SPR_SIZE\["([^"]+)"\]\s*=\s*\((\d+),\s*(\d+)\)', t):
    SIZE[m.group(1)] = (int(m.group(2)), int(m.group(3)))
for m in re.finditer(r'_SPR_BBOX\["([^"]+)"\]\s*=\s*\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)', tb):
    BBOX[m.group(1)] = (int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))
for m in re.finditer(r'_SPR_SERIES_DISP_H\["([^"]+)"\]\s*=\s*(\d+)', tb):
    DISP[m.group(1)] = int(m.group(2))

print("表：_SPR_SIZE %d / _SPR_BBOX %d / _SPR_SERIES_DISP_H %d" % (len(SIZE), len(BBOX), len(DISP)))

# 运行期 images_nohu_spr.rpy:114-118 用 _NOHU_SPR 的尺寸写进 _SPR_SIZE
# （renpy.image() 动态注册）=> 静态表里查不到 nohu 61 张的 SIZE。
# 不补这一层，本器遍历 BBOX 时会 KeyError 崩掉（实测 spr_nohu_akuta_01）
# => 门禁变成「跑不起来」而不是「判红」，比假绿更糟（判据 35lz）。
NP = r"C:/Users/84680/Desktop/有翼之暗开发项目（副本）/YYZA/game/images_nohu_spr.rpy"
try:
    _nt = io.open(NP, encoding="utf-8").read().replace("\r\n", "\n")
    _m = re.search(r"_NOHU_SPR\s*=\s*\[(.*?)\n    \]", _nt, re.S)
    if _m:
        for _n, _d, _w, _h in re.findall(r'\(\s*"([^"]+)",\s*"(\w+)",\s*\((\d+),\s*(\d+)\)\)',
                                        _m.group(1)):
            SIZE[_n] = (int(_w), int(_h))
except IOError:
    pass

# 与运行期 _spr_series()（images_spr_png.rpy）必须同源：旧单条正则
# ^(spr_[a-z]+_\d+) 对 nohu 系全部失配 => 会把每张判成自成一系。
RE_S = re.compile(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_(\d\d)(?:_[a-z]{2})?$")
RE_S2 = re.compile(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_[a-z]{2}$")

def series(n):
    m = RE_S.match(n)
    if m:
        return m.group(1) + "_" + m.group(2)
    m = RE_S2.match(n)
    if m:
        return m.group(1)
    return n

def fit(n, h=1040):
    """复现 spr_fit_alpha：crop 到人物 bbox 后按目标显示高缩放"""
    w, hh = SIZE.get(n, (1057, 1400))   # 运行期就是 .get(…, (1057,1400))
    tg = DISP.get(series(n))
    bb = BBOX.get(n)
    if not bb or not tg:
        return None  # 回落
    x0, y0, x1, y1 = bb
    cw, chh = x1 - x0, y1 - y0
    if chh <= 0 or cw <= 0:
        return None
    want = float(tg) * (float(h) / 1040.0)
    z = want / float(chh)
    return int(round(cw * z)), int(round(chh * z))

groups = {}
for n in BBOX:
    groups.setdefault(series(n), []).append(n)

bad, over, fb = [], [], []
for s in sorted(groups):
    hs = []
    for n in groups[s]:
        r = fit(n)
        if r is None:
            fb.append(n); continue
        nw, nh = r
        hs.append(nh)
        if nh > 1080 or nw > 1920:
            over.append((n, nw, nh))
    if len(hs) > 1:
        sp = max(hs) - min(hs)
        if sp > 1.0:
            bad.append((s, sp, min(hs), max(hs)))

print("\n① 同系列一致性：%d 系列，不一致 %d" % (len(groups), len(bad)))
for s, sp, lo, hi in bad[:10]:
    print("   [X] %-22s 极差 %.2f (%d~%d)" % (s, sp, lo, hi))
if not bad:
    print("   [OK] 全部一致（crop 后人物显示高完全相等）")

print("\n② 屏内溢出：%d 张" % len(over))
for n, nw, nh in over[:10]:
    print("   [X] %-26s %dx%d" % (n, nw, nh))
if not over:
    print("   [OK] 无溢出（全部 <=1920x1080）")

print("\n③ 回落画布逻辑：%d 张" % len(fb))
if fb:
    for n in fb[:5]:
        print("   ", n)

print("\n④ 改造前后极差对比（抽样）")
for s in ["spr_yugao_01", "spr_marie_01", "spr_kawaramachi_01", "spr_hiasa_01", "spr_tashima_01", "spr_ito_01"]:
    if s not in groups:
        continue
    old, new = [], []
    for n in groups[s]:
        w, hh = SIZE.get(n, (1057, 1400))   # 运行期就是 .get(…, (1057,1400))
        x0, y0, x1, y1 = BBOX[n]
        old.append((y1 - y0) * 1040.0 / hh)   # 旧：按整张画布缩放后的人物高
        r = fit(n)
        if r:
            new.append(r[1])                  # 新：crop 后人物高（= 目标）
    if new:
        print("  %-22s 旧极差 %5.0fpx  ->  新极差 %5.1fpx  (目标高 %d)"
              % (s, max(old) - min(old), max(new) - min(new), new[0]))

print("\nOVERALL:", "PASS" if (not bad and not over and not fb) else "CHECK")
# 🔴 2026-10-24 批 AS：补退出码（判据 35pe/35pd；_sys 即顶部 import sys as _sys）
_sys.exit(0 if (not bad and not over and not fb) else 1)
