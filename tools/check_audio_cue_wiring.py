# -*- coding: utf-8 -*-
"""章节 / 结局 UI 音效接线门禁（QA238）。

为什么需要它（2026-12-23 QA235–QA237 复盘）：
  1. QA235 教训：`CHAPTER_START_PASSES` 原列 26 个策划 passage 名，但剧本实际调用的
     是另一组 scene 键，导致 25 个章首 `chapter_start` 音效**从未触发**。这类
     「表里有键、剧本零调用」的死表不会 lint 报错、也不会崩，只有逐键对账才抓得到。
  2. QA237 教训：主线结局入口和 outro 重复 `play_bg` 同一个结局键，会让
     `ending_reveal` 在一条收束路径里响两遍；只看全库调用次数（>=1）看不出来，
     必须看「同一条收束路径内是否可达第二次调用」。

判据：
  · `CHAPTER_START_PASSES` 每个键在剧本（非注释）里必须恰有 1 处字面
    `play_bg("<key>")` 调用——0 处＝章首音效永不触发；>1 处＝重复触发。
  · `CHAPTER_ENDING_PASSES` 每个键至少 1 处字面调用；且同一收束路径内
    （沿 jump / call / 非终止顺序流）不得到达同一键的第二个调用点
    （`ending_reveal` 双响）。
  · 路径可达分析把 `menu:` 所在标签当边界（玩家选择分支不是同一条线性收束；
    例：n3 表决枢纽 `node_n3` 可跳往多条结局，不得把不同选择误判成重复）。
  · 退出码：0 PASS／1 FAIL（点名键、文件:行号、路径与修法）／3 ENV（缺 audio_map、
    表缺失或解析失败）。

用法：
  python tools/check_audio_cue_wiring.py
  python tools/check_audio_cue_wiring.py --root <项目根>   # 供阳性对照使用
"""
import argparse
import ast
import os
import re
import sys
from collections import defaultdict, deque

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))

SKIP_DIRS = {"saves", "cache", "__pycache__", "_archive"}
LABEL_RE = re.compile(r"^\s*label\s+([A-Za-z_][\w.]*)\s*(?:\(.*?\))?\s*:")
JUMP_RE = re.compile(r"^\s*jump\s+([A-Za-z_][\w.]*)\s*$")
CALL_RE = re.compile(r"^\s*call\s+([A-Za-z_][\w.]*)\s*(?:\(.*)?$")
MENU_RE = re.compile(r"^\s*menu\b(?:\s+\w+)?\s*:")
PLAY_BG_RE = re.compile(r'play_bg\(\s*["\']([^"\']+)["\']')
TERMINAL_RE = re.compile(r"^(jump\b|return\b)")


def strip_comment(line):
    """去掉行尾 # 注释，保留引号内的 #。"""
    quote = None
    esc = False
    for i, ch in enumerate(line):
        if quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                quote = None
        else:
            if ch in "\"'":
                quote = ch
            elif ch == "#":
                return line[:i]
    return line


def extract_set(text, name):
    """从 audio_map.rpy 文本里取出 `NAME = {...}` 的字符串集合。"""
    m = re.search(r"^[ \t]*" + re.escape(name) + r"[ \t]*=[ \t]*\{", text, re.M)
    if not m:
        return None
    i = m.end() - 1
    depth, quote, esc = 0, None, False
    out = []
    while i < len(text):
        ch = text[i]
        if quote:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                quote = None
        else:
            if ch in "\"'":
                quote = ch
                out.append(ch)
            elif ch == "{":
                depth += 1
                out.append(ch)
            elif ch == "}":
                depth -= 1
                out.append(ch)
                if depth == 0:
                    break
            elif ch == "#":
                j = text.find("\n", i)
                i = len(text) if j < 0 else j
                continue
            else:
                out.append(ch)
        i += 1
    if depth != 0:
        return None
    try:
        val = ast.literal_eval("".join(out))
    except Exception:
        return None
    if not isinstance(val, (set, list, tuple)):
        return None
    if not all(isinstance(k, str) for k in val):
        return None
    return set(val)


def iter_rpy(game):
    for dp, dn, fn in os.walk(game):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            if f.endswith(".rpy"):
                rel = os.path.relpath(os.path.join(dp, f), game).replace("\\", "/")
                yield rel, os.path.join(dp, f)


def build_model(game):
    """扫描全部 .rpy（跳过 audio_map.rpy），产出标签图与字面 play_bg 调用点。"""
    labels = {}
    sites = defaultdict(list)   # key -> [(rel, line, label_name or None)]
    n_files = 0
    for rel, path in iter_rpy(game):
        if rel == "data/audio_map.rpy":
            continue
        n_files += 1
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                raw = f.read().splitlines()
        except OSError:
            continue
        lns = []
        for i, line in enumerate(raw, 1):
            m = LABEL_RE.match(strip_comment(line))
            if m:
                lns.append((i, m.group(1)))
        for idx, (ln, name) in enumerate(lns):
            end = lns[idx + 1][0] - 1 if idx + 1 < len(lns) else len(raw)
            edges = set()
            has_menu = False
            last_code = None
            for j in range(ln + 1, end + 1):
                code = strip_comment(raw[j - 1]).rstrip()
                if not code.strip():
                    continue
                last_code = code
                if MENU_RE.match(code):
                    has_menu = True
                mj = JUMP_RE.match(code)
                if mj:
                    edges.add((mj.group(1), "jump"))
                mc = CALL_RE.match(code)
                if mc and mc.group(1) not in ("screen", "expression"):
                    edges.add((mc.group(1), "call"))
                for mm in PLAY_BG_RE.finditer(code):
                    sites[mm.group(1)].append((rel, j, name))
            if last_code and not TERMINAL_RE.match(last_code.strip()) and idx + 1 < len(lns):
                edges.add((lns[idx + 1][1], "fallthrough"))
            if name in labels:
                # 同名标签跨文件：保留首个，不静默吞（报告里由调用点各自标明文件）
                pass
            else:
                labels[name] = {
                    "rel": rel,
                    "line": ln,
                    "edges": sorted(edges),
                    "has_menu": has_menu,
                }
    return labels, sites, n_files


def find_path(start, goal, labels):
    """沿 jump / call / 顺序流找 start 标签到 goal 标签的路径；menu 标签为边界。"""
    if start == goal:
        return [start]
    if start not in labels or labels[start]["has_menu"]:
        return None
    q = deque([start])
    parent = {start: None}
    how = {}
    while q:
        cur = q.popleft()
        info = labels.get(cur)
        if not info or info["has_menu"]:
            continue
        for nxt, typ in info["edges"]:
            if nxt == goal:
                path = [cur, " --%s--> " % typ, nxt]
                back = []
                x = parent.get(cur)
                while x is not None:
                    back.append(x)
                    x = parent.get(x)
                chain = list(reversed(back)) + [cur, " --%s--> " % typ, nxt]
                return chain
            if nxt in labels and nxt not in parent:
                parent[nxt] = cur
                how[nxt] = typ
                q.append(nxt)
    return None


def fmt_site(site):
    rel, line, label = site
    return "%s:%d（label %s）" % (rel, line, label if label else "（无标签）")


def check(root):
    game = os.path.join(root, "YYZA", "game")
    audio_map = os.path.join(game, "data", "audio_map.rpy")
    if not os.path.isdir(game):
        print("ENV 找不到游戏目录：%s" % game)
        return 3
    if not os.path.exists(audio_map):
        print("ENV 找不到 audio_map.rpy：%s" % audio_map)
        return 3
    with open(audio_map, encoding="utf-8", errors="replace") as f:
        map_text = f.read()
    starts = extract_set(map_text, "CHAPTER_START_PASSES")
    ends = extract_set(map_text, "CHAPTER_ENDING_PASSES")
    if starts is None or ends is None:
        print("ENV CHAPTER_START_PASSES / CHAPTER_ENDING_PASSES 缺失或无法解析")
        return 3

    labels, sites, n_files = build_model(game)
    n_calls = sum(len(v) for v in sites.values())
    print("章节音效接线对账：CHAPTER_START_PASSES %d 键｜CHAPTER_ENDING_PASSES %d 键"
          % (len(starts), len(ends)))
    print("射程：%d 个 .rpy｜%d 个字面 play_bg 调用点｜%d 个标签"
          % (n_files, n_calls, len(labels)))

    errors = []

    # ① 章首键：恰好 1 处字面调用
    for k in sorted(starts):
        ss = sites.get(k, [])
        if not ss:
            errors.append("❌ [START] %s：零调用——清单键在剧本（非注释）里没有字面 "
                          "play_bg(\"%s\")，该章首 chapter_start 永不触发" % (k, k))
        elif len(ss) > 1:
            errors.append("❌ [START] %s：重复 %d 处调用（同键多处会重复播 chapter_start）"
                          % (k, len(ss)))
            for st in ss:
                errors.append("      · %s" % fmt_site(st))
        else:
            print("  ✅ [START] %-32s %s" % (k, fmt_site(ss[0])))

    # ② 结局键：至少 1 处；同一收束路径内不得重复可达
    for k in sorted(ends):
        ss = sites.get(k, [])
        if not ss:
            errors.append("❌ [END] %s：零调用——清单键在剧本（非注释）里没有字面 "
                          "play_bg(\"%s\")，ending_reveal 永不触发" % (k, k))
            continue
        dup_found = False
        for i in range(len(ss)):
            for j in range(i + 1, len(ss)):
                a, b = ss[i], ss[j]
                la, lb = a[2], b[2]
                path = None
                if la is not None and la == lb:
                    path = [la, "（同一标签内第二次调用）"]
                else:
                    if la:
                        path = find_path(la, lb, labels)
                    if path is None and lb:
                        path = find_path(lb, la, labels)
                        if path is not None:
                            a, b = b, a
                if path:
                    dup_found = True
                    errors.append("❌ [END] %s：同一条收束路径里重复触发 ending_reveal" % k)
                    errors.append("      · 入口 %s" % fmt_site(a))
                    errors.append("      · 再次 %s" % fmt_site(b))
                    if isinstance(path, list):
                        errors.append("      · 路径：%s" % "".join(
                            str(x) if x.startswith(" ") else x for x in path))
                    errors.append("      · 修法：同一条结局收束只保留入口处一次 "
                                  "play_bg(\"%s\")，删掉后续重复调用" % k)
        if not dup_found:
            if len(ss) == 1:
                print("  ✅ [END]   %-32s %s" % (k, fmt_site(ss[0])))
            else:
                print("  ✅ [END]   %-32s %d 处调用，分属不同收束分支（无同路径重复）"
                      % (k, len(ss)))

    if errors:
        print("\nFAIL %d 项：" % sum(1 for e in errors if e.startswith("❌")))
        for e in errors:
            print(e)
        print("\nRESULT: FAIL")
        return 1

    print("\nPASS 全部章首键恰有 1 处接线，全部结局键无同路径重复调用")
    print("RESULT: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser(description="章节 / 结局 UI 音效接线门禁")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="项目根目录")
    args = ap.parse_args()
    return check(args.root)


if __name__ == "__main__":
    sys.exit(main())