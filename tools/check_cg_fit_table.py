#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_cg_fit_table.py —— 「离线表 vs 引擎源图尺寸」防过期门禁（2026-10-27）

背景
----
`cg_frame` 的口径是「按高 1080 适配、宽不足 slot_w 时居中留缝、缝用
`cg_gap_mask_{l,r}.png` 渐隐填充」。因此**每一张 CG 的缝宽完全由源图 aspect 决定**：

    fit_w = src_w * 1080 / src_h
    gap   = max(0, (slot_w - fit_w) / 2)

这套数字此前是**我手跑探针读出来的**（`_probe_cg13.rpy` 的 `renpy.image_size`
＋ 截图逐列均值）——手跑的东西必然过期：以后有人换图、重出图、改 slot_w，
缝会悄悄变宽/消失，而看板与注释还写着老数字。

本器把那次手跑固化成门禁：
  ① **快照对账**：13 张「真留黑」CG 的源图尺寸／fit_w／gap 必须与快照一致；
     源图被替换或缩放 ⇒ 立刻报「快照过期，缝填充结论需重核」。
  ② **压画体检**：所有 `declare_cg_frame` 的 CG，若 `fit_w > slot_w`
     ⇒ CG 左右会被装饰边条盖住（真缺陷，不是留缝）。
  ③ **冗余声明**：声明了 `slot_w` 但 `fit_w` 本来就不超 ⇒ 只警告（不拦）。
  ④ **盲区**：找不到源图 ⇒ rc=2（⛔ 不假装通过）。

退出码：0=通过 ｜ 1=有违规 ｜ 2=量不到（盲区）｜ 3=环境不满足（缺 Pillow）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 🔴 判据 36bp（2026-11-07 · 主人 m…「缺 PIL 应走 ENV 而非 FAIL」）：
#   缺 Pillow ⇒ 必须 **ENV(3)**，⛔ 不许落 rc=1。两条独立理由：
#     ① 本器 rc=1 的语义是「快照过期/有违规」——缺库撞进来会让「读不懂就跳过」的
#        读者以为缝填充结论真的过期了；
#     ② run_checks 的 CRASH 判定**先于** review_rc：一条 `ModuleNotFoundError` 的
#        traceback 会被读成 CRASH ＝ 真红（2026-11-07 closeout 实测就是这 1 红）。
#   `env_rc: [3]` 已登记进 tools/checkers.json ⇒ run_checks 单列 ENV、⛔ 不计 FAIL。
try:
    from PIL import Image
except ImportError as _exc:  # noqa: BLE001
    sys.stderr.write("ENV: Pillow 不可用（%s）⇒ 本器无法量图，跳过（⛔ 不假装通过）\n"
                     % (_exc,))
    sys.exit(3)

SLOT_W = 810.0
SLOT_LEFT = 555
TARGET_H = 1080.0

RE_DECL_FRAME = re.compile(r'declare_cg_frame\(\s*"([^"]+)"\s*(?:,\s*"([^"]+)")?')
RE_SLOT_W = re.compile(r"slot_w\s*=\s*(\d+)")

# 快照：13 张真留黑 CG 的源图尺寸（**引擎** `renpy.image_size` 实测值，
# 取证 tools/_archive_products_20261027/_cg13_probe.log 的 SRCSIZE 行）。
# ⚠️ 换图/改图后本表必须重跑探针更新，⛔ 别按肉眼或 PIL 单次读数手改。
SNAPSHOT = {
    "cg_nohu_mercator": (1328, 1776),
    "cg_nohu_matsumushi_moon": (1328, 1776),
    "cg_nohu_semiko_pale": (1328, 1776),
    "cg_nohu_toi_entry": (1328, 1776),
    "cg_nohu_kimono_sleeve": (1328, 1776),
    "cg_nohu_doll_vs_semiko": (1328, 1776),
    "cg_nohu_doll_candle": (1328, 1776),
    "cg_nohu_kiss": (1328, 1776),
    "cg_shizuki_01_cell_kneel": (1047, 1400),
    "cg_makkato_chapel": (933, 1400),
    "cg_lake_boat": (933, 1400),
    "cg_arima_18_snow_night_return": (933, 1400),
    "cg_arima_twins_17_with_daughters": (933, 1400),
}


def iter_rpy(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", ".trash")]
        for fn in filenames:
            if fn.endswith(".rpy"):
                yield os.path.join(dirpath, fn)


def fit_width(w, h):
    """按高 1080 适配后的显示宽（cg_frame 的 fit 口径）。"""
    if not h:
        return 0.0
    return w * TARGET_H / h


def find_src(game_dir, cid):
    cands = [os.path.join(game_dir, "images", "cg", cid + ext) for ext in (".jpg", ".png", ".webp")]
    for p in cands:
        if os.path.isfile(p):
            return p
    return None


def collect_decls(game_dir):
    """⇒ {cg_id: [slot_w 列表]}（同一 id 可能被多次声明成不同 variant/槽宽）。"""
    out = {}
    for path in iter_rpy(game_dir):
        try:
            text = io.open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "declare_cg_frame(" not in text:
            continue
        for line in text.split("\n"):
            if "declare_cg_frame(" not in line or line.lstrip().startswith("#"):
                continue
            m = RE_DECL_FRAME.search(line)
            if not m:
                continue
            cid = m.group(1)
            mw = RE_SLOT_W.search(line)
            sw = int(mw.group(1)) if mw else int(SLOT_W)
            out.setdefault(cid, []).append(sw)
    return out


def main(argv):
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")
    for i, a in enumerate(argv):
        if a == "--root" and i + 1 < len(argv):
            root = argv[i + 1]
    if not os.path.isdir(root):
        print("[cg-fit] 目录不存在：%s" % root)
        return 2

    decls = collect_decls(root)
    if not decls:
        print("[cg-fit] 盲区：一个 declare_cg_frame 都没解析到（路径错？）")
        return 2

    violations = []
    warnings = []
    unreadable = []
    measured = 0

    # 占位/示例 id（文档、夹具、注释里的 `cg_xxx`）不算真资产
    for ph in sorted(decls):
        if "xxx" in ph or ph.startswith("cg_demo") or ph.startswith("cg_sample"):
            del decls[ph]

    for cid in sorted(decls):
        src = find_src(root, cid)
        if not src:
            unreadable.append(cid)
            continue
        try:
            with Image.open(src) as im:
                w, h = im.size
        except Exception:
            unreadable.append(cid)
            continue
        measured += 1
        fw = fit_width(w, h)

        # ① 快照对账（只对快照里登记的 13 张）
        if cid in SNAPSHOT:
            ew, eh = SNAPSHOT[cid]
            if (w, h) != (ew, eh):
                violations.append(
                    "%s 源图尺寸变了：快照 %dx%d → 实测 %dx%d"
                    "（fit_w %.1f→%.1f）⇒ 缝填充结论需重核并更新 SNAPSHOT"
                    % (cid, ew, eh, w, h, fit_width(ew, eh), fw))

        for sw in sorted(set(decls[cid])):
            # ② 横向压扁体检：`stage.rpy` 在 fit_w ≥ slot_w 时把 CG **横向压到 slot_w**
            #    （实测注释：1057×1400 的 815→810 只压 0.7%，无感）。所以「超过」本身不是缺陷，
            #    缺陷是**压得太多** ⇒ 压强比 > 2% 才报（判据：0.7% 是已接受的既有口径）。
            if fw > sw and sw == int(SLOT_W):
                # 🔴 只有「整槽（slot_w=810）」分支是**横向压扁**（fg_w=810、fg_h=1080）；
                #    slot_w<810 时引擎是**等比缩成小幅挂画**（fg_h=1080*slot_w/fit_w），无压扁。
                ratio = fw / float(sw)
                if ratio > 1.02:
                    violations.append(
                        "%s fit_w=%.1f 整槽压到 810（压 %.1f%% > 2%% 容差）"
                        "⇒ 人脸/构图会明显变宽，需换图或收 slot_w"
                        % (cid, fw, (ratio - 1.0) * 100.0))
            # ③ 冗余声明：声明了 slot_w 但本来就不超 ⇒ 只警告（声明无害，但会误导读者）
            elif sw < int(SLOT_W) and fw <= sw:
                warnings.append(
                    "%s 声明 slot_w=%d 但 fit_w=%.1f 本来就不超 ⇒ 声明冗余（可删）"
                    % (cid, sw, fw))

    for cid in unreadable:
        print("[cg-fit] 盲区：%s 找不到可读源图（⛔ 不计通过）" % cid)

    for wmsg in warnings:
        print("[cg-fit] 警告：" + wmsg)
    for v in violations:
        print("[cg-fit] 违规：" + v)

    print("[cg-fit] 声明 %d 个 CG ｜ 可量 %d ｜ 违规 %d ｜ 警告 %d ｜ 盲区 %d"
          % (len(decls), measured, len(violations), len(warnings), len(unreadable)))

    if measured == 0:
        print("[cg-fit] 盲区：一张源图都量不到")
        return 2
    if violations:
        print("[cg-fit] ❌ 不通过")
        return 1
    if unreadable:
        print("[cg-fit] ⚠ 盲区 %d 个（⛔ 不假装通过）" % len(unreadable))
        return 2
    print("[cg-fit] ✅ 通过")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
