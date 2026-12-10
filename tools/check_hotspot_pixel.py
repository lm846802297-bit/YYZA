# -*- coding: utf-8 -*-
"""tools/check_hotspot_pixel.py — 「热点命中区是否指向目标物件」的像素级筛查器（2026-10-29）。

## 为什么需要它

`check_scene_semantics.py` 第④条只断言「`wants` 这个词在该站点的 `visible` 清单里」——
它管**词表**，⛔ 不管**像素**。实证缺口（判据 35xb 同族）：

`lake_boat.lb_peony` 坐标 (0.322,0.421) **完全合法**（在屏内、不与邻居重叠、
`wants='牡丹纹春衫'` 也确实在 `visible` 里），但把玩家实际点击的 **120×120 命中区**画出来看，
**大牡丹在框外左上、框内只擦到花瓣边缘**（目标色密度 1.37%）。移到 (0.239,0.406) 后 **15.47%**。
⇒ 这是一整类「坐标合法但不指向目标」的缺陷，此前**没有任何器在管**。

## 设计原则（⛔ 不许改）

1. **白名单式**：只对**已标定色彩特征**的 `wants` 类型做断言（见 `KIND_RULES`），
   其余一律 `SKIP`。⛔ 不做「56 个词全上」——「吊灯」「门环」没有可靠的色彩特征，
   硬套阈值只会产出噪声，最后被人关掉。
2. **只提示不拦**（`rc=2`）：色密度低**可能是**落点偏（如 `lb_peony`），
   也可能是该物件本身在画面里占比小（如「缆绳孔」只有几十像素）。
   ⇒ 报 WAR​N 供人看，⛔ 不进退出码。
3. **零候选守卫**：如果一张图都没读到 / 一个可测热点都没有 ⇒ **FAIL**（扫描面异常不许静默通过）。
4. **跨图上屏用证据图全图判**（2026-11-16 加）：`scene_semantics` 的 `evidence` 指向
   **另一张图**时，底图热点框里当然可能没有目标物（如 `ossuary.obs_bloodstain`
   底图是柩内特写、无地面）。此时改判 `evidence` 图**全图**的色密度，
   标签记 `EVID`；⛔ 不拿底图坐标硬判，也不把这类记成「落点偏」。

## KIND_RULES（词 → 色彩特征）

| 关键词命中 | 判据 | 阈值（120×120 内占比） |
| --- | --- | --- |
| 血 | `max<165 & sat>0.35 & R−G>40 & R−B>32` | ≥ 1.5% |
| 2号／字样 | `B−R>6 & B−G>2` | ≥ 3% |
| 牡丹／花纹 | `R−G>45 & R−B>40 & 95<max<215` | ≥ 3% |
| 木／棺／桌／门／架／笼／拱／板（木质类） | `sat<0.30 & 40<max<165` | ≥ 25% |
| 枯藤／植被 | `G 最高 & G−R>6 & G−B>6` | ≥ 8% |

⚠️ 阈值全部来自实测标定（`lake_boat` 修前 1.37% / 修后 15.47%），
⛔ 别凭感觉改；改前先用 `--calibrate` 看全库分布。

用法：
    python tools/check_hotspot_pixel.py            # 正常跑（rc=2 表示仅有提示）
    python tools/check_hotspot_pixel.py --calibrate  # 打印每个热点的实测密度，供标定
    python tools/check_hotspot_pixel.py --list       # 只列可测/跳过分类
"""
from __future__ import annotations

import argparse
import ast
import io
import os
import re
import sys

# 🔴 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
GAME = os.path.join(ROOT, "YYZA", "game")
SITES_FP = os.path.join(GAME, "data", "investigation_sites.rpy")
SEM_FP = os.path.join(GAME, "data", "scene_semantics.rpy")

BOX = 120          # 命中区边长（与 systems 的 hotspot_pos 常量一致，⛔ 别改）

# 词 → (判据器, 阈值%)
KIND_RULES = [
    (("血",), "blood", 1.5),
    (("2号", "字样", "字样"), "blue", 3.0),
    (("牡丹", "花纹"), "peony", 3.0),
    # ⚠️ wood 类**只收「靠木材表面占画面」的大物件**。首版写 "木/棺/桌/门/架/笼/拱/板/墙/椅/窗"
    #   过宽 ⇒ 把「门楣油灯」「门锁」也算 wood（实测密度 0.01%/18.67%）⇒ 14 个 WARN 里大半是这类假阳。
    #   现在只保留「整片木结构」：门板/书架/长椅/铁笼/拱廊/抽屉/矮桌/船板/木质棺。
    # ⚠️ 铁/金属件 ⛔ 不能归 wood：实测 `rp_vines`（wants='铁艺拱廊'）wood 密度 0.44%
    #   是**正确结果**（画面是铁艺，不是木头），归 wood 只会产出假阳。
    (("门板", "书架", "长椅", "抽屉", "矮桌", "船板", "木质棺", "木质门", "木门"),
     "wood", 25.0),
    # 铁艺／金属：低饱和偏冷（B≥R）且中低亮度。阈值 6% 来自实测标定。
    (("铁", "金属", "铜"), "metal", 6.0),
    # ⚠️ 「花盆」⛔ 不能归 plant：花盆是**陶土器皿**，画面里常是极暗褐色
    #   （实测 `gh_pots` 区均 RGB=(27,29,25)，植被密度仅 4.57%）⇒ 归 plant 必假阳。
    #   「盆栽」含植物本身，保留；「花盆」单列到 pot（陶土色）。
    (("枯藤", "植被", "盆栽"), "plant", 8.0),
    (("花盆", "陶", "瓮"), "pot", 8.0),
]


def _load_define(path, name):
    if not os.path.exists(path):
        return {}
    t = io.open(path, encoding="utf-8").read()
    m = re.search(r"define\s+%s\s*=\s*" % re.escape(name), t)
    if not m:
        return {}
    i, depth, start, j, in_str = m.end(), 0, None, m.end(), None
    while j < len(t):
        ch = t[j]
        if in_str:
            if ch == "\\":
                j += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "#":
            nl = t.find("\n", j)
            j = len(t) if nl < 0 else nl
            continue
        elif ch in "{[":
            if start is None:
                start = j
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    return ast.literal_eval(t[start:j + 1])
                except Exception:
                    return {}
        j += 1
    return {}


def _image_path(cg_name):
    """cg 图名 → 绝对路径（Ren'Py 图像路径相对 YYZA/game/）。"""
    src = ""
    for f in ("images_bg.rpy", "images_cg.rpy"):
        p = os.path.join(GAME, f)
        if os.path.exists(p):
            src += io.open(p, encoding="utf-8").read()
    m = re.search(r'^image\s+%s\s*=\s*(?:Transform\s*\(\s*)?["\']([^"\']+)' % re.escape(cg_name), src, re.M)
    if not m:
        return None
    p = os.path.join(GAME, m.group(1))
    return p if os.path.exists(p) else None


def classify(wants):
    """wants 词 → (kind, threshold) 或 None（不测）。⛔ 按顺序命中即停。"""
    if not wants:
        return None
    for words, kind, th in KIND_RULES:
        if any(w in wants for w in words):
            return kind, th
    return None


def _color_mask(arr, kind):
    """按 kind 返回布尔掩码（arr 为 H×W×3 RGB）。density 与 density_full 共用。"""
    r, g, b = arr[..., 0].astype(int), arr[..., 1].astype(int), arr[..., 2].astype(int)
    mx = arr.max(axis=2).astype(int)
    mn = arr.min(axis=2).astype(int)
    sat = (mx - mn) / (mx + 1e-6)
    if kind == "blood":
        m = (mx < 165) & (sat > 0.35) & (r - g > 40) & (r - b > 32)
    elif kind == "blue":
        m = (b - r > 6) & (b - g > 2)
    elif kind == "peony":
        m = (r - g > 45) & (r - b > 40) & (mx > 95) & (mx < 215)
    elif kind == "wood":
        # ⚠️ 首版 `sat<0.30 & mx>40` 过窄：实测 `mk_door` 区均 RGB=(100,81,48) 是**暖褐色**
        #   （sat≈0.52 被排除）、`amb_desk` 区均 (23,20,15) 是**极暗木**（mx<40 被排除）
        #   ⇒ 两处都误报。木材在画面里可以是暖褐或极暗，判据改为「低温差棕色调」：
        #   R≥G≥B（棕）且 R−B 不太悬殊，亮度不限。
        m = (r >= g - 6) & (g >= b - 6) & ((r - b) < 90) & (mx < 210)
    elif kind == "metal":
        # 铁艺：低饱和、蓝≥红（冷色金属），中低亮度
        m = (sat < 0.35) & (b >= r - 8) & (mx > 25) & (mx < 190)
    elif kind == "pot":
        # 陶土：暖褐、低饱和、暗（R≥G≥B 且 R−B 小）
        m = (r >= g - 4) & (g >= b - 4) & ((r - b) < 45) & (mx < 120)
    elif kind == "plant":
        m = (g >= r) & (g >= b) & (g - r > 6) & (g - b > 6)
    else:
        return None
    return m


def density(arr, cx, cy, kind):
    """以 (cx,cy) 为中心的 BOX×BOX 命中区内，目标色彩占比（%）。"""
    H, W = arr.shape[:2]
    x0, y0 = int(cx) - BOX // 2, int(cy) - BOX // 2
    x0 = max(0, min(x0, W - BOX))
    y0 = max(0, min(y0, H - BOX))
    s = arr[y0:y0 + BOX, x0:x0 + BOX]
    if s.size == 0:
        return 0.0
    m = _color_mask(s, kind)
    if m is None:
        return 0.0
    return float(m.mean() * 100.0)


def density_full(arr, kind):
    """整幅图内目标色彩占比（%）。用于 `evidence` 指向**另一张上屏图**的热点。"""
    m = _color_mask(arr, kind)
    if m is None:
        return 0.0
    return float(m.mean() * 100.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true", help="打印实测密度，供标定")
    ap.add_argument("--list", action="store_true", help="只列可测/跳过分类")
    args = ap.parse_args()

    try:
        import numpy as np
        from PIL import Image
    except Exception as e:
        print("ENV：缺 numpy/PIL（%s）" % e)
        return 3

    sites = _load_define(SITES_FP, "INVESTIGATION_SITES")
    sem = _load_define(SEM_FP, "SCENE_SEMANTICS")
    if not sites:
        print("⛔ 站点表读取失败：%s" % SITES_FP)
        return 1
    if not sem:
        print("⛔ 标注表读取失败：%s" % SEM_FP)
        return 1

    print("=" * 78)
    print("热点命中区像素判据（wants 所指之物是否真的落在 120×120 里）")
    print("=" * 78)

    img_cache = {}
    tested = skipped = evidence_n = 0
    warns = []
    missing_img = []

    for sid, rec in sem.items():
        # 🔴 必须用**实际上屏的图**：`no_bg=True` 站点（二周目异变三站）勘验屏不画 `cg`，
        #   叠在 label 侧 `get_week2_bg_progressive(...)` 的动态变体上 ⇒ 核验要看 `variant_bg`。
        #   ⚠️ 首版只看 `cg` ⇒ `greenhouse` 用了**一周目茂盛版**去核废墟文案，
        #   实测 `gh_planter` 得 4.32%（误报 WARN）；换 `bg_greenhouse_ruins` 后是 30.42%（达标）。
        #   本仓已有此教训（判据 35xi）：取错上屏形态 ⇒ 结论必错。
        _site = sites.get(sid) or {}
        cg = rec.get("variant_bg") or _site.get("cg")
        spots = rec.get("hotspots") or {}
        for hid, h in spots.items():
            if h.get("state") != "present":
                continue
            kind = classify(h.get("wants"))
            if kind is None:
                skipped += 1
                continue
            spot = next((x for x in (_site.get("hotspots") or [])
                         if x.get("id") == hid), None)
            if not spot:
                continue
            tested += 1
            k, th = kind

            # ⭐ 2026-11-16：`evidence` 指向**另一张上屏图**时，底图坐标不再适用。
            #   实证 `ossuary.obs_bloodstain`：底图是柩内特写（无地面）⇒ 血密度 0.00%，
            #   真实画面证据在点击后上屏的 `cg_ossuary_bloodstain`（全图 1.82%）。
            #   此时按**证据图全图**判 `wants` 是否存在，⛔ 不拿底图热点框硬判。
            ev = h.get("evidence")
            if ev and ev != cg:
                evidence_n += 1
                if ev not in img_cache:
                    p = _image_path(ev)
                    img_cache[ev] = None if not p else np.asarray(Image.open(p).convert("RGB"))
                    if p is None:
                        missing_img.append((sid, ev))
                arr = img_cache[ev]
                if arr is None:
                    warns.append((sid, hid, k, 0.0, th, "证据图缺失:%s" % ev))
                    continue
                d = density_full(arr, k)
                flag = "EVID" if d >= th else "WARN"
                line = "  %s %-16s %-20s %-6s %6.2f%% (阈 %4.1f%%) ← evidence=%s 全图" % (
                    flag, sid, hid, k, d, th, ev)
                if args.calibrate or flag.strip() == "WARN":
                    print(line)
                if flag.strip() == "WARN":
                    warns.append((sid, hid, k, d, th, "证据图全图"))
                continue

            if cg not in img_cache:
                p = _image_path(cg) if cg else None
                img_cache[cg] = None if not p else np.asarray(Image.open(p).convert("RGB"))
                if p is None:
                    missing_img.append((sid, cg))
            arr = img_cache[cg]
            if arr is None:
                warns.append((sid, hid, k, 0.0, th, "底图缺失:%s" % cg))
                continue
            H, W = arr.shape[:2]
            d = density(arr, spot["x"] * W, spot["y"] * H, k)
            flag = "WARN" if d < th else "OK  "
            line = "  %s %-16s %-20s %-6s %6.2f%% (阈 %4.1f%%)" % (flag, sid, hid, k, d, th)
            if args.calibrate or flag.strip() == "WARN":
                print(line)
            if flag.strip() == "WARN":
                warns.append((sid, hid, k, d, th, "底图热点框"))

    print("-" * 78)
    print("可测 %d ｜ 跳过（无可标定色彩特征）%d ｜ 证据图全图 %d ｜ 图缺失 %d ｜ WARN %d"
          % (tested, skipped, evidence_n, len(set(missing_img)), len(warns)))

    # [⑦] 零候选守卫：扫描面异常不许静默通过
    if tested == 0:
        print("⛔ 零候选：没有任何可测热点 ⇒ 扫描面异常（检查 SEM_FP / cg 解析）")
        return 1

    if warns:
        print("\nWARN 明细（⚠️ 只提示、⛔ 不进退出码：可能是落点偏，也可能该物件本就占比小）：")
        for sid, hid, k, d, th, where in warns:
            print("   - %s.%s  %s 密度 %.2f%% < 阈值 %.1f%%（%s）" % (sid, hid, k, d, th, where))
        print("   ⇒ 人工判断：若确属落点偏（如 lb_peony 那类），用 tools/relabel_hotspots.py 校正")
        return 2

    print("✅ 全部可测热点的命中区色密度达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
