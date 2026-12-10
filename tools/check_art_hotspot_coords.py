# -*- coding: utf-8 -*-
"""tools/check_art_hotspot_coords.py —— 美术执行单 §八 与现场热点坐标静态对照

判据（2026-11-16 主人点名「可查一下」）：
  `design/art-bible/案发现场CG_补图执行单_20260915.md` 的 §八
  「可点触发区坐标」表，每一行的 site_id / hotspot / 线索 / x / y
  必须与 `YYZA/game/data/investigation_sites.rpy` 的 `hotspots` 一致。

口径：
  · **唯一权威是 `investigation_sites.rpy`**；执行单只是外发执行层。
  · 坐标是触发区中心，0–1、左上原点；表内允许 3 位小数，比较容差 0.001。
  · 有 required 或 type=H/R 线索热点的现场必须出现在 §八；该现场所有
    type=H/R 的线索热点必须列入，required 里的每条线索都必须有一行，
    防止新增现场/线索点漏给美术（ambient 氛围点不在执行单射程）。
  · §八 表头列序固定，分隔行必须在表头之后出现且同列数，防止缺分隔行、
    改列/少列后把 x/y 读错列而静默通过。
  · 源数据先过 schema：每个 hotspot 必须有 id 与有限 0–1 坐标；同现场
    id 不得重复；H/R 必须带 clue_id；required 必须是线索字符串且能在
    本现场找到 type=H/R 落点。结构错误 rc=2，语义不一致 rc=1。
  · 残缺/重复行、空线索、越界坐标、线索不匹配、现场或 hotspot 不存在，
    均报红。

退出码：0＝全部一致；1＝有漂移/漏项；2＝数据表或 §八 表解析失败。
⛔ 不 import Ren'Py：`.rpy` 用括号配对＋ast.literal_eval 读（同
   `check_investigation_map_complete.py`）。
"""
import argparse
import ast
import math
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REL_SITES = os.path.join("YYZA", "game", "data", "investigation_sites.rpy")
REL_DOC = os.path.join("design", "art-bible", "案发现场CG_补图执行单_20260915.md")
TOL = 0.001


def extract_dict(text, name):
    """从 `define NAME = {...}` 里抠出 dict 字面量（忽略字符串/注释里的花括号）。"""
    m = re.search(r"%s\s*=\s*\{" % re.escape(name), text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth = 0
    quote = None
    esc = False
    comment = False
    i = start
    while i < len(text):
        ch = text[i]
        if comment:
            if ch == "\n":
                comment = False
        elif quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif quote in ("'''", '"""'):
                if text.startswith(quote, i):
                    quote = None
                    i += 2
            elif ch == quote:
                quote = None
        else:
            if ch == "#":
                comment = True
            elif ch in ("'", '"'):
                if text.startswith(ch * 3, i):
                    quote = ch * 3
                    i += 2
                else:
                    quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return ast.literal_eval(text[start:i + 1])
        i += 1
    return None


def strip_code(s):
    return (s or "").strip().strip("`").strip()


def norm_type(h):
    """热点类型归一化；源数据若写成小写 h/r，也按 H/R 线索点处理。"""
    return str((h or {}).get("type", "")).strip().upper()


def required_set(site):
    """required 允许 list/tuple 或单条字符串；返回去空后的线索集合。"""
    req = (site or {}).get("required")
    if req is None:
        return set()
    if isinstance(req, str):
        return {req.strip()} if req.strip() else set()
    if isinstance(req, (list, tuple)):
        return {str(v).strip() for v in req if str(v).strip()}
    return set()


def validate_sites(sites):
    """校验 INVESTIGATION_SITES 的坐标契约。

    返回 (errors, failures)：
      errors   = 结构不合法（缺 x/y、坐标非数字/非有限、site/hotspots 形态错）⇒ rc=2
      failures = 语义不合法（同现场 id 重复、坐标越界、H/R 缺 clue_id、
                 required 线索找不到 H/R 落点）⇒ 计入 rc=1
    """
    errors = []
    failures = []
    if not isinstance(sites, dict) or not sites:
        return ["INVESTIGATION_SITES 不是非空 dict"], []
    for sid, site in sites.items():
        if not isinstance(sid, str) or not sid.strip():
            errors.append("现场 key 不是非空字符串：%r" % (sid,))
            continue
        if not isinstance(site, dict):
            errors.append("现场 `%s` 不是 dict" % sid)
            continue
        hs = site.get("hotspots")
        if not isinstance(hs, list):
            errors.append("现场 `%s` 的 hotspots 不是 list" % sid)
            continue

        ids = {}
        hr_clues = set()
        for idx, h in enumerate(hs):
            if not isinstance(h, dict):
                errors.append("现场 `%s` 第 %d 个 hotspot 不是 dict" % (sid, idx + 1))
                continue
            hid = h.get("id")
            if not isinstance(hid, str) or not hid.strip():
                errors.append("现场 `%s` 第 %d 个 hotspot 缺 id" % (sid, idx + 1))
                continue
            hid = hid.strip()
            if hid in ids:
                failures.append("现场 `%s` 的 hotspot id `%s` 重复" % (sid, hid))
            ids[hid] = h

            for key in ("x", "y"):
                if key not in h:
                    errors.append("现场 `%s` 的 hotspot `%s` 缺 %s" % (sid, hid, key))
                    continue
                try:
                    v = float(h[key])
                except (TypeError, ValueError):
                    errors.append("现场 `%s` 的 hotspot `%s` 的 %s 不是数字：%r"
                                  % (sid, hid, key, h[key]))
                    continue
                if not math.isfinite(v):
                    errors.append("现场 `%s` 的 hotspot `%s` 的 %s 不是有限数：%r"
                                  % (sid, hid, key, h[key]))
                elif not (0.0 <= v <= 1.0):
                    failures.append("现场 `%s` 的 hotspot `%s` 的 %s 越界：%r"
                                    % (sid, hid, key, v))

            if norm_type(h) in ("H", "R"):
                cid = h.get("clue_id")
                if not isinstance(cid, str) or not cid.strip():
                    failures.append("现场 `%s` 的 %s 热点 `%s` 缺 clue_id"
                                    % (sid, norm_type(h), hid))
                else:
                    hr_clues.add(cid.strip())

        req = site.get("required")
        if req is None:
            req = []
        elif isinstance(req, str):
            req = [req]
        elif isinstance(req, (list, tuple)):
            req = list(req)
        else:
            errors.append("现场 `%s` 的 required 不是 list/str：%r" % (sid, req))
            req = []
        for clue in req:
            if not isinstance(clue, str) or not clue.strip():
                errors.append("现场 `%s` 的 required 含非空字符串之外的值：%r" % (sid, clue))
                continue
            if clue.strip() not in hr_clues:
                failures.append("现场 `%s` 的 required 线索 `%s` 没有 type=H/R 热点可落点"
                                % (sid, clue.strip()))
    return errors, failures


def load_doc_rows(doc_text):
    """只读 §八；返回 (rows, error)。row = dict(card, site, hs, clue, x, y, point)。"""
    expected_header = ["执行单卡", "site_id", "当前现场 CG", "hotspot", "线索", "x", "y", "点位"]
    start = doc_text.find("## 八、")
    if start < 0:
        return [], "执行单找不到 `## 八、`"
    end = doc_text.find("\n## ", start + 1)
    section = doc_text[start:] if end < 0 else doc_text[start:end]
    rows = []
    header_seen = False
    separator_seen = False
    for line in section.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and all(c and set(c) <= set("-: ") for c in cells):
            if not header_seen:
                return [], "§八 分隔行出现在表头前：%r" % (s,)
            if separator_seen:
                return [], "§八 出现多个分隔行：%r" % (s,)
            if len(cells) != 8:
                return [], "§八 分隔行列数不是 8：%r" % (s,)
            separator_seen = True
            continue
        if len(cells) != 8:
            return [], "§八 表格列数不是 8：%r" % (s,)
        if cells[0] == "执行单卡":
            if header_seen:
                return [], "§八 重复表头：%r" % (s,)
            if separator_seen:
                return [], "§八 表头出现在分隔行后：%r" % (s,)
            if cells != expected_header:
                return [], "§八 表头列序不符：%r（应为 %r）" % (cells, expected_header)
            header_seen = True
            continue
        if not header_seen:
            return [], "§八 数据行出现在表头前：%r" % (s,)
        if not separator_seen:
            return [], "§八 表头后缺少分隔行：%r" % (s,)
        try:
            x = float(cells[5])
            y = float(cells[6])
        except ValueError:
            return [], "§八 坐标不是数字：%r" % (s,)
        if not (math.isfinite(x) and math.isfinite(y)):
            return [], "§八 坐标不是有限数：%r" % (s,)
        rows.append({
            "card": strip_code(cells[0]),
            "site": strip_code(cells[1]),
            "hs": strip_code(cells[3]),
            "clue": strip_code(cells[4]),
            "x": x,
            "y": y,
            "point": cells[7].strip(),
        })
    if not header_seen:
        return [], "§八 缺表头（无法确认列序）"
    if not separator_seen:
        return [], "§八 表格缺少分隔行"
    if not rows:
        return [], "§八 表格没有数据行"
    return rows, None


def check(root):
    with open(os.path.join(root, REL_SITES), "r", encoding="utf-8") as f:
        sites_text = f.read()
    with open(os.path.join(root, REL_DOC), "r", encoding="utf-8") as f:
        doc_text = f.read()

    try:
        sites = extract_dict(sites_text, "INVESTIGATION_SITES")
    except (SyntaxError, ValueError, TypeError) as e:
        print("FAIL 数据表解析失败：%s（%s）" % (REL_SITES, e))
        return 2
    if not isinstance(sites, dict) or not sites:
        print("FAIL 数据表解析失败：%s" % REL_SITES)
        return 2
    schema_errors, schema_failures = validate_sites(sites)
    if schema_errors:
        for v in schema_errors:
            print("  ❌ " + v)
        print("FAIL 数据表结构不合法：%s" % REL_SITES)
        return 2
    rows, err = load_doc_rows(doc_text)
    if err:
        print("FAIL %s" % err)
        return 2

    failures = list(schema_failures)
    seen = set()
    doc_sites = set()
    doc_hs = set()
    doc_clues = {}
    for r in rows:
        key = (r["site"], r["hs"])
        if key in seen:
            failures.append("%s：§八 重复行 %s / `%s`" % (r["card"], r["site"], r["hs"]))
            continue
        seen.add(key)
        doc_sites.add(r["site"])
        doc_hs.add(key)
        if r["clue"]:
            doc_clues.setdefault(r["site"], set()).add(r["clue"])

        site = sites.get(r["site"])
        if site is None:
            failures.append("%s：site_id `%s` 不在 investigation_sites.rpy" % (r["card"], r["site"]))
            continue
        hmap = {h.get("id"): h for h in (site.get("hotspots") or []) if isinstance(h, dict)}
        h = hmap.get(r["hs"])
        if h is None:
            failures.append("%s：hotspot `%s` 不在现场 `%s`" % (r["card"], r["hs"], r["site"]))
            continue
        hx, hy = float(h.get("x")), float(h.get("y"))
        if abs(hx - r["x"]) > TOL or abs(hy - r["y"]) > TOL:
            failures.append("%s：`%s` 坐标漂移，执行单 (%.3f, %.3f) ≠ sites (%.3f, %.3f)"
                            % (r["card"], r["hs"], r["x"], r["y"], hx, hy))
        if not (0.0 <= r["x"] <= 1.0 and 0.0 <= r["y"] <= 1.0):
            failures.append("%s：`%s` 坐标越界 (%.3f, %.3f)" % (r["card"], r["hs"], r["x"], r["y"]))
        if not r["clue"]:
            failures.append("%s：`%s` 线索为空，无法核对（美术不知道留哪个触点）"
                            % (r["card"], r["hs"]))
        elif r["clue"] != str(h.get("clue_id") or "").strip():
            failures.append("%s：`%s` 线索不符，执行单 %s ≠ sites %r"
                            % (r["card"], r["hs"], r["clue"], h.get("clue_id")))

    # 有 required 或 H/R 线索热点的现场必须进执行单；其所有线索热点必须列全
    required_sites = {sid for sid, v in sites.items() if required_set(v)}
    hr_sites = {
        sid for sid, v in sites.items()
        if any(isinstance(h, dict) and norm_type(h) in ("H", "R")
               for h in (v.get("hotspots") or []))
    }
    must_doc = required_sites | hr_sites
    for sid in sorted(must_doc - doc_sites):
        reasons = []
        if sid in required_sites:
            reasons.append("required")
        if sid in hr_sites:
            reasons.append("H/R 线索热点")
        failures.append("现场 `%s` 有 %s，但 §八 未列" % (sid, " / ".join(reasons)))

    # required 里的每一条线索都必须有对应的执行单行，否则美术无点位可放
    for sid in sorted(required_sites & doc_sites):
        missing_req = sorted(required_set(sites[sid]) - doc_clues.get(sid, set()))
        if missing_req:
            failures.append("现场 `%s` 的 required 线索 %s 未列入 §八"
                            % (sid, "/".join(missing_req)))

    for sid in sorted(doc_sites & set(sites)):
        for h in (sites[sid].get("hotspots") or []):
            if not isinstance(h, dict):
                continue
            hid = str(h.get("id") or "").strip()
            if not hid:
                continue
            if norm_type(h) in ("H", "R"):
                if (sid, hid) not in doc_hs:
                    failures.append("现场 `%s` 的线索热点 `%s` 未列入 §八（美术不知道要留触点）"
                                    % (sid, hid))

    print("扫描：%d 个现场 / %d 个热点；required 现场 %d 个"
          % (len(doc_sites), len(rows), len(required_sites)))
    if failures:
        for v in failures:
            print("  ❌ " + v)
        print("FAIL —— 执行单坐标/漏项与 investigation_sites.rpy 不一致")
        return 1
    print("✅ PASS —— §八 坐标、线索与 hotspots 全部一致，无漏项")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=PROJ)
    args = ap.parse_args()
    return check(os.path.abspath(args.root))


if __name__ == "__main__":
    sys.exit(main())
