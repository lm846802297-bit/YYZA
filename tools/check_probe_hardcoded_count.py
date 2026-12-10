# -*- coding: utf-8 -*-
"""check_probe_hardcoded_count.py —— 探针「钉死总数」门禁（2026-10-28 新建）。

⭐⭐ 治什么（**同一个坑已复发三次**，⛔ 不是理论风险）：
   探针断言 `len(数据表) == 12`。实装**合法扩张**（加场景/加站点）后，该断言恒 FAIL，
   但**看起来像实装坏了**。历史（同一探针 `_search_probe` 内）：
     · `:208-211` 注释记第一次：原断言 `==11` 自 2026-10-03 起 FAIL，「**探针失效多日**」
     · 2026-10-07 改 `==12`（认了 ambient_anomaly）
     · `:654-656` 注释记第二次：原断言 `==5` 是 09-29 旧值，10 月新增 8 个后**长期 FAIL**
     · 2026-10-28 本会话撞第三次：现场表已 14 键（+`estate_*` 三站）、`d1` 已 4 项
   ⇒ 判据：**「基线清单」⛔ 不能写成「精确总数」**。

本器做什么（**保守版**：只查「能追溯」的，⛔ 不猜）：
   ① 扫探针里的 `len(<变量>) == <N>`（N>0）；
   ② 若该变量的赋值行是**直接指向实装容器**（如 `MEMORY_SCENARIOS`／`INVESTIGATION_SITES`），
      就算出实装真实条目数与 N 比对：
        · 实装 > N  ⇒ ⚠️ **钉死嫌疑**（实装已扩张，断言未跟）
        · 实装 < N  ⇒ ❌ **真回归**（实装被删条目）
        · 相等     ⇒ ✅
   ③ 追溯不到 ⇒ 记「不可追溯」并**跳过**（⛔ 不拿 guesses 判红 —— 这类多为探针本地计算结果
      `_c0`／`_cbk_specs`，其 N 是「本次构造的固定结构」，本就该精确相等）。

🔴 退出码语义（判据 35pe/35pd）：
     rc=0 ＝ 无「实装 < 断言」的真回归，且无钉死嫌疑
     rc=1 ＝ 有**真回归**（实装比断言少）—— 这才该拦
     rc=2 ＝ 扫描面为空（探针 0 ／ 一条都追溯不到 ⇒ 不可信；判据 35ny）

⛔ **「钉死嫌疑」只 WARN 不判红**：实装扩张本身是合法的（本轮 `estate_*` 三站就是），
   判红会让每次加内容都变成门禁红灯 —— 那是把「功能开发」当「bug」。真该红的是**条目被删**。

⚠️ 其他口径：
   · `len(X) == 0` ⇒ **不算**（语义多为「无坏项」，与总数无关），单列统计。
   · `>=` / `>` ⇒ **安全形态**（本器倡导的写法），不查。
   · `_N_COUNT` 之类若值是常量也支持（读同文件里的 `define`）。

⛔ 只读：不写盘、不改任何文件。`--game` 仅用于阳性对照。
"""
import argparse
import glob
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")

RE_LEN_EQ = re.compile(r"len\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)\s*==\s*(\d+)")

# 变量赋值 → 直接取实装容器的形态（只认这几种，⛔ 不做表达式求值）
# 只认「直接取实装容器」的两种形态（⛔ 不做表达式求值）：
#   ① `_scn = getattr(store, "MEMORY_SCENARIOS", None)`  —— 第三参数可为 None/任意
#   ② `_sites = INVESTIGATION_SITES` / `store.INVESTIGATION_SITES`
RE_ASSIGN_CONTAINER = (
    r"^\s*{var}\s*=\s*"
    r"(?:getattr\(\s*store\s*,\s*\"([A-Z][A-Z0-9_]+)\"\s*,[^)]*\)"
    r"|(?:store\.)?([A-Z][A-Z0-9_]+)\s*)$"
)


def strip_comments(text):
    out = []
    for line in text.split("\n"):
        quote = None
        cut = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "#":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


def count_container(impl_blob, name):
    """数实装里 `NAME = { … }` 的**顶层键**数（4 空格缩进 + `"key": `）。

    返回 (n 或 None, 说明)。⛔ 只认 dict 形态；list 形态另判。
    """
    # ⚠️ Ren'Py 有三种顶层赋值形态：`define X = {`／`default X = {`／`X = {`（init python 内）
    m = re.search(r"^\s*(?:define|default)\s+%s\s*=\s*\{" % re.escape(name), impl_blob, re.M)
    if not m:
        m = re.search(r"^\s*%s\s*=\s*\{" % re.escape(name), impl_blob, re.M)
    if m:
        i = impl_blob.find("{", m.start())
        # 取配对花括号
        depth = 0
        for j in range(i, len(impl_blob)):
            if impl_blob[j] == "{":
                depth += 1
            elif impl_blob[j] == "}":
                depth -= 1
                if depth == 0:
                    seg = impl_blob[i:j + 1]
                    break
        else:
            return None, "花括号未闭合"
        # 顶层键：比外层多一级缩进的 `"key": {`
        base = re.match(r"^([ \t]*)", impl_blob[m.start():]).group(1)  # ⛔ 用 [ \t] 不用 \s：\s 含 \n 会跨行吞空白
        keys = re.findall(r"(?m)^%s    \"([A-Za-z0-9_]+)\":\s*\{" % re.escape(base), seg)
        return len(keys), "dict 顶层键"
    m2 = re.search(r"^\s*(?:define|default)\s+%s\s*=\s*\[" % re.escape(name), impl_blob, re.M)
    if not m2:
        m2 = re.search(r"^\s*%s\s*=\s*\[" % re.escape(name), impl_blob, re.M)
    if m2:
        i = impl_blob.find("[", m2.start())
        depth = 0
        for j in range(i, len(impl_blob)):
            if impl_blob[j] == "[":
                depth += 1
            elif impl_blob[j] == "]":
                depth -= 1
                if depth == 0:
                    seg = impl_blob[i:j + 1]
                    break
        else:
            return None, "方括号未闭合"
        base = re.match(r"^([ \t]*)", impl_blob[m2.start():]).group(1)
        items = re.findall(r"(?m)^%s    [\"{(\[]" % re.escape(base), seg)
        return len(items), "list 顶层项"
    return None, "实装无该容器定义"


def main():
    ap = argparse.ArgumentParser(description="探针「钉死总数」检查")
    ap.add_argument("--game", default=DEFAULT_GAME)
    ap.add_argument("--max-print", type=int, default=40)
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    print("=" * 78)
    print("check_probe_hardcoded_count —— 探针「钉死总数」× 实装实际条目数")
    print("=" * 78)
    print("扫描面: %s" % game)

    if not os.path.isdir(game):
        print("\n❌ 目录不存在 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    allrpy = glob.glob(os.path.join(game, "**", "*.rpy"), recursive=True)
    probes = [f for f in allrpy
              if os.path.basename(f).startswith("_")
              and ("probe" in os.path.basename(f).lower() or "_shot" in os.path.basename(f).lower())]
    impl = [f for f in allrpy if f not in probes]
    if not probes:
        print("\n❌ 找不到探针文件 ⇒ 扫描面为空，不可信")
        print("=" * 78)
        return 2

    impl_blob = "\n".join(strip_comments(io.open(f, encoding="utf-8", errors="replace").read())
                          for f in impl)
    print("探针 %d ｜ 实装 %d" % (len(probes), len(impl)))

    regress = []      # 实装 < 断言 ⇒ 真回归（判红）
    suspect = []      # 实装 > 断言 ⇒ 钉死嫌疑（WARN）
    ok = []           # 相等
    untrace = []      # 追溯不到（跳过）
    zero = 0          # == 0
    ge = 0            # >= / >

    for f in sorted(probes):
        try:
            clean = strip_comments(io.open(f, encoding="utf-8", errors="replace").read())
        except OSError:
            continue
        base = os.path.basename(f)
        lines = clean.split("\n")
        for i, line in enumerate(lines):
            if re.search(r"len\([^)]*\)\s*(>=|>)\s*\d+", line):
                ge += 1
            m = RE_LEN_EQ.search(line)
            if not m:
                continue
            var, n = m.group(1), int(m.group(2))
            if n == 0:
                zero += 1
                continue
            # 往上找赋值
            cont = None
            for k in range(i - 1, max(-1, i - 60), -1):
                am = re.match(r"^\s*%s\s*=\s*(.+)$" % re.escape(var), lines[k])
                if am:
                    rx = re.compile(RE_ASSIGN_CONTAINER.format(var=re.escape(var)))
                    mm = rx.match(lines[k])
                    if mm:
                        cont = mm.group(1) or mm.group(2)
                    break
            if not cont:
                untrace.append("%s:%d len(%s)==%d" % (base, i + 1, var, n))
                continue
            actual, why = count_container(impl_blob, cont)
            if actual is None:
                untrace.append("%s:%d len(%s)==%d（容器 %s：%s）" % (base, i + 1, var, n, cont, why))
                continue
            rec = (base, i + 1, var, n, actual, cont)
            if actual > n:
                suspect.append(rec)
            elif actual < n:
                regress.append(rec)
            else:
                ok.append(rec)

    print("\n① 统计")
    print("   len(…) == N（N>0）可追溯 %d ｜ 相等 %d · 钉死嫌疑 %d · **真回归 %d**"
          % (len(ok) + len(suspect) + len(regress), len(ok), len(suspect), len(regress)))
    print("   不可追溯（跳过，多为本地计算结果）%d ｜ ==0（非总数语义）%d ｜ >=/> 安全形态 %d"
          % (len(untrace), zero, ge))

    if ok:
        print("\n② 相等（✅）")
        for b, ln, v, n, a, c in ok[:10]:
            print("   ✅ %s:%d len(%s)==%d ＝ 实装 %s %d 项" % (b, ln, v, n, c, a))

    if suspect:
        print("\n③ 钉死嫌疑（⚠️ WARN · 实装已扩张、断言未跟）：%d" % len(suspect))
        for b, ln, v, n, a, c in suspect[: args.max_print]:
            print("   ⚠️ %s:%d len(%s)==%d，但实装 %s 已 **%d** 项（多 %d）"
                  % (b, ln, v, n, c, a, a - n))
        print("\n   ⇒ 改法：把 `len(X) == N` 改为")
        print("      ① `基线集 ⊆ set(X)` —— 基线被删才是真回归")
        print("      ② `len(X) >= N` —— 新增属合法扩张")
        print("     ⛔ 别把 N 往上调（下次扩张又红，这坑已复发三次）")

    if regress:
        print("\n④ ❌ 真回归（实装比断言**少**，可能条目被删）：%d" % len(regress))
        for b, ln, v, n, a, c in regress[: args.max_print]:
            print("   ❌ %s:%d len(%s)==%d，但实装 %s 只有 **%d** 项（少 %d）"
                  % (b, ln, v, n, c, a, n - a))

    if untrace:
        print("\n⑤ 不可追溯（⛔ 不猜；如需核请人工看）：%d" % len(untrace))
        for u in untrace[:8]:
            print("   · %s" % u)
        if len(untrace) > 8:
            print("   … 其余 %d 条略" % (len(untrace) - 8))

    print("\n" + "=" * 78)
    if regress:
        print("OVERALL: FAIL  （真回归 %d 条 · 钉死嫌疑 %d 条 WARN）" % (len(regress), len(suspect)))
        print("=" * 78)
        return 1
    # 🔴 2026-10-28 修（对照抓出）：原判「一条都追溯不到 ⇒ rc=2」过严。
    #   实证：探针只写安全形态（`len(X) >= N`）或只写 `==0`（非总数语义）时，
    #   **本就无需追溯** ⇒ 判「不可信」是误伤。
    #   正解：只有在**确有 `== N` 待追的断言**却一条都追不到时，才算扫描面失效。
    n_eq_positive = sum(1 for _f in probes for _l in strip_comments(
        io.open(_f, encoding="utf-8", errors="replace").read()).split("\n")
        if RE_LEN_EQ.search(_l) and RE_LEN_EQ.search(_l).group(2) != "0")
    n_traced = len(ok) + len(suspect) + len(regress)

    # 🔴 2026-10-28 修（本器自己的"达标悖论"）：原判「有 ==N 却一条追不到 ⇒ rc=2 不可信」。
    #   但 2026-10-28 把 7 处**总量类**改成 `>=N` 后，剩下能追溯的 ==N 变成 **0 条**
    #   ⇒ 本器把自己该管的都改完了，反而判自己失效。这是判据错，不是扫描面坏。
    #
    #   正解：区分两种"零可追溯"——
    #     ① 剩下那些 ==N **本来就不可追溯**（本地计算结果）⇒ 正常，PASS；
    #     ② 存在**看起来可追溯却失败**的（容器名找得到但数不出）⇒ 才是扫描面坏了。
    #   ⇒ 判据改为：只有「容器定义存在但条目数解析为 None」≥1 时才算不可信。
    # ⚠️ 只有「已解析出容器名、却数不出条目数」才算扫描面坏。
    #    判据看 `count_container` 返回的说明：`实装无该容器定义` / `花括号未闭合` / `方括号未闭合`
    #    ⇒ 前一种说明「该名不是实装容器」（正常，属本地变量），后两种才是真解析失败。
    traced_but_broken = sum(1 for u in untrace
                            if ("花括号未闭合" in u) or ("方括号未闭合" in u))
    if n_eq_positive and n_traced == 0 and traced_but_broken == 0:
        print("OVERALL: PASS  （无 `==N` 可追溯项 —— 总量类已全部改为 `>=N`，"
              "剩 %d 条为本地计算结果，⛔ 本就无需追溯）" % n_eq_positive)
        print("   ⭐ 这是**健康状态**：`>=N` 形态不会因实装扩张而红。")
        print("=" * 78)
        return 0
    if n_eq_positive and n_traced == 0 and traced_but_broken:
        print("OVERALL: CHECK  ⛔ 有 %d 条「容器找得到但数不出条目」 ⇒ 扫描面可能坏了（判据 35ny）"
              % traced_but_broken)
        print("=" * 78)
        return 2
    print("OVERALL: PASS  （可追溯 %d · 相等 %d · 钉死嫌疑 %d WARN · 真回归 0 · 无需追溯 %d）"
          % (n_traced, len(ok), len(suspect), zero + ge))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
