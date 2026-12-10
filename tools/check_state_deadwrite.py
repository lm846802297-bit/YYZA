#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_state_deadwrite.py —— 「状态变量零写入 ⇒ 分支恒假」筛查器（判据 35zx 机器化）

🔴 为什么有它（2026-10-30 实录）：
    重写 `personality_interrogation.rpy` 时发现 `persona_stats = {logic:3, empathy:2,
    intimidate:1}` **全库零写入** ⇒ 「威吓 ≥ 2」恒为假 ⇒ 三档话术里的第三档
    **从第一秒就是死的**。没人发现，因为**从没人接过它**（未接系统）。

    同一种病还有第二例（本器首跑即抓到）：`tips_archive.rpy` 的
    `unlocked_tips` 硬编码 6 条、零写入，而 `TIPS_LIST` 有 9 条
    ⇒ `tip2/tip3/tip4` **永远不显示**，且该屏已挂在 toolbox（玩家可达）。

━━ 判据 ━━
扫 `default X = ...` 声明的变量，统计其**写入处数**。写入形态必须覆盖：
    ① `store.X[...] =` ／ `store.X =`        ② `X[...] =` ／ `X +=` 等复合赋值
    ③ `bump("X")`                              ④ `X.append/pop/add/update/...`
    ⑤ `store.X.append(...)`（⚠️ 实测漏过这一族）
    ⑥ `SetScreenVariable("X")` / `SetVariable` / `ToggleScreenVariable`（屏变量）
零写入且**被读取 > 2 处** ⇒ 候选。

⛔ 只报候选、不做自动判定：
   · 大写全名（`MEMORY_SCENARIOS` 一类）＝**只读配置表**，设计上就不写，不算缺陷 ⇒ 跳过；
   · 真正要人工看的只有小写可变状态。
   ⛔ 别把「零写入」直接当缺陷报——有相当一部分是有意的只读表。

━━ 自证 ━━
  `--selftest`：造 6 个夹具证明写入形态识别齐全（阴性对照），
     再加 1 个真「零写入」夹具证明能报出（阳性对照）。全过才算器有效。
  阴性对照不成立时 **rc=1 并明说「扫描器漏检」**，⛔ 不许带着坏器报绿（判据 35ny）。

退出码：0＝无候选（或仅有只读表）｜1＝有候选待人工复核，或自检失败｜2＝扫描面不成立
"""
import os
import re
import sys

# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
SKIP_DIRS = (".bak", "_archive", "__pycache__", "cache")

# 只读配置表的判定：全大写（含数字下划线）视为常量
CONST_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def load_sources(root):
    files = {}
    for dp, dn, fn in os.walk(root):
        if any(x in dp for x in SKIP_DIRS):
            continue
        for f in fn:
            if f.endswith(".rpy"):
                p = os.path.join(dp, f)
                try:
                    files[p] = open(p, encoding="utf-8", errors="replace").read()
                except OSError:
                    pass
    return files


def writes_of(name, t):
    """数该名字作为**赋值目标**的处数。"""
    n = re.escape(name)
    pats = [
        r"(?<![\w.])store\." + n + r"\s*(\[[^\]]*\])?\s*=(?!=)",
        r"(?<![\w.])" + n + r"\s*(\[[^\]]*\])?\s*(\+=|-=|\*=)",
        r"bump\(\s*['\"]" + n + r"['\"]",
        r"(?<![\w.])(?:store\.)?" + n + r"\.(append|pop|add|update|remove|clear|discard|setdefault|extend)\(",
        r"(?<![\w.])" + n + r"\s*(\[[^\]]*\])?\s*=(?!=)",
        r"(?:SetScreenVariable|SetVariable|SetDict|SetField)\(\s*['\"]" + n + r"['\"]",
        r"ToggleScreenVariable\(\s*['\"]" + n + r"['\"]",
    ]
    c = 0
    for pat in pats:
        for m in re.finditer(pat, t):
            ls = t.rfind("\n", 0, m.start()) + 1
            if t[ls:m.start()].lstrip().startswith("default"):
                continue
            c += 1
    return c


def scan(files):
    """返回 (候选列表, 常量跳过数)。"""
    defaults = {}
    for p, t in files.items():
        for m in re.finditer(r"^\s*default (\w+)\s*=\s*(\{[^}]*\}|\d+|\[[^\]]*\])", t, re.M):
            defaults.setdefault(m.group(1), p)

    cands = []
    consts = 0
    for name, p in defaults.items():
        if len(name) < 4:
            continue
        w = sum(writes_of(name, t) for t in files.values())
        r = sum(len(re.findall(r"(?<![\w.])" + re.escape(name) + r"\b", t))
                for t in files.values())
        if w or r <= 2:
            continue
        if CONST_RE.match(name):
            consts += 1      # 只读配置表，设计如此
            continue
        cands.append((name, r, os.path.relpath(p, ROOT)))
    cands.sort(key=lambda x: -x[1])
    return cands, consts


def selftest():
    """阴性 6 例（各写入形态必须被认出）＋ 阳性 1 例（真零写入必须报出）。"""
    files = {
        "a": "store.CAP[1] = 5\n",
        "b": "CAP2 += 1\n",
        "c": "bump(\"CAP3\", 1)\n",
        "d": "CAP4.append(1)\n",
        "e": "store.CAP5.append(1)\n",
        "f": "SetScreenVariable(\"CAP6\", 2)\n",
        # ⚠️ 阳性夹具必须用**小写**名字：全大写会被 CONST_RE 当只读表跳过
        #   （这是设计取舍——配置常量本就只读；所以夹具要贴合真实的可变状态形态）
        "g": "default deadvar = {}\nx = deadvar\ny = deadvar\nz = deadvar\n",
    }
    ok = True
    for name in ["CAP", "CAP2", "CAP3", "CAP4", "CAP5", "CAP6"]:
        n = writes_of(name, files["a"])
        n += writes_of(name, files["b"])
        n += writes_of(name, files["c"])
        n += writes_of(name, files["d"])
        n += writes_of(name, files["e"])
        n += writes_of(name, files["f"])
        good = n > 0
        print("  阴性 %-6s 写入 %d 处  %s" % (name, n, "✅" if good else "🔴 漏检"))
        ok = ok and good
    n = writes_of("deadvar", files["g"])
    print("  阳性 deadvar 写入 %d 处  %s" % (n, "✅" if n == 0 else "🔴 误判为有写入"))
    ok = ok and (n == 0)
    cands, _ = scan(files)
    hit = any(c[0] == "deadvar" for c in cands)
    print("  阳性 候选含 deadvar：%s" % ("✅" if hit else "🔴 未被报出"))
    ok = ok and hit
    print("SELFTEST: %s" % ("PASS 8/8" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()

    if not os.path.isdir(GAME):
        print("扫描面不成立：%s 不存在" % GAME)
        return 2
    files = load_sources(GAME)
    if len(files) < 50:
        print("扫描面不可信：只读到 %d 个 .rpy（应远多于此）" % len(files))
        return 2

    cands, consts = scan(files)
    print("=" * 78)
    print("状态变量「零写入」筛查（判据 35zx）")
    print("  扫描 %d 个 .rpy｜default 声明参与判定" % len(files))
    print("  跳过只读配置表（全大写常量）%d 个 —— 设计如此，⛔ 非缺陷" % consts)
    print("=" * 78)
    if not cands:
        print("✅ 无可疑的零写入可变状态")
        return 0
    print("🔍 待人工复核 %d 个（零写入但被读取 >2 处）：" % len(cands))
    for name, r, p in cands:
        print("   %-26s 读 %3d 处   %s" % (name, r, p))
    print()
    print("判读提示：零写入 ≠ 一定是缺陷。请核对该变量的**设计意图**：")
    print("  · 若是「初始就有、随剧情增补」⇒ 增补路径可能断了（本轮 tips_archive 即此）；")
    print("  · 若是「只读初值」⇒ 改用 define 而非 default，并在此器白名单登记理由。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
