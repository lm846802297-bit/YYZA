# -*- coding: utf-8 -*-
"""`.bak*` 备份归档器（2026-10-21 一次跑）—— dry-run 盘点 / 真移动。

口径（任务书 ＋ AGENTS.md 收尾动作第 3 条）：
  · 排除已归档区（`_archive*` 目录）／`.trash/`（另一出口 trash_retire.py）／node_modules
  · 只收 `>7d`（mtime 早于 now-7d）
  · 排除并行会话在途：mtime 在最近 2h 内，或文件名带 `_m<数字>` 会话号后缀
  · 同一原文件 ＋ 同一 tag 只留最近一次（更早的进归档集）
  · 引用保护：文件名被 tools/ · docs/ · *.json · *.py · *.md 硬编码引用 ⇒ 跳过

用法：
    python tools/_bak_archive_20261021.py --phase inv     # 写盘点 JSON ＋ grep 模式表
    python tools/_bak_archive_20261021.py --phase plan    # 读盘点＋引用命中 → 写 manifest ＋ 汇总
    python tools/_bak_archive_20261021.py --phase apply   # 按 manifest 真移动（dry-run 默认关）
"""
import argparse
import datetime
import json
import os
import re
import shutil
import stat as statmod
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(REPO)

TODAY = datetime.date.today().strftime("%Y%m%d")
DEST_REL = "tools/_archive_bak_" + TODAY
MANIFEST_REL = DEST_REL + "/_manifest.tsv"

WORK = os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp"
INV_JSON = os.path.join(WORK, "bak_inv_%s.json" % TODAY)
PAT_TXT = os.path.join(WORK, "bak_patterns_%s.txt" % TODAY)
HITS_TXT = os.path.join(WORK, "bak_refhits_%s.txt" % TODAY)

SEVEN_D = 7 * 86400
TWO_H = 2 * 3600
SKIP_TOP = {".git", "__pycache__", "node_modules"}

# `<host>.bak` / `<host>.bak_<tag>`；host 取 basename 上的最后一段 .bak
BAKRE = re.compile(r"^(?P<host>.+)\.bak(?:_(?P<tag>.*))?$")
INTRANSIT_RE = re.compile(r"_m\d+")
TS_TAIL_RE = re.compile(r"_\d{8}(?:_\d{6})?$")


def walk_baks():
    """返回全仓 `.bak*` 常规文件（含归档区/trash，供分区计数）。"""
    out = []
    for dp, dn, fn in os.walk("."):
        dn[:] = [d for d in dn if d not in SKIP_TOP and d != DEST_REL.split("/")[-1]]
        rel_d = os.path.relpath(dp, ".").replace("\\", "/")
        rel_d = "" if rel_d == "." else rel_d
        for f in fn:
            if ".bak" not in f:
                continue
            rel = (rel_d + "/" + f) if rel_d else f
            try:
                st = os.lstat(rel)
            except OSError:
                continue
            if not statmod.S_ISREG(st.st_mode):
                continue
            out.append({"rel": rel, "mtime": st.st_mtime, "size": st.st_size})
    return out


def split_host_tag(rel):
    d, b = os.path.split(rel)
    m = BAKRE.match(b)
    if not m:
        return None, None
    host = (d + "/" if d else "") + m.group("host")
    return host, (m.group("tag") or "")


def is_archived(rel):
    """任一父目录名以 `_archive` 开头 或 `_archived_bak` ⇒ 已归档区。"""
    for p in rel.split("/")[:-1]:
        if p.startswith("_archive") or p == "_archived_bak":
            return True
    return False


def is_archived_literal(rel):
    """任务书字面口径：只认 `tools/_archive_bak_*/`。"""
    return rel.startswith("tools/_archive_bak")


def tag_base(tag):
    """去掉尾部 `_YYYYMMDD[_HHMMSS]` 后的 tag 基名（用于变体 B 比对）。"""
    return TS_TAIL_RE.sub("", tag)


def phase_inv():
    rows = walk_baks()
    for r in rows:
        h, t = split_host_tag(r["rel"])
        r["host"], r["tag"] = h, t
    rows.sort(key=lambda r: r["rel"])
    data = {
        "scanned_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "today": TODAY,
        "dest": DEST_REL,
        "rows": rows,
    }
    with open(INV_JSON, "w", encoding="utf-8", newline="") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    pats = sorted({os.path.basename(r["rel"]) for r in rows if r["rel"]})
    with open(PAT_TXT, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(pats) + "\n")
    print("[inv] 扫描 .bak* 常规文件 = %d" % len(rows))
    print("[inv] 盘点 JSON  -> %s" % INV_JSON)
    print("[inv] grep 模式表 -> %s（%d 条 basename）" % (PAT_TXT, len(pats)))


def load_hits():
    """解析 `grep -H -n` 输出：file:lineno:line ⇒ {basename: [ (src,line,txt) ]}"""
    hits = {}
    if not os.path.exists(HITS_TXT):
        return hits
    with open(HITS_TXT, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read().splitlines()
    # basename 集合
    data = json.load(open(INV_JSON, encoding="utf-8"))
    names = sorted({os.path.basename(r["rel"]) for r in data["rows"]}, key=len, reverse=True)
    for ln in raw:
        parts = ln.split(":", 2)
        if len(parts) < 3:
            continue
        src, lineno, text = parts[0], parts[1], parts[2]
        for n in names:
            if n in text:
                # ⛔ 不 break：一行可同时提及多个备份名（判据：漏记＝误归档）
                hits.setdefault(n, []).append((src, lineno, text.strip()[:160]))
    return hits


def phase_plan(tag_mode):
    data = json.load(open(INV_JSON, encoding="utf-8"))
    rows = data["rows"]
    hits = load_hits()
    now = datetime.datetime.now().timestamp()

    for r in rows:
        r["zone"] = ("archived" if is_archived(r["rel"])
                     else "trash" if r["rel"].startswith(".trash/")
                     else "ok")
        r["age_days"] = (now - r["mtime"]) / 86400.0
        r["mtime_iso"] = datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d %H:%M:%S")
        r["class"] = "plain" if r["tag"] == "" else "tag-old"
        r["decision"] = "SKIP"
        r["reason"] = ""

    # 同 tag 分组：key=(host, tag) 或 (host, tagbase)
    groups = {}
    for r in rows:
        if r["host"] is None:
            continue
        key_tag = r["tag"] if tag_mode == "exact" else tag_base(r["tag"])
        groups.setdefault((r["host"], key_tag), []).append(r)
    newest_of_group = {}
    for k, g in groups.items():
        g.sort(key=lambda r: (-r["mtime"], r["rel"]))
        for r in g[1:]:
            newest_of_group[r["rel"]] = g[0]["rel"]

    for r in rows:
        if r["host"] is None:
            r["reason"] = "unparsable-name"
            continue
        if r["zone"] == "archived":
            r["reason"] = ("already-archived(literal)" if is_archived_literal(r["rel"])
                           else "already-archived(general)")
            continue
        if r["zone"] == "trash":
            r["reason"] = "trash-retire-zone"
            continue
        if r["age_days"] * 86400 <= TWO_H:
            r["reason"] = "in-flight-mtime<2h"
            continue
        if r["age_days"] <= 7:
            r["reason"] = "age<=7d"
            continue
        if INTRANSIT_RE.search(os.path.basename(r["rel"])):
            r["reason"] = "in-flight-session-tag"
            continue
        if os.path.basename(r["rel"]) in hits:
            r["reason"] = "referenced"
            continue
        if r["rel"] in newest_of_group:
            r["class"] = "tag-dup"
            r["decision"] = "MOVE"
            r["reason"] = "tag-dup(kept:%s)" % newest_of_group[r["rel"]]
            continue
        r["decision"] = "MOVE"
        r["reason"] = ">7d-no-ref"

    moves = [r for r in rows if r["decision"] == "MOVE"]
    os.makedirs(DEST_REL, exist_ok=True)
    with open(MANIFEST_REL, "w", encoding="utf-8", newline="") as f:
        f.write("rel_path\tmtime\tsize\tclass\tdecision\treason\n")
        for r in rows:
            f.write("%s\t%s\t%d\t%s\t%s\t%s\n"
                    % (r["rel"], r["mtime_iso"], r["size"], r["class"], r["decision"], r["reason"]))

    # ---- 汇总 ----
    def cnt(pred, src=rows):
        return sum(1 for r in src if pred(r))

    print("=" * 62)
    print("DRY-RUN 汇总  tag_mode=%s  今天=%s  目标=%s" % (tag_mode, TODAY, DEST_REL))
    print("=" * 62)
    print("扫描 .bak* 常规文件总数        : %d" % len(rows))
    print("  ├ 已归档区(_archive*)        : %d  （字面 tools/_archive_bak* = %d）"
          % (cnt(lambda r: r["zone"] == "archived"),
             cnt(lambda r: is_archived_literal(r["rel"]))))
    print("  ├ .trash 退役区              : %d" % cnt(lambda r: r["zone"] == "trash"))
    print("  └ 活跃区待判                 : %d" % cnt(lambda r: r["zone"] == "ok"))
    active = [r for r in rows if r["zone"] == "ok"]
    print("-" * 62)
    print("活跃区 %d 份的跳过原因：" % len(active))
    order = ["age<=7d", "in-flight-mtime<2h", "in-flight-session-tag", "referenced",
             "unparsable-name"]
    for k in order:
        c = sum(1 for r in active if r["reason"] == k)
        if c:
            print("  %-24s : %d" % (k, c))
    print("-" * 62)
    print("⇒ MOVE（归档）合计            : %d" % len(moves))
    for k in ("plain", "tag-old", "tag-dup"):
        print("     %-10s : %d" % (k, cnt(lambda r: r["decision"] == "MOVE" and r["class"] == k)))
    tot = sum(r["size"] for r in moves)
    print("     合计体积    : %.2f MB" % (tot / 1048576.0))
    print("-" * 62)
    print("MOVE 目标 TOP10 目录：")
    d = {}
    for r in moves:
        d[os.path.dirname(r["rel"])] = d.get(os.path.dirname(r["rel"]), 0) + 1
    for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:10]:
        print("  %5d  %s" % (v, k))
    print("-" * 62)
    for k in ("referenced", "in-flight-session-tag", "in-flight-mtime<2h", "unparsable-name"):
        lst = [r for r in active if r["reason"] == k]
        if not lst:
            continue
        print("跳过清单[%s] 共 %d：" % (k, len(lst)))
        for r in lst[:20]:
            extra = ""
            if k == "referenced":
                h = hits[os.path.basename(r["rel"])][:2]
                extra = "  <= " + " | ".join("%s:%s" % (a, b) for a, b, _ in h)
            print("   %s%s" % (r["rel"], extra))
        if len(lst) > 20:
            print("   …（完整 %d 条见 manifest.tsv）" % len(lst))
    print("=" * 62)
    print("manifest -> %s（%d 行）" % (MANIFEST_REL, len(rows) + 1))


def phase_apply():
    if not os.path.exists(MANIFEST_REL):
        print("!! 没有 manifest，先跑 --phase plan")
        return 2
    moves = []
    with open(MANIFEST_REL, encoding="utf-8") as f:
        hdr = f.readline()
        for ln in f:
            p = ln.rstrip("\n").split("\t")
            if len(p) >= 6 and p[4] == "MOVE":
                moves.append(p[0])
    ok = fail = 0
    for rel in moves:
        dst = os.path.join(DEST_REL, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            i = 2
            while os.path.exists("%s_%d" % (dst, i)):
                i += 1
            dst = "%s_%d" % (dst, i)
        if not os.path.exists(rel):
            print("[!!] 源消失（并行会话先动过？）：%s" % rel)
            fail += 1
            continue
        shutil.move(rel, dst)
        if os.path.exists(dst) and not os.path.exists(rel):
            ok += 1
        else:
            print("[!!] 移动后断言失败：%s" % rel)
            fail += 1
    print("[apply] 移动成功 %d / 失败 %d（计划 %d）" % (ok, fail, len(moves)))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["inv", "plan", "apply"], required=True)
    ap.add_argument("--tag-mode", choices=["exact", "base"], default="exact")
    a = ap.parse_args()
    if a.phase == "inv":
        phase_inv()
    elif a.phase == "plan":
        phase_plan(a.tag_mode)
    else:
        sys.exit(phase_apply())
