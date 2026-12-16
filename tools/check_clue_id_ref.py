# -*- coding: utf-8 -*-
"""check_clue_id_ref.py —— `has("X")` / `add_flag("X")` 引用的 ID 是否真在注册表。

为什么是真 bug（静默锁死，lint 完全不报）：
  `has(cid)` = `resolve_flag_id(cid) in store.collected`。
  cid 拼错 ⇒ resolve 原样返回 ⇒ 永远查不到 ⇒ **该段内容永久不可达**，
  玩家侧表现为「线索明明拿到了，这段却没解锁」，且没有任何报错可循。

权威 ID 集合（本器口径，缺一即误报）：
  ① `data/clues.rpy` 三层表（CLUES_H / CLUES_R / CLUES_U）的键（值形态 `dict(` 或 `{`）
  ② `data/clue_combinations.rpy` 的组合件键（`H_xxx`）
  ③ `data/flag_map.json` 的 `map` 键与值（f_xxx ↔ canonical）
  ④ `CLUES_R_LEGACY_ALIASES` 的键与值（旧名兼容）
  ⑤ 数据文件里显式声明的**非 clue 剧情旗标**（2026-12-10 / 12-16 加）：
     `data/evidence_chains.rpy` 的 `requires`、`systems/ai_brain/brain_knowledge.rpy`
     的 gate `"flags"`、`data/timeline_events.rpy` 的 `after_clues`
     —— 它们与线索共写 `store.collected`，但刻意不进 clues 注册表

🔴 必须剥「字符串内的 has」：docstring 里的示例 `has("R01")`、
   `"complete_check": "has('H_NONE')"` 这类条件表达式字符串都**不是**真调用。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_HAS = re.compile(r"\bhas\s*\(\s*([\"'])([^\"']+)\1\s*\)")
RE_ADD_FLAG = re.compile(r"\badd_flag\s*\(\s*([\"'])([^\"']+)\1\s*\)")
RE_HAS_ALIAS = re.compile(r"\bhas_alias\s*\(\s*([\"'])([^\"']+)\1\s*\)")
RE_TABLE_KEY = re.compile(r'^\s*"([^"]+)"\s*:\s*(?:\{|\bdict\s*\()')


def string_mask(lines):
    """逐字符标记该位置是否处于字符串/注释内部（True=不是代码）。"""
    masks = []
    in_triple = None
    for raw in lines:
        mask = [False] * len(raw)
        i = 0
        n = len(raw)
        while i < n:
            if in_triple:
                j = raw.find(in_triple, i)
                if j < 0:
                    for k in range(i, n):
                        mask[k] = True
                    i = n
                    break
                for k in range(i, j + 3):
                    mask[k] = True
                in_triple = None
                i = j + 3
                continue
            ch = raw[i]
            if ch == "#":
                for k in range(i, n):
                    mask[k] = True
                break
            if raw.startswith('"""', i) or raw.startswith("'''", i):
                in_triple = raw[i:i + 3]
                mask[i] = mask[i + 1] = mask[i + 2] = True
                i += 3
                continue
            if ch in ('"', "'"):
                q = ch
                mask[i] = True
                j = i + 1
                while j < n:
                    if raw[j] == "\\":
                        mask[j] = True
                        if j + 1 < n:
                            mask[j + 1] = True
                        j += 2
                        continue
                    mask[j] = True
                    if raw[j] == q:
                        j += 1
                        break
                    j += 1
                i = j
                continue
            i += 1
        masks.append(mask)
    return masks


def load_json_map(path):
    keys, vals = set(), set()
    if not os.path.exists(path):
        return keys, vals
    try:
        import json
        with io.open(path, encoding="utf-8") as f:
            data = json.load(f)
        for k, v in (data.get("map") or {}).items():
            keys.add(str(k))
            if isinstance(v, str):
                vals.add(v)
    except Exception as e:
        print("⚠️  flag_map.json 读取失败：%r" % (e,))
    return keys, vals


def main():
    files = {}
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                try:
                    with io.open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read().splitlines()
                except Exception:
                    pass

    valid = set()
    for rel in ("data/clues.rpy", "data/clue_combinations.rpy"):
        for raw in files.get(rel, []):
            m = RE_TABLE_KEY.match(raw)
            if m:
                valid.add(m.group(1))
    # legacy aliases：`"旧": "新"` 对
    for ln in files.get("data/clues.rpy", []):
        for m in re.finditer(r'"([^"]+)"\s*:\s*"([^"]+)"', ln):
            valid.add(m.group(1)); valid.add(m.group(2))
    mk, mv = load_json_map(os.path.join(ROOT, "data", "flag_map.json"))
    valid |= mk | mv
    # ⭐ 证据链 `requires` 里的裸旗标：`add_flag("seen_ring_inscription")` 是
    #   evidence_chains.rpy 刻意使用的**非 clue store 旗标**（不进 clues 注册表），
    #   旧版只认 clue 表 ⇒ 误报「未在注册表/别名表」。把它声明的 requires 一并
    #   收进权威集合（2026-12-10 取证：data/evidence_chains.rpy:20 ring 链）。
    n_chain = 0
    for raw in files.get("data/evidence_chains.rpy", []):
        m = re.search(r'"requires"\s*:\s*\(([^)]*)\)', raw)
        if m:
            for x in re.findall(r'"([^"]+)"', m.group(1)):
                if x not in valid:
                    valid.add(x); n_chain += 1
    # ⭐ 2026-12-16：与 requires 同法——AI 知识门 gate 的 `"flags"` 与时间轴的 `after_clues`
    #   也刻意写非 clue 旗标（如 `d7_makkato_lineage_revealed`：script/d7_church.rpy:1414 与
    #   systems/player_behavior.rpy:499 同口径 add_flag、brain_knowledge.rpy:470 作 gate 读取，
    #   12-15 已核为剧情 flag 而非线索编号），收进权威集合，避免长期占着候选。
    n_decl = 0
    for rel, pat in (("systems/ai_brain/brain_knowledge.rpy", r'"flags"\s*:\s*\[([^\]]*)\]'),
                     ("data/timeline_events.rpy", r'"after_clues"\s*:\s*\(([^)]*)\)')):
        for raw in files.get(rel, []):
            m = re.search(pat, raw)
            if m:
                for x in re.findall(r'"([^"]+)"', m.group(1)):
                    if x not in valid:
                        valid.add(x); n_decl += 1

    print("扫描 .rpy: %d 个文件" % len(files))
    print("权威 ID 集合: %d 个（注册表 + 别名 + flag_map + 证据链 requires %d 个 + gate/after_clues 声明 %d 个）" % (len(valid), n_chain, n_decl))

    cands = []
    n_ref = 0
    for rel, lines in files.items():
        if os.path.basename(rel).startswith("_") and os.path.basename(rel).endswith("_probe.rpy"):
            continue   # 探针不计
        masks = string_mask(lines)
        for idx, raw in enumerate(lines, 1):
            mask = masks[idx - 1]
            for rx, tag in ((RE_HAS, "has"), (RE_ADD_FLAG, "add_flag"), (RE_HAS_ALIAS, "has_alias")):
                for m in rx.finditer(raw):
                    if mask[m.start()]:
                        continue   # 出现在字符串/注释里 ⇒ 不是真调用
                    cid = m.group(2)
                    n_ref += 1
                    if cid not in valid:
                        cands.append((tag, cid, rel, idx, raw.strip()[:110]))

    print("字面量真实调用: %d 处（has / add_flag / has_alias）" % n_ref)
    if not cands:
        print("\n=== 候选: 0（所有字面量 ID 均已登记） ===")
        return 0
    print("\n=== 候选 %d 处 ===" % len(cands))
    seen = set()
    for tag, cid, rel, idx, src in cands:
        key = (tag, cid)
        if key in seen:
            continue
        seen.add(key)
        print("  [%s] \"%s\"  ← 未在注册表/别名表   %s:%d" % (tag, cid, rel, idx))
        print("        %s" % src)
    print("\n（同 ID 同调用形态只列首次出现；共 %d 处原始命中）" % len(cands))
    return 1


if __name__ == "__main__":
    sys.exit(main())
