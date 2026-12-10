#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_spr_alpha_present.py —— 立绘「透明通道存在性」门禁

🔴 为什么需要它（2026-10-24 实测发现的盲区）：
查亮度一致性时看到麦卡托 `_fe` 的 L=196、`_ti` 的 L=160（同组其他 30~33，高 5~6 倍）。
顺着查才发现：这两张 **alpha 全 255、零透明像素** ⇒ 游戏里是**白底方块**。
而它们被 3 处剧本 show（d5_makkato:910 / d6_kagamigi:436 / manor:2821），**真实在役**。

⭐ 关键教训（判据 35ru）：**亮度判据看不出「缺透明」，只会显示「偏亮」**。
   「白底把亮度中位数拉高」与「这张图本身画得亮」在 L 统计上无法区分
   ⇒ 必须有一条独立的、只看 alpha 的门禁。

🔴 2026-11-01 新档：透明区 RGB 残留（判据 35ru·补）。
   原判据只查「有没有 alpha」，查不出「有 alpha 但透明区 RGB 非 0」。
   实测 529 张中 17 张透明区 RGB 显著非 0（>32 占比>1%），含 cl 服装差分 10 张、全部在役。
   ⚠️ 定性（先证伪）：Ren'Py 8.5.3 的 gl_blend_func["normal"] = (GL_ONE, GL_ONE_MINUS_SRC_ALPHA)
   （config.py:1680）为**预乘混合**，alpha=0 的像素预乘后 RGB=0，混合贡献为 0 ⇒
   **透明区 RGB 残留玩家不可见**。本档抓的是「源数据不规范」（透明像素 RGB 应为 0），
   非玩家可见缺陷；清 0 为零风险规范化（可见区零改动，已实测差异 0 px）。
   修法：把 alpha==0 像素 RGB 清 0（tools/_fix_spr_rgb_pollution_20261101.py）。

判据（极简、无阈值争议）：
  透明区占比 = alpha==0 的像素 / 总像素
  正常立绘应有 20%~70% 的轮廓外透明区；
  **透明区 < 1% 且四角 alpha 全 >= 250** ⇒ 典型的未去背整图，判红。

射程（2026-10-24 双端）：
  · 游戏侧 YYZA/game/images/spr/**（expr、cl 服装差分、主目录），跳过 outline/ 与 _ 开头目录
    （⚠️ `spr` 主目录是 os.walk 递归，cl/ 早在射程内，329 = 顶层124＋expr188＋cl17）。
  · 美术侧「唯一事实源」正式表情差分目录（`art_expr_dirs()`）：目录名 `表情差分`/`表情差分_*`，
    ⛔ 排除 `重出/备份/旧版`。实测 18 目录 154 张全绿。
    双端意义：美术侧混入白底时，**不同步到游戏侧也能被抓到**（此前是盲区）。

🔴 为什么**不**扫 cg/（2026-10-24 实测否决，判据 35rc）：
   本判据的前提是「立绘轮廓外必须有透明区」。CG 是**全屏图**，本来就该 100% 不透明
   ⇒ 直接套用会 **100% 假阳**（实测 469/469：cg 顶层 11 张成品 ＋ `cg_replay_dwm_cleaned/`
   458 张水印清洗核验缩略图，透明区全部 0.00%、四角全 255）。
   ⛔ 别把「全不透明」当缺陷：CG 的白底问题不是「白底方块」，而是「画面上不该有白框」，
   要抓得另立判据（边缘一圈近白占比），本器不承担。

退出码：0 = 全部有透明区 ｜ 1 = 有未去背 ｜ 3 = 环境不满足（判据 35st：统一用 3，runner 判 ENV 不计 FAIL）

用法：
  python tools/check_spr_alpha_present.py
  python tools/check_spr_alpha_present.py --bare
"""
import argparse
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

ALPHA_MIN_PCT = 1.0     # 透明区低于此比例即可疑
RGB_POLL_MAX = 32       # 透明区 RGB 显著非0阈值（透明像素规范为全0，>32 即残留）
RGB_POLL_PCT = 1.0      # 透明区残留占比阈值（超过判红）

try:
    import numpy as np
    from PIL import Image
except Exception as e:      # pragma: no cover
    print("环境不满足：缺少 numpy/Pillow（%s）" % e)
    sys.exit(3)          # 判据 35st：环境不满足 ⇒ 3（runner 判 ENV，⛔ 不计 FAIL）


ART_EXPR_ROOT = os.path.join(WS, "美术", "透明底人物立绘")


def art_expr_dirs():
    """美术侧「唯一事实源」的正式表情差分目录（2026-10-24 双端射程 · 主人批准）。

    白名单：目录名 == `表情差分` 或以 `表情差分_` 开头（如 `表情差分_麦卡托鲇`、
    `表情差分_香月实朝`——后两者因原目录平铺，命名带角色后缀）。
    ⛔ 排除：`_重出_*`／`_旧版备份_*`／`*备份*`（非在役稿，含 0 去背 or 旧稿）。
    实测：18 个正式目录、154 张 `*_去背.png`（上轮已逐张核对全绿）。
    返回各**叶子**表情差分目录（⛔ 不返回角色父目录，避免把 sibling 的备份也扫进来）。
    """
    if not os.path.isdir(ART_EXPR_ROOT):
        return []
    out = []
    for dp, dns, fns in os.walk(ART_EXPR_ROOT):
        b = os.path.basename(dp)
        keep = (b == "表情差分") or b.startswith("表情差分_")
        # 2026-11-01 加：服装差分/ 也是已跟踪的唯一事实源（源↔游戏侧 cl/ 字节一致），
        # 源脏时重同步会把问题带回游戏侧 ⇒ 纳入射程（消除滞后盲区）。
        if b == "服装差分":
            keep = True
        is_stale = ("重出" in b) or ("备份" in b) or ("旧版" in b)
        # 只收叶子（本身是白名单且非陈旧）
        if keep and not is_stale:
            out.append(dp)
            dns[:] = []      # 叶子不再下钻（其下的 `_bak_*` 子目录 ⛔ 不进射程）
        else:
            # 非白名单目录：跳过陈旧目录，其余继续下钻找更深的表情差分
            dns[:] = [x for x in dns if "重出" not in x and "备份" not in x and "旧版" not in x]
    return out


def scan_dirs():
    out = []
    for rel in (("YYZA", "game", "images", "spr", "expr"),
                ("YYZA", "game", "images", "spr", "cl"),
                ("YYZA", "game", "images", "spr")):
        d = os.path.join(WS, *rel)
        if os.path.isdir(d):
            out.append(d)
    out.extend(art_expr_dirs())   # 双端：美术侧成果包 18 目录 154 张
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bare", action="store_true")
    a = ap.parse_args()

    seen, total, bad, poll = set(), 0, [], []
    for base in scan_dirs():
        for dirpath, dirnames, files in os.walk(base):
            dirnames[:] = [x for x in dirnames
                           if not x.startswith("_") and x != "outline"]
            for fn in sorted(files):
                if not fn.lower().endswith(".png") or ".bak" in fn:
                    continue
                p = os.path.abspath(os.path.join(dirpath, fn))
                if p in seen:
                    continue
                seen.add(p)
                try:
                    arr = np.array(Image.open(p).convert("RGBA"))
                except Exception:
                    continue
                if arr.ndim != 3 or arr.shape[2] != 4:
                    continue
                total += 1
                al = arr[:, :, 3]
                zero_mask = (al == 0)
                nz = int(zero_mask.sum())
                zero_pct = float(zero_mask.mean() * 100)
                corners = [int(al[0, 0]), int(al[0, -1]),
                           int(al[-1, 0]), int(al[-1, -1])]
                if zero_pct < ALPHA_MIN_PCT and all(c >= 250 for c in corners):
                    bad.append((p, zero_pct, corners, arr.shape))
                # 新档：透明区 RGB 亮色残留（有 alpha 但透明区仍是白/亮色 ⇒ 缩放白边）
                if nz > 0:
                    tr = arr[zero_mask, :3]
                    poll_pct = float((tr.max(axis=1) > RGB_POLL_MAX).mean() * 100)
                    if poll_pct > RGB_POLL_PCT:
                        poll.append((p, poll_pct, arr.shape))

    if not a.bare:
        for p, z, c, sh in bad:
            print("  ❌ %-56s %dx%d 透明区 %.2f%% 四角=%s"
                  % (os.path.relpath(p, WS), sh[1], sh[0], z, c))
        for p, pp, sh in poll:
            print("  ⚠ %-56s %dx%d 透明区亮色残留 %.2f%%"
                  % (os.path.relpath(p, WS), sh[1], sh[0], pp))
    print("-" * 74)
    print("扫描 %d 张 ｜ 未去背（无透明通道）%d 张 ｜ 透明区亮色残留 %d 张"
          % (total, len(bad), len(poll)))
    if bad:
        print("\n这些图在游戏里会是**白底方块**（立绘必须透明底）。")
        print("修法：按背景纯白泛洪 + 内部纯白孔洞一起去背，并对边缘做反预乘去白边；")
        print("      参考 tools/fix_makkato_whitebg_20261024.py（已完成 2 张实测）")
        return 1
    if poll:
        print("\n这些图**有 alpha 但透明区仍是白/亮色**，在 `spr_fit_alpha` 缩放时")
        print("会在人物边缘产生**白边/色边**（本器新增档，判据 35ru·补）。")
        print("修法：把透明区（alpha==0）的 RGB 清成 0，再对边缘做反预乘去白边；")
        print("      参考 tools/clean_alpha_edges.py 或 fix_makkato_whitebg_20261024.py。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
