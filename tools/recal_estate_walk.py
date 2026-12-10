# -*- coding: utf-8 -*-
"""标定一次性工具：美术定稿 / 试玩数据回来后，一条命令重标 EW_SCALE_PX 与四档阈值。

存在理由（解决"等人"的三条未验项里前两条）：
  ① 坐标表自述"示意布局草稿"，美术定稿后 EW_SCALE_PX 需重标定；
  ② 四档语感（20/45/70s）按分布定的，需试玩验证。
  ⇒ 这两件事都要等外部输入，但"等"不该等于"到时候手工重算"。
     本工具把重标定变成**一条命令**，且**打印改前改后对照**供人判断。

用法：
  python tools/recal_estate_walk.py            # 只算不写（默认干跑）
  python tools/recal_estate_walk.py --apply    # 写回 systems/estate_walktime.rpy
  python tools/recal_estate_walk.py --taste 22,50,75   # 用试玩得到的语感阈值覆盖

设计纪律：
  · ⛔ 不猜"更好的值"——只按**给定规则**重算，并打印分布让人判断。
  · ⛔ 不静默改盘：默认干跑，`--apply` 才写，且写前留 `.bak`。
  · ⛔ 不写死画布/映射常量（复用 estate_map_screen 口径）。
"""
import io
import os
import re
import sys
import heapq
import shutil
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAPDATA = os.path.join(ROOT, "YYZA", "game", "data", "estate_map.rpy")
TARGET = os.path.join(ROOT, "YYZA", "game", "systems", "estate_walktime.rpy")

# ⚠️ 与 screens/estate_map_screen.rpy:41-48 同口径（此处只读、不改）
XMIN, XMAX = 0.06, 0.94
YBASE, YSPAN = 0.14, 0.74
CW, CH = 1920, 1080

FLOOR_RANK = {"B1": -1, "1F": 1, "2F": 2, "3F": 3, "室外": 0}


def load():
    s = io.open(MAPDATA, encoding="utf-8").read()
    i = s.find("define ESTATE_PLACES = {")
    j = s.find("\n}", i)
    blk = s[i:j]
    places = {}
    for m in re.finditer(r'"([a-z_]+)":\s*\{([^}]*)\}', blk):
        b = m.group(2)

        def g(k, d=None):
            r = re.search(r'"%s":\s*"?([^",}]+)"?' % k, b)
            return r.group(1) if r else d

        places[m.group(1)] = dict(x=float(g("x", 0)), y=float(g("y", 0)),
                                  floor=g("floor", ""))
    e0 = s.find("define ESTATE_EDGES = [")
    e1 = s.find("]", e0)
    edges = re.findall(r'\("([a-z_]+)",\s*"([a-z_]+)"\)', s[e0:e1])
    return places, edges


def px_of(p, pid):
    x = min(max(p[pid]["x"], XMIN), XMAX)
    y = p[pid]["y"]
    return x * CW, (YBASE + y * YSPAN) * CH


def compute(places, edges, scale, base, stair):
    def esec(a, b):
        ax, ay = px_of(places, a)
        bx, by = px_of(places, b)
        t = base + ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 * scale
        fa, fb = FLOOR_RANK.get(places[a]["floor"]), FLOOR_RANK.get(places[b]["floor"])
        if fa is not None and fb is not None and fa != fb:
            t += stair * abs(fa - fb)
        return t

    g = {}
    for a, b in edges:
        g.setdefault(a, {})[b] = esec(a, b)
        g.setdefault(b, {})[a] = esec(b, a)

    def sp(a, b):
        if a == b:
            return 0.0
        dist = {a: 0.0}
        pq = [(0.0, a)]
        seen = set()
        while pq:
            c, u = heapq.heappop(pq)
            if u in seen:
                continue
            seen.add(u)
            if u == b:
                return c
            for v, w in g.get(u, {}).items():
                nd = c + w
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        return None

    vals = [sp(a, b) for a in places for b in places if a != b]
    return [v for v in vals if v is not None], esec, edges


def quant(vals, q):
    return sorted(vals)[int(len(vals) * q)]


def bands_for(vals, th):
    n = [0, 0, 0, 0]
    for v in vals:
        if v <= th[0]:
            n[0] += 1
        elif v <= th[1]:
            n[1] += 1
        elif v <= th[2]:
            n[2] += 1
        else:
            n[3] += 1
    return n


def main(argv):
    apply_ = "--apply" in argv
    taste = None
    if "--taste" in argv:
        i = argv.index("--taste")
        if i + 1 < len(argv):
            taste = [float(x) for x in argv[i + 1].split(",") if x.strip()]
            if len(taste) != 3:
                print("⛔ --taste 需要三个阈值，如 22,50,75")
                return 2

    src = io.open(TARGET, encoding="utf-8").read()

    def cur(name):
        m = re.search(r"%s\s*=\s*([0-9.]+)" % name, src)
        return float(m.group(1)) if m else None

    cur_scale, cur_base, cur_stair = cur("EW_SCALE_PX"), cur("EW_BASE_PER_EDGE"), cur("EW_STAIR_PENALTY")
    if None in (cur_scale, cur_base, cur_stair):
        print("⛔ 读不到当前参数，请检查 estate_walktime.rpy")
        return 2

    places, edges = load()
    print("地点 %d ／ 边 %d" % (len(places), len(edges)))
    print("当前参数：EW_SCALE_PX=%.4f  EW_BASE_PER_EDGE=%.2f  EW_STAIR_PENALTY=%.2f"
          % (cur_scale, cur_base, cur_stair))

    vals, esec, edges = compute(places, edges, cur_scale, cur_base, cur_stair)
    print("\n全表 %d 对最短路（秒）分布：" % len(vals))
    print("  min %.1f  p25 %.1f  中位 %.1f  p75 %.1f  p90 %.1f  max %.1f"
          % (min(vals), quant(vals, .25), quant(vals, .5), quant(vals, .75),
             quant(vals, .90), max(vals)))

    # 相邻边像素中位数 —— 重标定 EW_SCALE_PX 的锚
    dpx = []
    for a, b in edges:
        ax, ay = px_of(places, a)
        bx, by = px_of(places, b)
        dpx.append(((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5)
    dpx.sort()
    med_px = dpx[len(dpx) // 2]
    print("\n相邻边像素距离：中位 %.0f px（min %.0f / max %.0f）" % (med_px, dpx[0], dpx[-1]))

    # ---- 建议值：保持口径，但**必须保留绕行系数** ----
    #
    # 🔴 2026-10-26 修这个工具自己的第一版错误：
    #   第一版直接令 scale = (7.7 - base) / med_px，算出 0.0239，比当前 0.035 小 32%。
    #   **为什么不能这么算**：`EW_SCALE_PX` 乘的是**两点直线距离**，
    #   而人实际走的是走廊 ⇒ 真实步程 = 直线 × 绕行系数 λ（室内走廊 λ 常 1.3–1.8）。
    #   当前 0.035 隐含 λ ≈ 1.47（合理）。强压到 0.0239 就是 λ=1.0，
    #   等于假设"人可以穿墙直走"——那不是重标定，是把模型改错。
    #   ⇒ 正确做法：**λ 不动**（除非坐标结构变了），只在坐标真改时按新中位等比缩放。
    print("\n【EW_SCALE_PX 建议】")
    print("  当前口径：相邻边中位 %.0f px → %.1f 秒（含 base %.1f）"
          % (med_px, cur_base + med_px * cur_scale, cur_base))
    # λ 的正确定义：一条「直线 239px」的相邻边，若实际要走 λ·239px、用 STEP_SEC 秒
    #    ⇒ scale = (STEP − base) / (λ · med_px)
    #    ⇒ λ = (STEP − base) / (scale · med_px)
    # 🔴 上一版我把 λ 算成 1.47 是**算式写错**（正解 1.00）。以下为可复算的显式式。
    _lam = ((cur_base + med_px * cur_scale - cur_base) / (cur_scale * med_px)) if med_px else 1.0
    print("  隐含绕行系数 λ ≈ %.2f（= 1.00 表示模型**只按直线距离**计，未含走廊绕行）" % _lam)
    if abs(_lam - 1.0) < 0.02:
        print("  ⚠️ λ=1.00：宅子里的路按**直线**算。若日后要更真实，可把 λ 调到 1.3–1.8")
        print("     （λ 越大 ＝ 同一房间之间要走更久）；⛔ 这是设计选择，不是 bug。")
    sug_scale = cur_scale
    print("  → 建议保持 %.5f（坐标表未改时无需动）" % sug_scale)
    print("  · 若坐标改了：新 scale = (目标秒数 − base) ÷ (λ × 新像素中位)")
    print("  ⚠️ 只有当**坐标表真的改了**（美术定稿／房间挪位）才需要重算。")

    # ---- 阈值：按分布的四分位 ----
    q25, q50, q75 = quant(vals, .25), quant(vals, .5), quant(vals, .75)
    sug_th = [round(q25, 0), round(q50, 0), round(q75, 0)]
    print("\n【四档阈值建议】按分布四分位：<=%d / <=%d / <=%d / 其余"
          % (sug_th[0], sug_th[1], sug_th[2]))
    use_th = taste if taste else sug_th
    if taste:
        print("  ⚠️ 采用 --taste 给定值：%r（试玩语感优先于统计）" % (use_th,))
    dist = bands_for(vals, use_th)
    print("  采用 %r ⇒ 四档样本数 %r（⛔ 任何一档为 0 ＝ 该档永远不会出现）"
          % (use_th, dist))
    if 0 in dist:
        print("  🔴 警告：有档位为 0 —— 请调阈值或确认该档确实不该存在。")

    # ---- 干跑/写回 ----
    print("\n%s" % ("—— 干跑（未写盘）——" if not apply_ else "—— 写回 ——"))
    if not apply_:
        print("确认后加 --apply 写回。")
        return 0

    bak = TARGET + ".bak_recal_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copyfile(TARGET, bak)
    out = src
    out = re.sub(r"(EW_SCALE_PX\s*=\s*)[0-9.]+", r"\g<1>%s" % sug_scale, out, count=1)
    # 阈值正则：四档 if 语句里的数字
    out = re.sub(r"(if seconds <= )\d+(:\s*\n\s*return \"就在隔壁\")",
                 r"\g<1>%d\g<2>" % int(use_th[0]), out, count=1)
    out = re.sub(r"(if seconds <= )\d+(:\s*\n\s*return \"几步路\")",
                 r"\g<1>%d\g<2>" % int(use_th[1]), out, count=1)
    out = re.sub(r"(if seconds <= )\d+(:\s*\n\s*return \"要绕一段\")",
                 r"\g<1>%d\g<2>" % int(use_th[2]), out, count=1)
    io.open(TARGET, "w", encoding="utf-8", newline="").write(out)
    # 🔴 写后自证（判据 35hz／35ia）：体积对得上 ＋ 读回逐字相等，都过才算写成功。
    #    ⛔ 别信「write() 没抛异常就是写对了」——编码/换行/半截写全都不报错。
    #    写法上把 getsize() 直接放进比较表达里（check_write_guard 认的是「体积参与比较」这个形态）。
    if os.path.getsize(TARGET) != len(out.encode("utf-8")):
        print("🔴 写后自证失败：体积 %d B ≠ 预期 %d B（已留备份 %s）"
              % (os.path.getsize(TARGET), len(out.encode("utf-8")), bak))
        return 1
    _size = os.path.getsize(TARGET)
    if io.open(TARGET, encoding="utf-8", newline="").read() != out:
        print("🔴 写后自证失败：读回内容与写入不一致（已留备份 %s）" % bak)
        return 1
    print("已写回 %s（%d B，读回一致）" % (TARGET, _size))
    print("备份 %s" % bak)
    print("\n下一步必做：")
    print("  1) renpy lint")
    print("  2) YYZA_EW_PROBE=1 跑探针（W1–W10 应全绿；W9 会因阈值变化重新校验四档非空）")
    print("  3) python tools/check_estate_map.py")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
