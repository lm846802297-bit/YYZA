#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_cg_white_frame.py —— CG「四周纯白边」门禁

🔴 为什么立它（2026-10-24 主人批准）：
立绘 alpha 门禁（check_spr_alpha_present）管「白底方块」，但 CG 是**全屏图**，
全不透明是**正常**的，套立绘判据会 100% 假阳（上轮实测 469/469）。
CG 真正的白底缺陷是**「图像四周留了一圈纯白框/边」**（出图时没裁干净，边缘留白边），
游戏里显示为 CG 外圈一道白框。

⭐ 关键判别（判据 35rc/35rp）：必须要求 **4 条边同时**近白，不是任一边——
  · 「白框白边」＝四条边**都**近乎全白（外圈一整圈白）⇒ 真缺陷
  · 「某条边是白墙/雪景/白裙」＝单边近白，另几边是场景色 ⇒ 合法场景，⛔ 不能判红
  阴性对照实测（2026-10-24）：cg/ 顶层 614 张真 CG，**0 张 4 边全近白>95%**；
  唯一单边近白的 `cg_nohu_strangle_from_behind`（两侧白墙 left/right=100%、
  top 58%/bot 37%）被「4 边全白」判据正确排除 ⇒ 全库 0 假阳、0 恒红（35km）。

判据：
  每边带宽 = min(宽,高) × 2%；该带宽内 min(R,G,B)>=248 的像素占比 = 该边近白率
  **4 边近白率**全部 >95% ⇒ 判「四周纯白框」，判红（rc=1）
  只有 1~3 边近白 ⇒ 合法场景，不判（只提示）。

射程：YYZA/game/images/cg/**顶层文件**（⛔ 不递归子目录——`cg_replay_dwm_cleaned/`、
   `thumbs/`、`_probe/` 是工作区/核验副本，不在本门禁射程；归档位 ⛔ 同样不扫）。
   2026-10-24 归档后：顶层 614 张真成品 CG（603 jpg+11 png），458 张 `_check_*`
   核验图已搬入 `images/_archive_cg_check_corner_20261024/`。
退出码：0 = 无四周白框 ｜ 1 = 有四周白框 ｜ 3 = 环境不满足（判据 35st：统一用 3，runner 判 ENV 不计 FAIL）

用法：
  python tools/check_cg_white_frame.py
  python tools/check_cg_white_frame.py --bare
"""
import argparse
import json
import os
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

BAND = 0.02          # 每边带宽 = 短边 × 2%
NEAR = 248           # 近白阈值：min(R,G,B) >= 248
ALL4_WL = 0.95       # 4 边全近白的判红阈值（4 边每个都要 >95%）
SINGLE_WL = 0.95     # 单边近白（合法场景）提示阈值

# ---- 「贴边纯黑残块」判据（2026-11-06 加 · 由 4 张真实缺陷触发）----------------
# 🔴 立因：给 d8 修错位 CG 时人工发现 4 张 CG 右下角各有一块**笔直边缘的纯黑矩形**
#   （cg_armor_pair_stair / cg_anastasia_corner_figure / cg_catscradle_star /
#    cg_storage_cement_floor，mtime 同为 2026-10-31 09:24＝同批产物）。
#   实测特征：块内 mean≈2、边界单像素突变（相邻像素 40~50 → 0），
#   **不是自然暗部**，而是出图/裁切时没填满的残留；1920x1080 图 1:1 上屏 ⇒ 玩家可见。
#   当时无任何器在管（白框器只看近白、孤儿器只看认领）⇒ 并入本器（同族：CG 边缘异常）。
#
# 判据（四角 40% 区内）：
#   近纯黑 = max(R,G,B) < DARK      （6：比 JPEG 噪声更低，只吃「死黑」）
#   该区近黑像素的外接框填充率 > FILL（0.85：方形残块的特征）且近黑像素 > MINPX（800）
#   ⇒ 判「贴边纯黑残块」。
# ⚠️ 假阳性规避（已实测）：整幅极暗的空镜（如 cg_l5_corner_shadow 近黑 54%、
#   cg_manor_paper_name 近黑 82%）会让外接框填满整块区域而命中 ⇒ 必须**排除「全区几乎全黑」**，
#   即要求该区非黑像素仍占一定比例（NONBLACK_MIN），才算「黑块嵌在正常画面里」。
#   另：极窄的黑边条（如 cg_replay_d3_storage 617x6px）面积小、肉眼不可见 ⇒ 用 MINPX 卡掉。
DARK = 6
FILL = 0.85
MINPX = 800
NONBLACK_MIN = 0.10   # 该区内非黑像素至少占 10%，否则视为「整幅极暗的空镜」而非残块
# 「死黑均匀度」：真残块是**均匀的死黑**，自然暗部仍有起伏。
#   实测对照（2026-11-06）：
#     真残块 cg_storage 原图 269x76  mean=0.03 std=0.23 p95=0.0  纯0占比 97.3%
#     自然暗部 anastasia 左下 118x41 mean=2.1  std=2.02 p95=6.0  纯0占比 13.8%
#   ⇒ 要求 纯0像素占比 >= PURE0_MIN，把自然暗部排除掉（否则重画后的暗场会误报）。
PURE0_MIN = 0.60

# 存量豁免表（点名制 · ⛔ 只许减不许增 · 过期即失效）
#   立因：判据上线时会检出「此前就存在」的缺陷。若一律判红 ⇒ 全局红灯 ⇒ 会被整条放行掉。
#   故按项目惯例（同 check_bg_layout / check_bg_namemap）建点名豁免，但**必须带 due**，
#   过期即回红，⛔ 不许变成永久豁免。
ALLOWLIST = os.path.join(HERE, "cg_dark_corner_allowlist.json")

try:
    import numpy as np
    from PIL import Image
except Exception as e:      # pragma: no cover
    print("环境不满足：缺少 numpy/Pillow（%s）" % e)
    sys.exit(3)          # 判据 35st：环境不满足 ⇒ 3（runner 判 ENV，⛔ 不计 FAIL）


def cg_dir():
    return os.path.join(WS, "YYZA", "game", "images", "cg")


def iter_cg_files():
    """⛔ 只扫 cg/ 顶层文件，⛔ 不递归子目录。

    原因（2026-10-24）：`cg/` 顶层 614 张是真成品 CG（唯一事实源）；
    `cg_replay_dwm_cleaned/`（去水印工作区，含 thumbs/457 ＋ orphan/7）与
    `thumbs/`、`_probe/`、`_archive*/` 都是**副本/工作区/核验物**——
    递归进去会让工作区白底副本污染假阳面（判据 35rc：报警即判据有病）。
    """
    base = cg_dir()
    if not os.path.isdir(base):
        return
    for fn in sorted(os.listdir(base)):
        p = os.path.join(base, fn)
        if os.path.isfile(p) and fn.lower().endswith((".jpg", ".jpeg", ".png")):
            yield p


def edge_white_ratios(arr):
    h, w = arr.shape[:2]
    band = max(1, int(round(min(h, w) * BAND)))
    band = min(band, h // 2, w // 2)          # 带宽不超过半幅，防小图越界
    near = arr.min(axis=2) >= NEAR
    return (float(near[0:band, :].mean()), float(near[-band:, :].mean()),
            float(near[:, 0:band].mean()), float(near[:, -band:].mean()))


def find_dark_corner_blocks(arr):
    """找「贴角、笔直边界、内部近纯黑」的矩形残块。

    🔴 算法演进（2026-11-06 两轮实测才定稿，⛔ 别退回去）：
      · 首版「该区内全部近黑像素的外接框 + 填充率」⇒ **漏报**：
        真黑块只有 269x76，但同区还有其他零散暗像素（甲胄阴影等），
        外接框被撑到 621x486 ⇒ 填充率稀释成 0.068 ⇒ 判不出来。
      · 二版「自边缘起找整行近黑>90% 的连续行」⇒ **全漏报**：
        黑块只占子区宽度的 31%（269/864），整行近黑率只有 0.311，
        永远够不到 0.90 的门槛。
      · ✅ 定稿「角点出发 + 沿边连续黑段」：
        从画面四角各自的角点像素出发，沿该角的两条边分别取**连续黑段**，
        二者长度即为黑块的宽/高，再用该框算填充率。
        实测 storage 原图：底边连续黑 269、右边连续黑 76 → 框填充率 **1.000**；
        重画后同位置：角点非黑 ⇒ 段长 0 ⇒ 不命中。既无漏报也无误报。
    """
    h, w = arr.shape[:2]
    dark = arr.max(axis=2) < DARK

    # 角名 -> (角点坐标, 沿"横向边"的方向, 沿"纵向边"的方向)
    corners = [
        ("右下", (h - 1, w - 1), -1, -1),
        ("左下", (h - 1, 0), +1, -1),
        ("右上", (0, w - 1), -1, +1),
        ("左上", (0, 0), +1, +1),
    ]
    hits = []
    for name, (cy, cx), dx, dy in corners:
        if not dark[cy, cx]:
            continue                      # 角点本身不是黑 ⇒ 该角无残块

        # 沿横边（固定 y=cy）取连续黑段的长度
        bw = 0
        x = cx
        while 0 <= x < w and dark[cy, x]:
            bw += 1
            x += dx
        # 沿纵边（固定 x=cx）取连续黑段的长度
        bh = 0
        y = cy
        while 0 <= y < h and dark[y, cx]:
            bh += 1
            y += dy

        if bw < 20 or bh < 20:            # 太窄不成块（含 6px 黑边条）
            continue
        if bw * bh < MINPX:
            continue

        # 用该宽高框出矩形，算填充率
        x0, x1 = (cx - bw + 1, cx) if dx < 0 else (cx, cx + bw - 1)
        y0, y1 = (cy - bh + 1, cy) if dy < 0 else (cy, cy + bh - 1)
        cell = dark[y0:y1 + 1, x0:x1 + 1]
        fill = float(cell.mean())
        n = int(cell.sum())

        if fill <= FILL:
            continue
        # 死黑均匀度：真残块几乎全为纯 0（无纹理），自然暗部有明显起伏 ⇒ 排除后者
        pure0 = float((arr[y0:y1 + 1, x0:x1 + 1].max(axis=2) == 0).mean())
        if pure0 < PURE0_MIN:
            continue
        hits.append((name, n, bw, bh, fill, pure0))
    return hits


def load_allowlist():
    """读存量豁免表 -> (entries dict, problems list)。

    problems 里放「过期 / 缺 due / 指向不存在的条目」，这些都会判红（⛔ 不许僵尸豁免）。
    """
    if not os.path.exists(ALLOWLIST):
        return {}, []
    try:
        with open(ALLOWLIST, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return {}, ["豁免表解析失败: %r" % (e,)]

    blk = (data or {}).get("stale_black_corner") or {}
    entries = blk.get("entries") or {}
    problems = []
    today = date.today()

    for name, ent in entries.items():
        if not isinstance(ent, dict):
            problems.append("%s: 条目格式不对（应为对象）" % name)
            continue
        due = (ent.get("due") or "").strip()
        if not due:
            problems.append("%s: 缺 due（⛔ 豁免必须有到期日）" % name)
            continue
        try:
            y, m, d = (int(x) for x in due.split("-"))
            if date(y, m, d) < today:
                problems.append("%s: 豁免已过期（due %s < 今天 %s）" % (name, due, today))
        except Exception:
            problems.append("%s: due 格式不是 YYYY-MM-DD（%r）" % (name, due))
    return entries, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bare", action="store_true")
    a = ap.parse_args()

    from collections import Counter as _Counter
    allow, allow_problems = load_allowlist()
    total, bad, singles, darkblk, allowed = 0, [], [], [], []
    size_report = _Counter()
    for p in iter_cg_files():
        try:
            arr = np.array(Image.open(p).convert("RGB"))
        except Exception:
            continue
        if arr.ndim != 3:
            continue
        total += 1
        _h, _w = arr.shape[:2]
        _ratio = _w / float(_h)
        if abs(_ratio - 16 / 9) < 0.02:
            size_report["A 1920x1080"] += 1
        elif abs(_ratio - 1057 / 1400) < 0.02:
            size_report["B 1057x1400"] += 1
        elif _h > _w:
            size_report["其它(竖幅) %dx%d" % (_w, _h)] += 1
        else:
            size_report["其它(横幅) %dx%d" % (_w, _h)] += 1
        t, b, l, r = edge_white_ratios(arr)
        vals = {"top": t, "bottom": b, "left": l, "right": r}
        if all(v > ALL4_WL for v in vals.values()):
            bad.append((p, vals))
        elif any(v > SINGLE_WL for v in vals.values()):
            singles.append((os.path.relpath(p, WS), vals))
        # 贴边纯黑残块（2026-11-06 加）
        hits = find_dark_corner_blocks(arr)
        if hits:
            rel = os.path.relpath(p, WS)
            stem = os.path.splitext(os.path.basename(p))[0]
            if stem in allow:
                allowed.append((rel, hits, allow[stem].get("due", "?")))
            else:
                darkblk.append((rel, hits))

    if not a.bare:
        for p, v in bad:
            print("  ❌ 四周白框  %-58s top%.0f%% bot%.0f%% left%.0f%% right%.0f%%"
                  % (os.path.relpath(p, WS), v["top"] * 100, v["bottom"] * 100,
                     v["left"] * 100, v["right"] * 100))
        for rel, hits in darkblk:
            for name, n, bw, bh, fill, nb in hits:
                print("  ❌ 贴边纯黑残块 %-52s %s %dx%d px  填充率%.0f%%  该区非黑%.0f%%"
                      % (rel, name, bw, bh, fill * 100, nb * 100))
        for rel, hits, due in allowed:
            print("  ⏭ 贴边纯黑残块（存量豁免至 %s） %-38s %s" % (due, rel, hits[0][0]))
        for rel, v in singles:
            hi = [k for k, x in v.items() if x > SINGLE_WL]
            print("  ⓘ 单边近白（合法场景，未判红） %-40s %s"
                  % (rel, "/".join(hi)))
    print("-" * 74)
    print("扫描 %d 张 CG ｜ 四周纯白框 %d ｜ 单边近白(合法) %d ｜ 贴边纯黑残块 %d ｜ 存量豁免 %d"
          % (total, len(bad), len(singles), len(darkblk), len(allowed)))

    # ---- 尺寸契约提示（⛔ 不判红）------------------------------------------------
    # 立因（2026-11-07）：`2026-10-31 09:24` 批 646 张里检出 7 张右下角残块。
    # 已确证的前提：**生成服务固定输出 2048x1223**（内容 2048x1152 ＋ 底部白条 71px，
    #   比例恒 1.6746）；而 art-bible §1.0 要求 A 类 1920x1080(16:9)。
    #   ⇒ 出图 → 落盘之间必然要「裁白条 + 改比例」，这一步没有统一脚本，
    #     每次靠手工/临时脚本 ⇒ 是这类边角残留的温床。
    # ⚠️ 但「是否 16:9」**不能判红**：`933x1400` 窄幅追叙、`646x1301` 平面图都是合法既有形态
    #   （`cg_frame` 有比例保护，见 systems/stage.rpy）。⇒ 只做**读数提示**，供落盘时自查。
    if size_report:
        print("\n  ⓘ 尺寸契约（art-bible §1.0：A 类 1920x1080／B 类 1057x1400；⛔ 不判红）:")
        for label, n in size_report.most_common(8):
            print("     %-18s %d 张" % (label, n))
        nonstd = sum(n for label, n in size_report.items() if label.startswith("其它"))
        if nonstd:
            print("     其它比例合计 %d 张（窄幅追叙/平面图属合法既有形态）" % nonstd)
    rc = 0
    # 僵尸豁免：登记了但图已不命中（说明已修好，条目该删）
    hit_stems = {os.path.splitext(os.path.basename(r))[0] for r, _h, _d in allowed}
    for name in allow:
        if name not in hit_stems:
            print("  ⚠️ 僵尸豁免：%s 已不再命中残块判据 ⇒ 请从豁免表删除该条目" % name)
            rc = 1
    if allow_problems:
        print("\n❌ 豁免表问题：")
        for pr in allow_problems:
            print("   · %s" % pr)
        rc = 1
    if bad:
        print("\n这些 CG 四周留了一圈纯白边（出图没裁干净）。")
        print("修法：裁掉外圈白边（按 4 边非白像素求最小外接矩形 crop），再重出。")
        rc = 1
    if darkblk:
        print("\n这些 CG 的角上有**笔直边缘的纯黑矩形残块**（出图/裁切没填满）。")
        print("判据：从四角角点出发，沿两条边各取连续近黑(max<6)段定出宽高；")
        print("      框填充率>85%、纯黑像素≥60%（真残块是均匀死黑）、宽高各≥20px。")
        print("修法：以原图为参考重出该图（⛔ 不要只做局部 inpaint——结构性画面会留涂抹感）。")
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
