# -*- coding: utf-8 -*-
"""热点坐标重标工具（2026-10-29 建 · 服务 C1「改构图重画」后的重标）。

## 什么时候用它

`YYZA/game/images/cg/cg_lake_boat_scene_v2.jpg` 落盘后，`lake_boat` 的 5 个热点
**全部失位**（新机位/尸体移开 ⇒ 旧坐标指向的物件已不在原处）。
同样适用任何「换图后热点对不上」的站点。

## 为什么不能手改

1. 手改坐标后必须自证 **命中区不重叠**：每个热点占 120×120 px（`hotspot_pos` 常量），
   重叠 ⟺ `|Δx·1920| < 120 且 |Δy·1080| < 120`。
   实测历史：14 现场 73 热点里曾有 **9 对重叠**，逐点重标才收敛到 0。
2. 手改坐标容易把「文案所指物件」又对到别处（判据 35wx／35xb 那类半修）。
   ⇒ 本工具强制要求每个热点填 `label`（你在这张新图上看到的是什么），并与
   `data/scene_semantics.rpy` 的 `wants` 对照；不一致 ⇒ 报警。

## 用法

    # ① 先看现状：把当前坐标投影到新图上，生成带圈标记的核对图
    python tools/relabel_hotspots.py --site lake_boat --image <新图路径> --preview

    # ② 在新图上定坐标：改 spec（JSON），每个热点给出 x/y 与 label
    python tools/relabel_hotspots.py --site lake_boat --image <新图> --spec relabel.json --check

    # ③ 写入（先备份；自动跑第⑥条不重叠校验，重叠则拒绝写盘）
    python tools/relabel_hotspots.py --site lake_boat --image <新图> --spec relabel.json --apply

spec 形态（JSON，⛔ 不支持注释）：

    {"lb_bodies": {"x": 0.40, "y": 0.60, "label": "无头遗体"},
     "lb_blood":  {"x": 0.72, "y": 0.66, "label": "船板"}}

## 退出码

0 ＝ 全部通过（或已写入）；1 ＝ 有重叠/越界/semantics 不符；2 ＝ 仅提示；3 ＝ 环境不满足。
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import shutil
import sys
import datetime as dt

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                    # pragma: no cover
    pass

_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
GAME = os.path.join(ROOT, "YYZA", "game")
SITES_FP = os.path.join(GAME, "data", "investigation_sites.rpy")
SEM_FP = os.path.join(GAME, "data", "scene_semantics.rpy")

BOX = 120.0          # 与 systems 的 hotspot_pos 常量对齐，⛔ 别改
W, H = 1920, 1080


def load_sites():
    txt = io.open(SITES_FP, encoding="utf-8").read()
    m = re.search(r"define\s+INVESTIGATION_SITES\s*=\s*", txt)
    return ast.literal_eval(txt[m.end():])


def load_sem():
    if not os.path.exists(SEM_FP):
        return {}
    txt = io.open(SEM_FP, encoding="utf-8").read()
    m = re.search(r"define\s+SCENE_SEMANTICS\s*=\s*", txt)
    if not m:
        return {}
    # 括号配平
    i, depth, start, j, in_str = m.end(), 0, None, m.end(), None
    while j < len(txt):
        ch = txt[j]
        if in_str:
            if ch == "\\":
                j += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "#":
            nl = txt.find("\n", j)
            j = len(txt) if nl < 0 else nl
            continue
        elif ch in "{[":
            if start is None:
                start = j
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    return ast.literal_eval(txt[start:j + 1])
                except Exception:                    # noqa: BLE001
                    return {}
        j += 1
    return {}


def check_overlap(spots):
    """返回 [(id_a, id_b, dx_px, dy_px)]，只列真正重叠的对。"""
    out = []
    ids = list(spots)
    for i in range(len(ids)):
        for k in range(i + 1, len(ids)):
            a, b = spots[ids[i]], spots[ids[k]]
            dx = abs(float(a["x"]) - float(b["x"])) * W
            dy = abs(float(a["y"]) - float(b["y"])) * H
            if dx < BOX and dy < BOX:
                out.append((ids[i], ids[k], dx, dy))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True, help="站点 id，如 lake_boat")
    ap.add_argument("--image", help="新图路径（--preview 时必给，用于画标记图）")
    ap.add_argument("--spec", help="新坐标 JSON")
    ap.add_argument("--preview", action="store_true", help="生成当前坐标在新图上的标记图")
    ap.add_argument("--check", action="store_true", help="只校验，不写盘")
    ap.add_argument("--apply", action="store_true", help="写入（先备份）")
    args = ap.parse_args()

    if not os.path.exists(SITES_FP):
        print("ENV: 找不到 %s" % SITES_FP)
        return 3
    sites = load_sites()
    if args.site not in sites:
        print("站点不存在：%s（现有：%s）" % (args.site, ", ".join(sites)))
        return 3
    site = sites[args.site]
    spots = {h["id"]: h for h in site.get("hotspots", [])}
    print("站点 %s ｜ 热点 %d 个 ｜ cg=%s" % (args.site, len(spots), site.get("cg")))

    # ---- preview ----
    if args.preview:
        if not args.image or not os.path.exists(args.image):
            print("需要 --image 且文件存在")
            return 3
        try:
            from PIL import Image, ImageDraw
            import numpy as _np
        except Exception:                            # noqa: BLE001
            print("ENV: 缺 Pillow/numpy，无法生成预览图")
            return 3

        def _patch(arr, x, y, box=60):
            """取 (x,y) 归一化点周围 box×box 的像素块（越界裁齐）。"""
            H, W = arr.shape[:2]
            px, py = int(x * W), int(y * H)
            x0, x1 = max(0, px - box // 2), min(W, px + box // 2)
            y0, y1 = max(0, py - box // 2), min(H, py + box // 2)
            return arr[y0:y1, x0:x1].astype("int16")

        new_img = Image.open(args.image).convert("RGB")
        new_arr = _np.asarray(new_img)

        # 旧图：站点当前 cg 指向的图（换图场景下＝换图前那张）。找不到就跳过对比。
        old_arr = None
        old_path = None
        try:
            import re as _re, ast as _ast
            _t = io.open(SITES_FP, encoding="utf-8").read()
            _m = _re.search(r"define\s+INVESTIGATION_SITES\s*=\s*", _t)
            _S = _ast.literal_eval(_t[_m.end():])
            _cg = (_S.get(args.site) or {}).get("cg")
            if _cg:
                _src = ""
                for _f in ("images_bg.rpy", "images_cg.rpy"):
                    _p = os.path.join(GAME, _f)
                    if os.path.exists(_p):
                        _src += io.open(_p, encoding="utf-8").read()
                _mm = _re.search(r'^image\s+%s\s*=\s*["\']([^"\']+)' % _re.escape(_cg),
                                 _src, _re.M)
                if _mm:
                    _rel = _mm.group(1)
                    _ap = os.path.join(GAME, _rel)
                    if os.path.exists(_ap) and os.path.abspath(_ap) != os.path.abspath(args.image):
                        old_path = _ap
                        old_arr = _np.asarray(Image.open(_ap).convert("RGB"))
        except Exception as _e:                      # noqa: BLE001
            print("（旧图解析失败，跳过对比：%s）" % _e)

        # 标记图
        prev = new_img.copy()
        prev.thumbnail((1100, 1100), Image.LANCZOS)
        dr = ImageDraw.Draw(prev)
        w, h = prev.size
        for i, (hid, sp) in enumerate(spots.items(), 1):
            x, y = int(sp["x"] * w), int(sp["y"] * h)
            dr.ellipse([x - 10, y - 10, x + 10, y + 10], outline=(0, 255, 0), width=3)
            dr.text((x + 13, y - 7), "%d.%s" % (i, hid), fill=(255, 255, 0))
        out = os.path.join(ROOT, "tools", "_relabel_%s.png" % args.site)
        prev.save(out)
        print("已生成核对图：%s" % out)
        print("⚠️ 圈＝**旧坐标**投到新图上的位置 ⇒ 圈里不是该物件 ⇒ 该点错位\n")

        # 错位度量
        print("错位度量（旧图 vs 新图，同坐标裁 %d×%d 块）：" % (60, 60))
        if old_arr is None:
            print("  （无旧图可比 —— 首次给图，请人工看核对图定坐标）")
            return 0
        print("  旧图：%s" % os.path.relpath(old_path, ROOT))
        print("  %-22s %8s  %s" % ("hotspot", "ΔRGB", "判定"))
        must, fine, keep = [], [], []
        for hid, sp in spots.items():
            a = _patch(old_arr, sp["x"], sp["y"])
            b = _patch(new_arr, sp["x"], sp["y"])
            hh = min(a.shape[0], b.shape[0]); ww = min(a.shape[1], b.shape[1])
            if hh < 8 or ww < 8:
                continue
            d = _np.abs(a[:hh, :ww] - b[:hh, :ww]).mean()
            if d >= 30:
                must.append(hid); verdict = "🔴 改（画面内容大改）"
            elif d >= 12:
                fine.append(hid); verdict = "🟡 微调（内容略变）"
            else:
                keep.append(hid); verdict = "✅ 可不动（内容基本一致）"
            print("  %-22s %8.1f  %s" % (hid, d, verdict))
        print("\n建议：需改 %d ｜ 微调 %d ｜ 可不动 %d（共 %d）"
              % (len(must), len(fine), len(keep), len(spots)))
        if must:
            print("  必改：%s" % ", ".join(must))
        if not must and not fine:
            print("  ⇒ 全部可不动：**不必重标**，只确认新图语义仍与文案一致即可")
        elif len(must) + len(fine) <= 3:
            print("  ⇒ 只需调 %d 个点（不必全量重标）" % (len(must) + len(fine)))
        else:
            print("  ⇒ 过半需动，建议**全量重标**（用 --spec 一次给全）")
        return 0

    # ---- spec 校验 / 写入 ----
    if not args.spec:
        print("需要 --spec（或在 --preview 模式）")
        return 3
    spec = json.loads(io.open(args.spec, encoding="utf-8").read())
    bad = 0
    if set(spec) != set(spots):
        miss = set(spots) - set(spec)
        extra = set(spec) - set(spots)
        if miss:
            print("❌ spec 缺热点：%s（重标必须全覆盖，⛔ 不许只改一部分）" % sorted(miss))
            bad += 1
        if extra:
            print("❌ spec 含未知热点：%s" % sorted(extra))
            bad += 1

    sem = (load_sem() or {}).get(args.site, {})
    sem_hs = sem.get("hotspots") or {}
    visible = sem.get("visible") or []

    print("\n逐点校验：")
    for hid, v in spec.items():
        if hid not in spots:
            continue
        x, y = float(v.get("x", -1)), float(v.get("y", -1))
        lab = v.get("label", "")
        prob = []
        if not (0.0 <= x <= 1.0):
            prob.append("x 越界 %.3f" % x)
        if not (0.0 <= y <= 1.0):
            prob.append("y 越界 %.3f" % y)
        if not lab:
            prob.append("缺 label（⛔ 强制：须写你在新图上看到的物件，防 35wx 那类半修）")
        # 与 semantics 的 wants 对照
        want = (sem_hs.get(hid) or {}).get("wants")
        if want and lab and lab != want:
            if want in visible:
                prob.append("label=%r 与标注表 wants=%r 不一致（若新图确实不同，请同批改 scene_semantics）"
                            % (lab, want))
        # 越界/缺 label 才累计失败；wants 不一致只提示
        hard = [p for p in prob if not p.startswith("label=")]
        if hard:
            bad += 1
        mark = "❌" if hard else ("⚠️" if prob else "✅")
        print("  %s %-20s (%.3f, %.3f)  label=%s%s"
              % (mark, hid, x, y, lab or "—", ("｜" + "；".join(prob)) if prob else ""))

    merged = {hid: {"x": float(v.get("x", 0)), "y": float(v.get("y", 0))}
              for hid, v in spec.items() if hid in spots}
    ov = check_overlap(merged)
    print("\n第⑥条 120px 命中区：")
    if ov:
        bad += 1
        for a, b, dx, dy in ov:
            print("  ❌ %s ↔ %s：Δx=%.0f Δy=%.0f px（须 Δx≥120 或 Δy≥120）" % (a, b, dx, dy))
    else:
        print("  ✅ 无重叠（%d 个热点两两核算）" % len(merged))

    if bad:
        print("\n❌ 共 %d 项问题 ⇒ 不写盘" % bad)
        return 1

    if args.check:
        print("\n✅ --check 通过（未写盘）")
        return 0

    if not args.apply:
        print("\n未指定 --check / --apply")
        return 2

    # ---- 写入：定点替换每个热点的 x/y ----
    # 🔴 2026-10-29 修（check_write_guard 当场抓出 · 判据 35hz/35ia）：
    #   原实现 `io.open(..., "w").write(raw)` **直接写盘、写完不看** ⇒ 正是
    #   「写盘无校验」那一类温床（静默写出半截/转码污染的文件也算成功）。
    #   改走 `tools/wb_io.write_checked`：快照 → 备份 → 原子写 → 强制校验 → 失败回滚。
    #   `expect_delta=0`：本工具只改坐标数字、**行数必须不变**（多/少一行即异常）。
    #   `must_contain`：写后必须仍含改后的坐标，防「正则把整段吃掉」还判成功。
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked

    raw = io.open(SITES_FP, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in raw else "\n"
    n_ok = 0
    must = []
    for hid, v in spec.items():
        if hid not in spots:
            continue
        pat = re.compile(r'(\{"id":\s*"%s",\s*"x":\s*)([0-9.]+)(,\s*"y":\s*)([0-9.]+)(,)'
                         % re.escape(hid))
        repl = r'\g<1>%.3f\g<3>%.3f\g<5>' % (float(v["x"]), float(v["y"]))
        raw, k = pat.subn(repl, raw, count=1)
        if k != 1:
            print("❌ %s：定点替换命中 %d 次（须 1）⇒ 中止，未写盘" % (hid, k))
            return 1
        must.append('"x": %.3f' % float(v["x"]))
        n_ok += 1
    try:
        write_checked(SITES_FP, raw, eol, expect_delta=0,
                      backup_tag="relabel", must_contain=tuple(must))
    except RuntimeError as e:
        print("❌ 安全写盘校验失败（已自动回滚）：%s" % e)
        return 1
    print("\n✅ 已写入 %d 个热点（行数校验 Δ=0 通过，备份 tag=relabel）" % n_ok)
    print("   下一步：python tools/check_investigation_sites.py  ← 必须复跑第⑥条")
    return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
