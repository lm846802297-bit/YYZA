#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_spr_pixel_ledger.py —— 立绘「副本族」像素差台账（2026-10-27 · 判据 35up）

为什么要有它
------------
`35uk` 说「判同一张图看像素，⛔ 不比文件 md5」；`35up` 补上反向也一样：
**文件 md5 不同同样不能证明内容不同**。实测木更津悠也 `spr_kisarazu_01_su` 四份副本，
游戏侧与美术定稿**只差 1 个像素**（`(y=225, x=179)`，最大通道差 25），文件 md5 却彻底分叉。
人肉记得这条 ≈ 不会记得 ⇒ 让机器每次报「差几个像素、差在哪、通道差多大」。

做什么
------
枚举「游戏侧 `YYZA/game/images/spr/expr/<基名>.png`」与
「美术定稿目录 `美术/透明底人物立绘/**/02_定稿成品_*/<基名>.png`」的同名副本对：

  · **文件 md5 相同** ⇒ 内容必然相同（快路径，不解码，≈0 成本）；
  · **文件 md5 不同** ⇒ 解码两边 RGBA 逐像素比（纯 stdlib，无 numpy/PIL ⇒ ⛔ 不会 ENV）；
      - 像素 md5 相同 ⇒ 「编码差异，无损」（如 `oxipng` 压回前后）⇒ 台账记一行，不判红；
      - 像素真不同 ⇒ 报 **差几像素／坐标／最大通道差／alpha 差**，
        与 `tools/spr_pixel_ledger_known.json` 登记值比：
        不超过登记 ⇒ 已知差异（台账），超过或未登记 ⇒ **候选**（rc=1，交人工裁定）。

退出码（登记表口径见 `tools/checkers.json`）
------
  0  PASS（无候选；含「全部 md5 相同」与「差异已登记且未变差」）
  1  有候选（未登记差异 / 差得比登记更多 / 尺寸不同 ⇒ 需人工裁定）
  2  没查到（无同名副本对；⛔ 不是失败）
  3  ENV（理论上不会有：本器零第三方依赖）

批次快照（2026-10-27 加 · 主人 m00708）
--------------------------------------
一次读数只能说明「此刻」，说明不了「什么时候变坏的」。故 `--json`／`--snapshot` 会把
本次读数**落一行历史账**（`tools/spr_pixel_ledger_history.jsonl`），`--trend` 与上一批对比：

  · 配对／已知／候选 的增减；
  · **哪些副本对消失了、哪些新出现**；
  · **哪个副本的像素 md5 变了**（游戏侧／定稿侧分别报 a→b）。

⛔ 历史账只用于「报变化」，**⛔ 不参与判定**（不因为「上次也这样」就放行，35vw）。
⛔ 门禁跑（不带 `--json`）**不写历史** ⇒ 检查器日常零副作用；
⛔ `--only` 的行会记进历史但**不参与趋势对比**（不同筛选范围比增减没有意义）。

用法
----
    python tools/check_spr_pixel_ledger.py                 # 全量台账（只读）
    python tools/check_spr_pixel_ledger.py --only su       # 只看基名含 `su` 的
    python tools/check_spr_pixel_ledger.py --json          # 机器可读（同时落历史账）
    python tools/check_spr_pixel_ledger.py --json --trend  # 机器可读 ＋ 报与上一批的变化
    python tools/check_spr_pixel_ledger.py --trend         # 只报趋势（仍会落账）
    python tools/check_spr_pixel_ledger.py --game-dir X --src-dir Y   # 对照件用：改目录
    python tools/check_spr_pixel_ledger.py --history H     # 对照件用：换历史账文件

⛔ 没有「自动把当前差异写成登记值」的开关（那等于把红灯洗成绿灯，判据 35nh/35vw）：
登记文件只能手写，并且必须写 `evidence`（人凭哪份取证认定「这是有意差异」）。
"""
import argparse
import glob
import hashlib
import json
import os
import re
import struct
import sys
import time
import zlib

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
GAME_DIR = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
SRC_GLOB = os.path.join(ROOT, "美术", "透明底人物立绘", "**", "02_定稿成品_*")
KNOWN = os.path.join(TOOLS, "spr_pixel_ledger_known.json")
HISTORY = os.path.join(TOOLS, "spr_pixel_ledger_history.jsonl")
MAX_HISTORY = 400      # 历史账行数上限（超出裁最旧）：留够一年多的批次

MAX_SHOWN = 5          # 每对最多列几个不同像素坐标
RC_PASS, RC_CHECK, RC_NONE = 0, 1, 2


# ---------------------------------------------------------------- PNG 解码
class Unsupported(Exception):
    pass


def read_png_rgba(path):
    """纯 stdlib 解 PNG（只支持 8bit RGBA 非隔行 —— 本仓立绘全是这种）。

    返回 (w, h, bytes RGBA, filter 直方图)。⛔ 不解 16bit／调色板／隔行：
    遇到就 raise Unsupported，让调用侧报「不支持」而不是静默算错。
    """
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Unsupported("不是 PNG")
    pos, idat = 8, []
    w = h = bd = ct = None
    interlace = 0
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h = struct.unpack(">II", chunk[0:8])
            bd, ct, interlace = chunk[8], chunk[9], chunk[12]
        elif typ == b"IDAT":
            idat.append(chunk)
        elif typ == b"IEND":
            break
    if bd != 8 or ct != 6 or interlace != 0:
        raise Unsupported("需 8bit RGBA 非隔行（实为 bd=%s ct=%s il=%s）" % (bd, ct, interlace))
    raw = zlib.decompress(b"".join(idat))
    stride = w * 4
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    hist = {}
    for y in range(h):
        f = raw[p]
        p += 1
        hist[f] = hist.get(f, 0) + 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:                                  # Sub
            for i in range(4, stride):
                line[i] = (line[i] + line[i - 4]) & 255
        elif f == 2:                                # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:                                # Average
            for i in range(stride):
                a = line[i - 4] if i >= 4 else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:                                # Paeth
            for i in range(stride):
                a = line[i - 4] if i >= 4 else 0
                b = prev[i]
                c = prev[i - 4] if i >= 4 else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise Unsupported("未知 filter %d" % f)
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, bytes(out), hist


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# ---------------------------------------------------------------- 像素差
def pixel_diff(w, h, pa, pb):
    """逐像素比。返回 dict：n（不同像素数）／max_delta（最大单通道差）／
    n_alpha（alpha 不同的像素数）／samples（前 MAX_SHOWN 个坐标与两边的值）。"""
    n = 0
    max_delta = 0
    n_alpha = 0
    samples = []
    for idx in range(0, w * h * 4, 4):
        va = pa[idx:idx + 4]
        vb = pb[idx:idx + 4]
        if va == vb:
            continue
        n += 1
        d = max(abs(va[0] - vb[0]), abs(va[1] - vb[1]), abs(va[2] - vb[2]), abs(va[3] - vb[3]))
        if d > max_delta:
            max_delta = d
        if va[3] != vb[3]:
            n_alpha += 1
        if len(samples) < MAX_SHOWN:
            px = idx // 4
            samples.append({"y": px // w, "x": px % w,
                            "a": list(va), "b": list(vb), "delta": d})
    return {"n": n, "max_delta": max_delta, "n_alpha": n_alpha, "samples": samples}


def load_known(path=KNOWN):
    if not os.path.exists(path):
        return {}
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("⚠️ 登记文件解析失败（按空登记处理）：%s：%s" % (path, e))
        return {}
    return d.get("known", {}) or {}


# ---------------------------------------------------------------- 历史账（批次快照）
def _row_sig(r):
    """一行台账里「值得逐批比」的字段（⛔ 不存 samples：坐标是给人看的，不是键）。"""
    return {k: r.get(k) for k in ("md5_game", "md5_src", "px_md5_game", "px_md5_src",
                                  "n", "max_delta", "status") if k in r}


def snapshot_line(rows, stats, only=""):
    return {
        "date": time.strftime("%Y-%m-%d"),
        "ts": time.strftime("%H:%M:%S"),
        "only": only,
        "pairs": len(rows),
        "same_file": stats[0], "same_px": stats[1],
        "known": stats[2], "candidates": stats[3],
        "rows": {r["base"]: _row_sig(r) for r in rows},
    }


def load_history(path):
    """读 JSONL 历史账；坏行跳过（⛔ 因为一行坏了就整本作废，账本是可再生的观测值）。"""
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if isinstance(d, dict) and "rows" in d:
                out.append(d)
    return out


def write_history(path, hist):
    """写历史账：走 `wb_io.write_checked()`（判据 35ia 写盘规范），写完回读自校。

    🔴 2026-10-27 改（`check_write_guard.py` 当场抓出来）：初版是手写
    `open(tmp,"w") + os.replace`，理由写的是「账本是可再生的观测值，wb_io 每次留
    `.bak_wb` 只会变成第二个 .trash」。**这个理由不成立**：`wb_io.backup()` 同 tag
    只留最近一次、同日内容相同直接丢弃重复件 ⇒ 最多一个 `.bak_pixledger`；
    而它给的「控制符断言 ＋ 失败回滚」正是账本需要的东西。
    ⛔ 别为了「省一个备份文件」绕过项目写盘入口 —— 这正是 35hz/35ia 打击的形态。
    """
    import wb_io                        # 同目录：脚本运行时 sys.path[0]＝tools/
    nl = chr(10)                        # ⛔ 不写字面量换行：本仓已被转义腐蚀坑过两次
    text = nl.join(json.dumps(d, ensure_ascii=False, sort_keys=True) for d in hist)
    if text:
        text += nl
    wb_io.write_checked(path, text, nl, expect_delta=None, backup_tag="pixledger")
    back = load_history(path)
    if len(back) != len(hist):
        raise RuntimeError("历史账回读条数不符：应 %d 行，实 %d 行" % (len(hist), len(back)))

def _sans_ts(d):
    return {k: v for k, v in d.items() if k != "ts"}


def print_trend(hist, cur, out=None):
    """趋势报告。hist ⛔ 不含 cur 本身。

    两种对比口径分开（否则「筛选范围」会被读成「资产变化」）：
      · **计数增减**（配对／已知／候选）→ 只与**上一次全量**比（`only` 为空的行）；
      · **副本增删与像素 md5 变化** → 只与**同筛选范围的上一次**比
        （`--only su` 的读数只能与 `--only su` 的读数比，与全量比会凭空多出 6 个「消失副本」）。
    """
    w = out or (lambda s: print(s))
    cur_only = cur.get("only") or ""
    full = [d for d in hist if not (d.get("only") or "")]
    same = [d for d in hist if (d.get("only") or "") == cur_only]
    if not same and not full:
        w("📉 趋势：还没有可比的历史账（本次记作第一批）")
        return
    w("📉 趋势（历史 %d 批｜覆盖 %s ~ %s%s）"
      % (len(hist), hist[0].get("date", "?"), hist[-1].get("date", "?"),
         "｜本次范围：--only %s" % cur_only if cur_only else ""))
    w("   当前：配对 %d ｜md5同 %d ｜像素同 %d ｜已知 %d ｜候选 %d"
      % (cur["pairs"], cur["same_file"], cur["same_px"], cur["known"], cur["candidates"]))
    prevc = full[-1] if full else (same[-1] if same else None)
    if prevc is not None:
        w("   vs 上一次全量 %s：配对 %+d ｜已知 %+d ｜候选 %+d"
          % (prevc.get("date", "?"), cur["pairs"] - prevc["pairs"],
             cur["known"] - prevc["known"], cur["candidates"] - prevc["candidates"]))
        month = str(cur.get("date", ""))[:7]
        mfirst = next((d for d in full if str(d.get("date", "")).startswith(month)), None)
        if mfirst is not None and mfirst is not prevc:
            w("   vs 本月首行 %s：配对 %+d ｜已知 %+d ｜候选 %+d"
              % (mfirst.get("date", "?"), cur["pairs"] - mfirst["pairs"],
                 cur["known"] - mfirst["known"],
                 cur["candidates"] - mfirst["candidates"]))
    if not same:
        w("   ⇢ 同范围无历史可比（这一批记作该范围的基准）")
        return
    prev = same[-1]
    prows, crows = prev.get("rows") or {}, cur["rows"]
    added = sorted(set(crows) - set(prows))
    gone = sorted(set(prows) - set(crows))
    if added:
        w("   ➕ 新增副本对 %d 个：%s" % (len(added), "、".join(added)))
    if gone:
        w("   ➖ 消失副本对 %d 个：%s" % (len(gone), "、".join(gone)))
    chg = []
    for b in sorted(set(crows) & set(prows)):
        a, c = prows[b], crows[b]
        if (a.get("px_md5_game"), a.get("px_md5_src")) != (c.get("px_md5_game"), c.get("px_md5_src")):
            chg.append("%s（游戏侧 %s→%s ／定稿侧 %s→%s）"
                       % (b, a.get("px_md5_game") or "-", c.get("px_md5_game") or "-",
                          a.get("px_md5_src") or "-", c.get("px_md5_src") or "-"))
    if chg:
        w("   🔄 像素 md5 变化 %d 个：" % len(chg))
        for x in chg:
            w("      - " + x)
    else:
        w("   ✅ 像素 md5 无变化（%d 个副本对逐个比过）" % len(set(crows) & set(prows)))


# ---------------------------------------------------------------- 主流程
def collect_pairs(game_dir, src_dirs):
    """同名副本对：[(基名, 游戏侧路径, 定稿侧路径)]。基名＝文件名（含 .png）。"""
    game = {}
    for p in glob.glob(os.path.join(game_dir, "*.png")):
        game[os.path.basename(p)] = p
    src = {}
    for d in src_dirs:
        for p in glob.glob(os.path.join(d, "*.png")):
            src.setdefault(os.path.basename(p), p)
    return [(b, game[b], src[b]) for b in sorted(src) if b in game]


def analyse(base, pg, ps, known):
    """比一对。返回 (状态, 台账 dict)。状态 ∈ {'same_file','same_px','known','new'}"""
    row = {"base": base, "game": os.path.relpath(pg, ROOT),
           "src": os.path.relpath(ps, ROOT)}
    mg, ms = md5_file(pg), md5_file(ps)
    row["md5_game"], row["md5_src"] = mg[:12], ms[:12]
    if mg == ms:
        row["status"] = "same_file"
        return "same_file", row
    try:
        wg, hg, ag, _ = read_png_rgba(pg)
        ws, hs, as_, _ = read_png_rgba(ps)
    except Unsupported as e:
        row["status"] = "unsupported"
        row["why"] = str(e)
        return "new", row
    row["px_md5_game"] = hashlib.md5(ag).hexdigest()[:12]
    row["px_md5_src"] = hashlib.md5(as_).hexdigest()[:12]
    row["size"] = "%dx%d" % (wg, hg)
    if (wg, hg) != (ws, hs):
        row["status"] = "size_mismatch"
        row["why"] = "尺寸不同：游戏侧 %dx%d／定稿 %dx%d" % (wg, hg, ws, hs)
        return "new", row
    if row["px_md5_game"] == row["px_md5_src"]:
        row["status"] = "same_px"
        return "same_px", row
    d = pixel_diff(wg, hg, ag, as_)
    row.update(d)
    reg = (known or {}).get(base) or {}
    # 登记口径：像素数 ≤ 登记 px、通道差 ≤ 登记 max_delta；
    # 若登记给了 `where`（坐标白名单）⇒ **必须是同一批坐标**（否则换个像素也能蒙过，
    # 那登记就成了「任意 1 像素随便差」的通行证，判据 35vw）。
    where = [list(t) for t in (reg.get("where") or [])]
    where_ok = True
    if where:
        where_ok = d["n"] <= len(where) and all(
            [s["y"], s["x"]] in where for s in d["samples"])
    if (reg and d["n"] <= int(reg.get("px", 0))
            and d["max_delta"] <= int(reg.get("max_delta", 0)) and where_ok):
        row["status"] = "known"
        row["reg_note"] = reg.get("note", "")
        if reg.get("evidence"):
            row["reg_evidence"] = reg["evidence"]
        return "known", row
    row["status"] = "new"
    if reg:
        if not where_ok:
            row["why"] = "坐标不符：登记的是 %s，实测 %s" % (where, d["samples"])
        else:
            row["why"] = "比登记差（登记 %s 像素/通道差 %s，实测 %d/%d）" % (
                reg.get("px"), reg.get("max_delta"), d["n"], d["max_delta"])
    else:
        row["why"] = "未登记"
    return "new", row


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="立绘副本族的像素差台账（判据 35up：md5 不同≠内容不同）")
    ap.add_argument("--only", default="", help="只比基名含该子串的对")
    ap.add_argument("--game-dir", default=GAME_DIR, help="游戏侧目录（对照件用）")
    ap.add_argument("--src-dir", action="append", default=None,
                    help="定稿侧目录，可多次给（不给则自动 glob 02_定稿成品_*）")
    ap.add_argument("--known", default=KNOWN, help="已知差异登记文件")
    ap.add_argument("--json", action="store_true",
                    help="输出 JSON（便于手写登记）；⚠️ 同时落一行批次历史账")
    ap.add_argument("--snapshot", action="store_true",
                    help="只落一行批次历史账（不改变判定与退出码）")
    ap.add_argument("--trend", action="store_true",
                    help="与上一批历史账对比（配对增减／副本增删／像素 md5 变化）")
    ap.add_argument("--history", default=HISTORY, help="历史账文件（对照件用）")
    a = ap.parse_args(argv)

    # ⚠️ `**` 必须 recursive=True，否则 0 命中（本器第一版就因此报「无配对」，判据 35gl）
    src_dirs = a.src_dir or sorted(d for d in glob.glob(SRC_GLOB, recursive=True)
                                   if os.path.isdir(d))
    pairs = collect_pairs(a.game_dir, src_dirs)
    if a.only:
        pairs = [t for t in pairs if a.only in t[0]]

    print("=" * 100)
    print("立绘副本像素差台账  check_spr_pixel_ledger.py")
    print("  游戏侧：%s" % os.path.relpath(a.game_dir, ROOT))
    print("  定稿侧：%d 个目录（02_定稿成品_*）" % len(src_dirs))
    print("  登记文件：%s" % (os.path.relpath(a.known, ROOT) if os.path.exists(a.known) else "（无）"))
    print("=" * 100)

    if not pairs:
        print("ℹ️ 没查到同名副本对（游戏侧与定稿侧无同名 .png）⇒ 本器无事可做")
        print("OVERALL: NONE（rc=2）")
        return RC_NONE

    known = load_known(a.known)
    rows, cand = [], []
    for base, pg, ps in pairs:
        st, row = analyse(base, pg, ps, known)
        rows.append(row)
        if st == "new":
            cand.append(row)

    same_file = sum(1 for r in rows if r["status"] == "same_file")
    same_px = sum(1 for r in rows if r["status"] == "same_px")
    okn = sum(1 for r in rows if r["status"] == "known")
    stats = (same_file, same_px, okn, len(cand))

    # ---- 批次快照 / 趋势（⛔ 不影响判定与退出码：账本只报变化）
    hist_info = {}
    if a.snapshot or a.json:
        try:
            hist = load_history(a.history)
            cur = snapshot_line(rows, stats, a.only)
            if a.trend:
                print_trend(hist, cur,
                            out=(lambda s: print(s, file=sys.stderr)) if a.json else None)
            if hist and _sans_ts(hist[-1]) == _sans_ts(cur):
                hist_info = {"written": False, "batches": len(hist),
                             "reason": "与上一批读数完全一致（不重复记账）"}
            else:
                hist2 = hist + [cur]
                trimmed = 0
                if len(hist2) > MAX_HISTORY:
                    trimmed = len(hist2) - MAX_HISTORY
                    hist2 = hist2[-MAX_HISTORY:]
                write_history(a.history, hist2)
                hist_info = {"written": True, "batches": len(hist2),
                             "trimmed": trimmed, "cap": MAX_HISTORY,
                             "path": os.path.relpath(a.history, ROOT)}
        except Exception as e:                       # ⛔ 账本坏了不许污染判定
            hist_info = {"written": False, "error": str(e)}
            print("⚠️ 历史账写入失败（⛔ 不影响判定与退出码）：%s" % e)
    elif a.trend:
        print_trend(load_history(a.history), snapshot_line(rows, stats, a.only))

    if a.json:
        print(json.dumps({"pairs": rows, "candidates": len(cand), "history": hist_info},
                         ensure_ascii=False, indent=2))
    else:
        print("%-34s %-11s %-9s %-9s %s" % ("副本基名", "状态", "差像素", "通道差", "文件 md5 → 像素 md5"))
        for r in rows:
            st = r["status"]
            tag = {"same_file": "md5同", "same_px": "像素同(编码差)",
                   "known": "已知", "new": "⚠️候选",
                   "unsupported": "⚠️不支持", "size_mismatch": "⚠️尺寸"}[st]
            print("%-34s %-11s %-9s %-9s %s→%s / %s→%s" % (
                r["base"], tag,
                str(r.get("n", "-")), str(r.get("max_delta", "-")),
                r["md5_game"][:8], r["md5_src"][:8],
                r.get("px_md5_game", "-")[:8], r.get("px_md5_src", "-")[:8]))
            for s in (r.get("samples") or [])[:MAX_SHOWN]:
                print("      Δ %-18s 游戏 RGBA%s 定稿 RGBA%s（通道差 %d）"
                      % ("(y=%d, x=%d)" % (s["y"], s["x"]), s["a"], s["b"], s["delta"]))
            if r.get("why"):
                print("      ⇒ %s" % r["why"])
            if r.get("n_alpha"):
                print("      ⇒ alpha 不同的像素 %d 个（⚠️ 合成时会显出轮廓差）" % r["n_alpha"])
            if r.get("reg_evidence"):
                print("      ⇒ 登记依据：%s" % r["reg_evidence"])

    same_file = sum(1 for r in rows if r["status"] == "same_file")
    same_px = sum(1 for r in rows if r["status"] == "same_px")
    okn = sum(1 for r in rows if r["status"] == "known")
    print("-" * 100)
    print("配对 %d ｜md5 相同 %d ｜像素相同(仅编码差) %d ｜已知差异 %d ｜候选 %d"
          % (len(rows), same_file, same_px, okn, len(cand)))
    if hist_info:
        if hist_info.get("written"):
            print("📝 历史账：已记 1 批（共 %d 批，上限 %d%s）→ %s"
                  % (hist_info["batches"], MAX_HISTORY,
                     "，裁掉最旧 %d 批" % hist_info["trimmed"] if hist_info.get("trimmed") else "",
                     hist_info.get("path", "")))
        elif hist_info.get("reason"):
            print("📝 历史账：本轮不写（%s，共 %d 批）"
                  % (hist_info["reason"], hist_info.get("batches", 0)))
    if cand:
        print("⚠️ 候选（需人工裁定；要「不判红」必须手写进 %s 并给 evidence）"
              % os.path.relpath(a.known, ROOT))
        print("OVERALL: CHECK（rc=1）")
        return RC_CHECK
    print("OVERALL: PASS（rc=0）")
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())
