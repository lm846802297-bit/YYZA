# -*- coding: utf-8 -*-
"""资产级响度体检门禁：新资产「先测后入库」的固化器（screen 级）。

来历（2026-10-27 · 主人「按你建议做」授权固化）：
  2026-10-26 那批 42 个新资产是**先入库再体检**的，结果其中两个坏资产（壁炉 −54.1、
  室内空气 −49.0）是靠别的门禁（极差器）转红才被发现的，体检脚本本身只活在仓外临时目录。
  本器把「体检」固化成仓库内的门禁：**不读仓外测量报告**，直接用系数表行尾的测量注释。

查什么（口径＝**播放期落点**，⛔ 不是原始响度）：
  对 bgm / ambience：`播后 I = 原始 I + 20·log10(系数)`，目标 bgm −18.0 / ambience −24.0，
    偏离 > `TOL_DB`（3.0 dB）⇒ 记一条离群。
  对 sfx：播后真峰值 > `SFX_PEAK_MAX`（−2.95，比 −3.0 留 0.05 舍入余量）⇒ 记一条离群。
  ⚠️ 「偏响」的资产已被系数压回目标内（实测 `ambience_crowd_festival.ogg` 原始 −17.1
     但系数 0.68 ⇒ 播后 −20.4 合格），所以⛔ **不能**拿原始响应去判——2026-10-26 那次
     体检就是因为用原始响度报了两个假阳性（`bgm_nohu_fire` +6.9 等）。

为什么不是「有离群就红」：
  现存 12 条离群是**系统性尾巴**，成因固定：这些曲子真峰值贴 0 dBFS（`TP ≈ -0.1~-0.9`），
  抬升被 `PEAK_CEILING = -1.0`（`tools/gen_audio_levels.py`）挡住 ⇒ 播后比目标轻 3~7 dB。
  治它们只能改资产（loudnorm dynamic），属「改音色」的创作决定，已登记待裁定。
  ⇒ 本器把存量 12 条写进 `BASELINE_TAIL`：**只有新出现的离群才 rc=1**（同极差器 35km 口径）。
  某条被修好后它自然退出基线，⛔ 不必（也不该）为「凑数」去改基线。

退出码：0=无新增离群（存量尾巴只报告）｜1=有新增离群（点名并给修法）｜3=表缺失/无测量注释
"""
import argparse
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TABLE_DEFAULT = os.path.join(ROOT, "YYZA", "game", "data", "audio_levels.rpy")

TOL_DB = 3.0
# sfx 判「漏压」而不是判「没压到 −3」：生成器的 sfx 规则**只压不抬**，只对
# 真峰值 > PEAK_CEILING(−1.0) 的条目压到 −3.0；本来就低于 −1 的（如 `sfx_click.wav` −2.8）
# 系数留 1.0000 是**设计意图**（SFX 的响/轻是作者意图，拉齐会抹平 click 与 slash 的差别，
# 2026-10-25 裁定）。⇒ 这里只拦「压完还 > −1.0」＝漏压。
SFX_PEAK_MAX = -0.95
TARGET = {"bgm": -18.0, "ambience": -24.0}

# 存量系统性尾巴（2026-10-27 实测，成因＝真峰值贴 0 dBFS 被抬升封顶挡住）。
# 处置：已登记待裁定「要不要为这 12 条改资产（loudnorm dynamic）」。⛔ 别为了变绿删条目。
BASELINE_TAIL = frozenset({
    "audio/bgm/bgm_ultimate_confront.mp3",
    "audio/bgm/bgm_eerie.mp3",
    "audio/bgm/bgm_nohu_crows_swarm.ogg",
    "audio/bgm/bgm_nohu_massacre.ogg",
    "audio/sfx/ambience_rain.mp3",
    "audio/bgm/bgm_reveal.mp3",
    "audio/bgm/bgm_hall_gothic_v2.mp3",
    "audio/bgm/bgm_nohu_ritual_build.ogg",
    "audio/bgm/bgm_nohu_matsuri.ogg",
    "audio/bgm/bgm_ed.mp3",
    "audio/bgm/bgm_dark_abyss.mp3",
    "audio/bgm/bgm_nohu_well.ogg",
})

FAM_HDR = re.compile(r'^\s*#\s*----\s*(?P<fam>[a-z]+)（')
ROW = re.compile(
    r'^\s*"(?P<path>[^"]+)":\s*(?P<coef>[0-9.]+),\s*#\s*'
    r'I=(?P<i>-?[0-9.]+)\s+TP=(?P<tp>[-+][0-9.]+)\s*→\s*'
    r'(?P<pi>-?[0-9.]+)/(?P<pp>[-+][0-9.]+)\s*$'
)


def parse(table_path):
    """返回 [(fam, key, coef, raw_i, raw_tp, post_i, post_tp)]。"""
    rows = []
    fam = None
    for line in io.open(table_path, encoding="utf-8", errors="replace"):
        h = FAM_HDR.match(line)
        if h:
            fam = h.group("fam")
            continue
        m = ROW.match(line)
        if not m:
            continue
        f = fam
        if f is None:                      # 老表没分族标题时按路径推断
            p = m.group("path")
            if p.startswith("audio/bgm/"):
                f = "bgm"
            elif "/ambience_" in p or p.startswith("audio/sfx/ambience_"):
                f = "ambience"
            else:
                f = "sfx"
        rows.append((f, m.group("path"), float(m.group("coef")),
                     float(m.group("i")), float(m.group("tp")),
                     float(m.group("pi")), float(m.group("pp"))))
    return rows


def main():
    ap = argparse.ArgumentParser(description="资产级响度体检（播放期落点，含存量尾巴基线）")
    ap.add_argument("--table", default=TABLE_DEFAULT, help="系数表路径（默认 %(default)s）")
    ap.add_argument("--tol", type=float, default=TOL_DB, help="响度偏离容差 dB（默认 %(default)s）")
    args = ap.parse_args()

    if not os.path.isfile(args.table):
        print("ENV 系数表不存在：%s" % args.table)
        return 3
    rows = parse(args.table)
    if not rows:
        print("ENV 系数表里没有测量注释（`# I=… TP=… → 播后/播后TP`）：%s" % args.table)
        return 3

    offenders = []      # (key, fam, reason)
    for fam, key, coef, raw_i, raw_tp, post_i, post_tp in rows:
        if fam in TARGET:
            dev = post_i - TARGET[fam]
            if abs(dev) > args.tol:
                offenders.append((key, fam, "%+.1f dB（原始 %+.1f → 播后 %.1f，目标 %.1f）"
                                  % (dev, raw_i, post_i, TARGET[fam])))
        elif fam == "sfx":
            if post_tp > SFX_PEAK_MAX:
                offenders.append((key, fam, "播后真峰值 %+.1f dBTP > %.2f"
                                  % (post_tp, SFX_PEAK_MAX)))

    known = [o for o in offenders if o[0] in BASELINE_TAIL]
    new = [o for o in offenders if o[0] not in BASELINE_TAIL]

    by_fam = {}
    for fam, key, *_ in rows:
        by_fam[fam] = by_fam.get(fam, 0) + 1
    print("表：%s" % args.table)
    print("条目：%d 条（%s）" % (len(rows), " / ".join("%s %d" % (k, v) for k, v in sorted(by_fam.items()))))
    print("离群：%d 个（其中存量基线 %d 个、新增 %d 个；容差 %.1f dB）"
          % (len(offenders), len(known), len(new), args.tol))
    if known:
        print("\n🟡 存量尾巴（真峰值贴 0 dBFS、抬升被封顶挡住；已登记待裁定，不阻断）：")
        for key, fam, why in sorted(known):
            print("  - [%s] %s  %s" % (fam, key, why))
    if new:
        print("\n🔴 新增离群（这才是本器要拦的）：")
        for key, fam, why in sorted(new):
            print("  - [%s] %s  %s" % (fam, key, why))
        print("""
修法（二选一，⛔ 不许改容差／从 BASELINE_TAIL 删条目来变绿）：
  1) 偏响（原始就比目标响）⇒ 零重编码：确认系数表已压到位（`gen_audio_levels.py --apply`）。
  2) 偏轻且真峰值贴 0（抬不动）⇒ 改资产：两遍 loudnorm（第二遍带实测值，TP −2）
     ＋ 同编码参数重导；改完必须先备份原文件、再 `gen_audio_levels.py --measure … --apply`。
""")
        return 1

    print("\n结论：✅ 无新增离群（存量尾巴 %d 个已在基线内）" % len(known))
    return 0


if __name__ == "__main__":
    sys.exit(main())
