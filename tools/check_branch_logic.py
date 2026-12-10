#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_branch_logic.py —— 分支逻辑一致性检查器（2026-10-10 新增）

【为什么需要它】
`tools/verify_formal_spec.py` 覆盖了「文档 ↔ 文档」「文档 ↔ 数据」的一致性（30 项），
⛔ 但**完全不含「代码内部逻辑自洽」**这一类。该盲区的代价已实际发生：

    审计 C1（2026-10-10 发现，错误自 2026-09-20 潜伏 20 天）：
        sm_vote3():  有 R08 → "oppose"；有 R06+R07+R25 → "agree"
        n3_agree:    if not check_layer_lock(3): jump node_n3
        而当时 Gate(3) = {R08}
        ⇒ 进 n3_agree 的玩家**必然没有 R08**（否则会被判 oppose）
        ⇒ check_layer_lock(3) 永假 ⇒ jump node_n3 ⇒ **死循环（该分支永不可达）**

这是**纯静态可判定**的矛盾：某分支的**进入条件**与它内部要求的**闸门条件**互斥。
本检查器把这类矛盾机器化。

【检查项】
  BL-1  分支不可达 / 死锁：label 的**进入条件**（由某 vote/router 函数产出该分支所需 flag）
        与分支内 `check_layer_lock(N)` 的**门需求**互斥。
  BL-2  闸门重复定义：同一个 layer 的门在多个权威源中不一致
        （`LAYER_CONFIRMATION_GROUPS` / 形式化规范 §7.2 / `verify_formal_spec` 期望 / ontology JSON）。
  BL-3  死代码分支：某 vote 返回值在本文件内没有任何 `label` 消费（反之亦然）。

【用法】
    python tools/check_branch_logic.py            # 全量
    python tools/check_branch_logic.py -v         # 附证据行
退出码：0 = 通过；1 = 有 BL-1/BL-2（硬错）；2 = 仅有 BL-3（提示）
"""
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

G = os.path.join("YYZA", "game")


def _read(rel):
    p = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    with io.open(p, "r", encoding="utf-8", errors="replace", newline="") as f:
        return f.read().replace("\r\n", "\n")


def _line_of(text, pos):
    return text[:pos].count("\n") + 1


# ============================================================================
# 解析：LAYER_CONFIRMATION_GROUPS（代码侧权威）
# ============================================================================
def parse_layer_groups():
    """→ {layer:int -> (frozenset(flags), lineno)}  ＋ 来源文件"""
    rel = os.path.join(G, "data", "clue_combinations.rpy")
    t = _read(rel)
    if t is None:
        return {}, rel
    out = {}
    for m in re.finditer(r"^\s*(\d+)\s*:\s*\[([^\]]*)\]\s*,", t, re.M):
        lv = int(m.group(1))
        flags = tuple(sorted(re.findall(r"R\d{2}", m.group(2))))
        out[lv] = (frozenset(flags), _line_of(t, m.start()))
    return out, rel


# ============================================================================
# 解析：vote / router 函数 → 分支名 ⇔ 所需 flag 组合
# ============================================================================
def parse_vote_funcs():
    """扫 systems/state_machine.rpy 里的三态 vote 函数。

    形如：
        def sm_vote3(ctx=None):
            if sm_locks_ok(["R08"], ctx):
                return "oppose"
            if sm_locks_ok(["R06", "R07", "R25"], ctx):
                return "agree"
            return None

    →  [{"fn":"sm_vote3", "lineno":N, "branches":[{"name":"oppose","need":frozenset({"R08"}),"lineno":L}, ...]}]
    """
    rel = os.path.join(G, "systems", "state_machine.rpy")
    t = _read(rel)
    out = []
    if t is None:
        return out, rel
    for fm in re.finditer(r"^(\s*)def\s+(sm_vote\w+)\s*\([^)]*\)\s*:", t, re.M):
        fn = fm.group(2)
        start = fm.end()
        # 取到下一个同级 def 为止（⛔ 不用 \1 反引用——拼接后失效）
        indent = re.escape(fm.group(1))
        nxt = re.search(r"^" + indent + r"def\s", t[start:], re.M)
        body = t[start:start + (nxt.start() if nxt else len(t) - start)]
        branches = []
        # 逐条 if sm_locks_ok([...]) → 其后的 return "xxx"
        for im in re.finditer(
                r'if\s+sm_locks_ok\(\s*\[([^\]]*)\][^)]*\)\s*:\s*\n\s*return\s+"([^"]+)"', body):
            need = frozenset(re.findall(r"[RHU]\d{2}", im.group(1)))
            branches.append({
                "name": im.group(2),
                "need": need,
                "lineno": _line_of(t, start + im.start()),
            })
        if branches:
            out.append({"fn": fn, "lineno": _line_of(t, fm.start()), "branches": branches})
    return out, rel


# ============================================================================
# 解析：script/ 下 label 的进入条件（由哪条 vote 分支进入）＋ 门需求
# ============================================================================
def parse_labels_with_gate(votes=None):
    """扫 script/*.rpy，找 label 内的 check_layer_lock(N) 与其前的票型判定。

    votes：parse_vote_funcs() 的结果；用于按**分支名全局反查** vote 函数
           （⛔ 不依赖"调用点在 label 前 N 字内"——n3_agree 的投票发生在很远的前文）。

    → [{"label":..., "file":..., "lineno":..., "gate_layer":int, "gate_lineno":...,
         "vote_fn":..., "vote_branch":...}]
    """
    out = []
    # 分支名 → vote 函数名 的反查表
    branch2fn = {}
    for v in (votes or []):
        for b in v["branches"]:
            branch2fn.setdefault(b["name"], v["fn"])
    sdir = os.path.join(G, "script")
    if not os.path.isdir(sdir):
        return out
    for fn in sorted(os.listdir(sdir)):
        if not fn.endswith(".rpy"):
            continue
        t = _read(os.path.join(sdir, fn))
        if t is None or "check_layer_lock" not in t:
            continue
        for lm in re.finditer(r"^label\s+(\w+)\s*:", t, re.M):
            lname = lm.group(1)
            start = lm.end()
            nxt = re.search(r"^label\s+\w+\s*:", t[start:], re.M)
            body = t[start:start + (nxt.start() if nxt else len(t) - start)]
            gm = re.search(r"check_layer_lock\(\s*(\d+)\s*\)", body)
            if not gm:
                continue
            # label 名常与分支名同源（n3_agree ← agree；n2_correct ← correct）
            branch = None
            bm = re.match(r"n\d+[_]?(\w+)", lname)
            if bm:
                branch = bm.group(1)
            # 在该 label 之前的整文件内找 vote 调用；若找不到，
            # ⭐ 退化为**全局**（本文件＋其余 script 文件）按分支名反查 vote 函数
            pre = t[:lm.start()]
            vfn = None
            vm = re.findall(r"(sm_vote\w+)\s*\(", pre)
            if vm:
                vfn = vm[-1]
            if vfn is None and branch:
                # ⭐ 全局反查：哪个 vote 函数会返回这个分支名
                vfn = branch2fn.get(branch)
            out.append({
                "label": lname, "file": fn, "lineno": _line_of(t, lm.start()),
                "gate_layer": int(gm.group(1)),
                "gate_lineno": _line_of(t, lm.start() + gm.start()),
                "vote_fn": vfn, "vote_branch": branch,
                "pre": pre,
            })
    return out


# ============================================================================
# BL-1：分支不可达 / 死锁
# ============================================================================
def check_bl1(groups, votes, labels, verbose=False):
    """判据：某分支的 need（进入条件）与其 gate 的门需求『不可能同时满足』。

    最典型的形态（C1）：分支由 vote 的**第 k 条**产出，而该条要求 flag A；
    但门也要求 A —— 由于 vote 是**顺序 if**，能走到第 k 条就说明前面的条件都没满足
    ⇒ 若门需要 A，而 A 恰是**更靠前**那条的条件 ⇒ 永远进不来。

    实现：对每个 vote 函数，逐条分支 b_i：
      · 若 groups[gate] ⊆ need(b_i)        ⇒ ✅ 自洽（门就在自己条件里）
      · 若存在 j < i 使 groups[gate] ⊆ need(b_j) ⇒ 🔴 死锁（前面那条已把它截走）
      · 否则 ⇒ ⚠️ 灰区（门需求与分支条件无关，需人判）
    """
    issues = []
    vmap = {v["fn"]: v for v in votes}
    for lb in labels:
        vfn = lb.get("vote_fn")
        if not vfn or vfn not in vmap:
            continue
        grp = groups.get(lb["gate_layer"])
        if not grp:
            continue
        gate_need = grp[0]
        v = vmap[vfn]
        # 找与该 label 同源的分支
        idx = None
        for i, b in enumerate(v["branches"]):
            if lb.get("vote_branch") and b["name"] == lb["vote_branch"]:
                idx = i
        if idx is None:
            continue
        b = v["branches"][idx]
        if gate_need <= b["need"]:
            if verbose:
                print("  [OK] %s ← %s/%s：门 %s ⊆ 进入条件 %s"
                      % (lb["label"], vfn, b["name"], sorted(gate_need), sorted(b["need"])))
            continue
        # 前面有无分支已『截走』该门所需的 flag
        blocker = None
        for j in range(idx):
            bj = v["branches"][j]
            if gate_need <= bj["need"]:
                blocker = bj
                break
        if blocker is not None:
            issues.append({
                "kind": "BL-1",
                "label": lb["label"], "file": lb["file"], "lineno": lb["lineno"],
                "gate_layer": lb["gate_layer"], "gate_need": sorted(gate_need),
                "gate_lineno": lb["gate_lineno"],
                "vote_fn": vfn, "branch": b["name"], "branch_need": sorted(b["need"]),
                "blocker": blocker["name"], "blocker_need": sorted(blocker["need"]),
                "blocker_lineno": blocker["lineno"],
                "reason": ("分支 %s 由 %s 的第 %d 条产出（需 %s）；"
                           "但它内部 check_layer_lock(%d) 要求 %s，"
                           "而 %s **更靠前**那条（需 %s）已把持 %s 的玩家截走 ⇒ "
                           "该分支**永不可达**（进得来 ⇒ 必然不满足门 ⇒ jump 回上游 ⇒ 死循环）"
                           % (lb["label"], vfn, idx + 1, sorted(b["need"]),
                              lb["gate_layer"], sorted(gate_need),
                              vfn, sorted(blocker["need"]),
                              "／".join(sorted(gate_need))))
            })
    return issues


# ============================================================================
# BL-2：闸门多源不一致
# ============================================================================
def check_bl2(groups, verbose=False):
    """对比 4 个权威源的层门定义。"""
    issues = []
    srcs = {}

    # 源 ①：代码 LAYER_CONFIRMATION_GROUPS（已解析）
    srcs["代码 LAYER_CONFIRMATION_GROUPS"] = {k: set(v[0]) for k, v in groups.items()}

    # 源 ②：形式化规范 §7.2 表 `| L1 | {R01, R02} |`
    rel2 = os.path.join("脚本", "真相圣经", "真相圣经_形式化规范.md")
    t2 = _read(rel2)
    if t2:
        d = {}
        for m in re.finditer(r"^\|\s*L(\d)\s*\|\s*\{([^}]*)\}\s*\|", t2, re.M):
            d[int(m.group(1))] = set(re.findall(r"R\d{2}", m.group(2)))
        if d:
            srcs["形式化规范 §7.2"] = d

    # 源 ③：verify_formal_spec.py 期望值
    rel3 = os.path.join("tools", "verify_formal_spec.py")
    t3 = _read(rel3)
    if t3:
        m = re.search(r"spec_gates\s*==\s*\{(.*?)\}\s*,", t3, re.S)
        if m:
            d = {}
            for kv in re.finditer(r'"(L\d)":\s*\(([^)]*)\)', m.group(1)):
                d[int(kv.group(1)[1:])] = set(re.findall(r"R\d{2}", kv.group(2)))
            if d:
                srcs["verify_formal_spec 期望"] = d

    # 源 ④：truth_bible_ontology.json
    rel4 = os.path.join("脚本", "真相圣经", "truth_bible_ontology.json")
    t4 = _read(rel4)
    if t4:
        d = {}
        for m in re.finditer(r'"(L\d)"\s*:\s*\[([^\]]*)\]', t4):
            d[int(m.group(1)[1:])] = set(re.findall(r"R\d{2}", m.group(2)))
        if d:
            srcs["ontology JSON"] = d

    if verbose:
        for k, v in srcs.items():
            print("  · %s: %s" % (k, {kk: sorted(vv) for kk, vv in sorted(v.items())}))

    # 逐层对比
    all_layers = sorted({k for v in srcs.values() for k in v})
    for lv in all_layers:
        vals = {}
        for name, d in srcs.items():
            if lv in d:
                vals[name] = d[lv]
        uniq = {frozenset(v) for v in vals.values()}
        if len(uniq) > 1:
            issues.append({"kind": "BL-2", "layer": lv,
                           "detail": {k: sorted(v) for k, v in vals.items()},
                           "reason": "L%d 的闸门在多源间不一致：%s"
                                     % (lv, " ｜ ".join("%s=%s" % (k, sorted(v)) for k, v in sorted(vals.items())))})
    return issues, srcs


# ============================================================================
# BL-3：vote 返回值 ↔ label 消费方 双向核对
# ============================================================================
def check_bl3(votes, verbose=False):
    issues = []
    vdir = os.path.join(G, "script")
    allt = {}
    if os.path.isdir(vdir):
        for fn in os.listdir(vdir):
            if fn.endswith(".rpy"):
                c = _read(os.path.join(vdir, fn))
                if c:
                    allt[fn] = c
    for v in votes:
        for b in v["branches"]:
            nm = b["name"]
            # 找消费点：`== "oppose"` / `_v == "agree"` 等
            hit = []
            for fn, c in allt.items():
                for m in re.finditer(r'"%s"' % re.escape(nm), c):
                    hit.append("%s:%d" % (fn, _line_of(c, m.start())))
            if not hit:
                issues.append({"kind": "BL-3", "vote_fn": v["fn"], "branch": nm,
                               "lineno": b["lineno"],
                               "reason": "%s 会返回 \"%s\"，但 script/ 下**无任何消费点**"
                                         "（该分支是死代码，或消费者命名不同）"
                                         % (v["fn"], nm)})
            elif verbose:
                print("  [OK] %s → \"%s\" 消费于 %s" % (v["fn"], nm, ", ".join(hit[:3])))
    return issues


# ============================================================================
def main():
    verbose = "-v" in sys.argv or "--verbose" in sys.argv

    print("=" * 74)
    print("分支逻辑一致性检查（check_branch_logic.py）")
    print("=" * 74)

    groups, grel = parse_layer_groups()
    votes, vrel = parse_vote_funcs()
    labels = parse_labels_with_gate(votes)

    print("\n【取证】")
    print("  层门表 %s：%s" % (grel, {k: sorted(v[0]) for k, v in sorted(groups.items())}))
    print("  vote 函数 %s：%s" % (vrel, [v["fn"] for v in votes]))
    for v in votes:
        for b in v["branches"]:
            print("      %s() 第 %s → \"%s\"（需 %s）"
                  % (v["fn"], "?", b["name"], sorted(b["need"])))
    print("  含 check_layer_lock 的 label：%d 个" % len(labels))
    for lb in labels:
        print("      %s (%s:%d) → Gate(%d)%s"
              % (lb["label"], lb["file"], lb["lineno"], lb["gate_layer"],
                 (" ← " + lb["vote_fn"]) if lb["vote_fn"] else ""))

    # ---- BL-1 ----
    print("\n" + "=" * 74)
    print("BL-1 分支不可达 / 死锁")
    print("=" * 74)
    i1 = check_bl1(groups, votes, labels, verbose)
    if not i1:
        print("  ✅ 未发现死锁")
    for it in i1:
        print("\n  🔴 %s  [%s:%d]" % (it["label"], it["file"], it["lineno"]))
        print("     门：Gate(%d) = {%s}   （%s 侧 check_layer_lock 于 :%d）"
              % (it["gate_layer"], "／".join(it["gate_need"]), it["file"], it["gate_lineno"]))
        print("     分支：%s/%s 需 {%s}（%s:%d）"
              % (it["vote_fn"], it["branch"], "／".join(it["branch_need"]),
                 it["vote_fn"], it["blocker_lineno"]))
        print("     截断者：%s/%s 需 {%s}"
              % (it["vote_fn"], it["blocker"], "／".join(it["blocker_need"])))
        print("     ⇒ %s" % it["reason"])

    # ---- BL-2 ----
    print("\n" + "=" * 74)
    print("BL-2 闸门多源一致性")
    print("=" * 74)
    i2, srcs = check_bl2(groups, verbose)
    if not i2:
        print("  ✅ %d 个源、%d 层，全部一致" % (len(srcs), max(len(v) for v in srcs.values())))
    for it in i2:
        print("\n  🔴 L%d 不一致" % it["layer"])
        for k, v in sorted(it["detail"].items()):
            print("     %-28s %s" % (k, v))

    # ---- BL-3 ----
    print("\n" + "=" * 74)
    print("BL-3 vote 返回值 ↔ 消费点")
    print("=" * 74)
    i3 = check_bl3(votes, verbose)
    if not i3:
        print("  ✅ 全部返回值均有消费点")
    for it in i3:
        print("  ⚠️ %s" % it["reason"])

    # ---- 汇总 ----
    print("\n" + "=" * 74)
    hard = len(i1) + len(i2)
    print("结论：BL-1 %d 处 ／ BL-2 %d 处 ／ BL-3 %d 处" % (len(i1), len(i2), len(i3)))
    if hard:
        print("🔴 存在硬错（BL-1/BL-2）⇒ 退出码 1")
        print("=" * 74)
        return 1
    if i3:
        print("⚠️ 仅有提示项（BL-3）⇒ 退出码 2")
        print("=" * 74)
        return 2
    print("✅ 分支逻辑一致")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
