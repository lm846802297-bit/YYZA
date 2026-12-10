#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_persistent_only_add.py —— persistent 只增集合/容器字段的合并注册完备性。

为什么是真 bug（判据 36cd 家族 · 2026-11-14 persistent 合并批实证）：
  Ren'Py 多来源合并（换机 / 云同步 / 双设备）默认对每个字段「取 _changed 时间戳更晚者的
  **整值**」。对「只增不减」的集合/容器字段，这意味着同步后**较旧来源里已解锁的记录会被
  整值覆盖掉**——玩家面表现为「我在 A 机解锁的 CG / 结局 / 证伪 flag，换到 B 机后少了」。
  `renpy.register_persistent(field, func)` 让 func 取并集即可止住丢失；但**只有显式注册过的
  字段**才走 func，漏注册的照走默认覆盖。

四类只增写入形态（⛔ 四类必须一起扫，否则会「自报 100% 却留缺口」）：
  批2 之所以漏掉 `unlocked_cg`／`locked_features`，正因其扫描只覆盖 set/list 形态（`.add`
  /`.append`），漏了 dict `[key] = True` 形态——那两个字段正因此逃过。
    W1 `persistent.F += ...`                ⇒ 计数器（int）     → 应注册「取 max」
    W2 `persistent.F.add(...)`              ⇒ 集合（set）       → 应注册「并集」
    W3 `persistent.F.append(...)`           ⇒ 列表（list）      → 应注册「并集」
    W4 `persistent.F[key] = True`           ⇒ 字典（dict）      → 应注册「深合并」

判定：
  · W2/W3/W4（只增**容器**，丢记录即玩家面损失）未注册 ⇒ **MISSING_REG（违规，rc=1 点名）**
  · W1（计数器）未注册 ⇒ MISSING_COUNTER（提示，计入 rc=1 但标注「计数器」）
  · 一个字段被多形态写 ⇒ 取并集形态，只要任一容器形态未注册即违规

扫描面非空性（判据 35ny：读成 0 时恒绿最危险）：
  · 找不到 `variables.rpy` 或其中 0 个 register_persistent 注册 ⇒ rc=2「扫描面为空 · 不可信」
  · 全仓扫到 0 个只增写入 ⇒ rc=2（本仓至少有 W4 的 unlocked_cg 等，不可能为 0）

退出码：0=全注册且扫描面非空 / 1=有未注册的只增字段 / 2=扫描面为空（不可信）
"""
import io
import os
import re
import sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game"),
)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 编码护栏（判据 check_encoding_guard 核 B）：本器 print 含 ❌/⚠️/✅ 非 GBK 字符，
# GBK 管道下会 UnicodeEncodeError 自崩 ⇒ 模块级 reconfigure 成 UTF-8。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ── 只增写入四类（在剥注释后的代码行上匹配）──
RE_COUNTER = re.compile(r'persistent\.([a-z_][a-z0-9_]*)\s*\+=')
RE_SETADD = re.compile(r'persistent\.([a-z_][a-z0-9_]*)\s*\.\s*add\s*\(')
RE_APPEND = re.compile(r'persistent\.([a-z_][a-z0-9_]*)\s*\.\s*append\s*\(')
RE_DICTSET = re.compile(r'persistent\.([a-z_][a-z0-9_]*)\s*\[[^\]]+\]\s*=\s*True\b')
# getattr 形态计数器（flags.rpy:120 那种自增写法也算 W1）
RE_GETATTR_COUNTER = re.compile(
    r'persistent\.([a-z_][a-z0-9_]*)\s*=\s*\(?\s*getattr\s*\(\s*persistent\s*,\s*"\1"[^)]*\)[^+]*\+'
)


def strip_comment(line):
    """剥掉行注释；三引号块按简单状态机处理由调用方保证（本器逐行，注释以 # 起算）。"""
    s = line
    if s.lstrip().startswith("#"):
        return ""
    return s.split("#")[0]


def collect_registered(var_text):
    """从 variables.rpy 抽所有 register_persistent 注册的字段名。
    注册面 = `for _fld in (...)` 循环块内的字符串字面量 + 直接 register_persistent("name", ...) 调用。
    只收这些；⛔ 别把文件里所有字符串键都算已注册（会把真违规洗成已注册，判据 35ny）。"""
    reg = set()
    # 形态一：for _fld in ( "a", "b", ... ):
    for blk in re.findall(r"for\s+_fld\s+in\s*\((.*?)\)\s*:", var_text, re.S):
        reg |= set(re.findall(r'"([a-z_][a-z0-9_]*)"', blk))
    # 形态二：register_persistent("name", func)
    reg |= set(re.findall(r'register_persistent\s*\(\s*"([a-z_][a-z0-9_]*)"', var_text))
    # 形态三：register_persistent(_fld, func)（循环体里的变量调用，非新字段）
    return reg


def main():
    # ── 1) 找 variables.rpy 并取注册面 ──
    var_path = None
    for dp, dn, fns in os.walk(ROOT):
        if var_path:
            break
        for fn in fns:
            if fn == "variables.rpy":
                var_path = os.path.join(dp, fn)
                break
    if not var_path:
        print("❌ 扫描面为空：找不到 variables.rpy ⇒ 不可信（rc=2）")
        return 2
    try:
        var_text = io.open(var_path, encoding="utf-8", errors="replace").read()
    except Exception as e:
        print("❌ 扫描面为空：variables.rpy 读失败 %s（rc=2）" % e)
        return 2
    registered = collect_registered(var_text)
    if not registered:
        print("❌ 扫描面为空：variables.rpy 中抽到 0 个 register_persistent 注册字段 ⇒ 不可信（rc=2）")
        return 2

    # ── 2) 全仓扫四类只增写入（跳 .bak / probe / cache）──
    #   writes[field] = set(形态标记)；locs[field] = [(形态, rel, 行号)]
    writes = {}
    locs = {}
    scanned_files = 0
    for dp, dn, fns in os.walk(ROOT):
        # 跳过缓存与探针目录
        dn[:] = [d for d in dn if d not in ("cache", "__pycache__")]
        for fn in fns:
            if not fn.endswith(".rpy"):
                continue
            if ".bak" in fn or "_probe" in fn:
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            try:
                lines = io.open(p, encoding="utf-8", errors="replace").read().splitlines()
            except Exception:
                continue
            scanned_files += 1
            for idx, raw in enumerate(lines, 1):
                code = strip_comment(raw)
                if not code:
                    continue
                for m in RE_COUNTER.finditer(code):
                    f = m.group(1)
                    writes.setdefault(f, set()).add("counter")
                    locs.setdefault(f, []).append(("counter", rel, idx))
                for m in RE_GETATTR_COUNTER.finditer(code):
                    f = m.group(1)
                    writes.setdefault(f, set()).add("counter")
                    locs.setdefault(f, []).append(("counter", rel, idx))
                for m in RE_SETADD.finditer(code):
                    f = m.group(1)
                    writes.setdefault(f, set()).add("set")
                    locs.setdefault(f, []).append(("set.add", rel, idx))
                for m in RE_APPEND.finditer(code):
                    f = m.group(1)
                    writes.setdefault(f, set()).add("list")
                    locs.setdefault(f, []).append(("list.append", rel, idx))
                for m in RE_DICTSET.finditer(code):
                    f = m.group(1)
                    writes.setdefault(f, set()).add("dict")
                    locs.setdefault(f, []).append(("dict[key]=True", rel, idx))

    # 扫描面非空断言（35ny）：不可能一个只增写入都没有
    if not writes:
        print("❌ 扫描面为空：全仓 %d 个 .rpy 里抽到 0 个只增写入 ⇒ 不可信（rc=2）" % scanned_files)
        return 2

    # ── 3) 对账：只增容器未注册 = 违规；计数器未注册 = 提示 ──
    missing_container = []   # (field, 形态, 首个命中点)
    missing_counter = []     # (field, 首个命中点)
    for f in sorted(writes):
        if f in registered:
            continue
        forms = writes[f]
        first = locs[f][0]
        if forms & {"set", "list", "dict"}:
            missing_container.append((f, "/".join(sorted(forms)), first))
        else:
            missing_counter.append((f, first))

    # ── 4) 报告 ──
    total_writes = len(writes)
    print("persistent 只增写入字段 %d 个（已注册 %d 个）" % (total_writes, len(registered)))
    if missing_container:
        print("❌ MISSING_REG（只增容器未注册合并，同步会丢记录）%d 个：" % len(missing_container))
        for f, forms, (kind, rel, ln) in missing_container:
            print("   · %s  形态[%s]  首见 %s:%d（%s）" % (f, forms, rel, ln, kind))
    if missing_counter:
        print("⚠️  MISSING_COUNTER（计数器未注册取 max，进度可能回退）%d 个：" % len(missing_counter))
        for f, (kind, rel, ln) in missing_counter:
            print("   · %s  首见 %s:%d（%s）" % (f, rel, ln, kind))
    if not missing_container and not missing_counter:
        print("✅ 全部只增写入字段均已注册合并（扫描面非空：%d 文件 / %d 字段）" % (scanned_files, total_writes))
        return 0
    if missing_container:
        return 1
    # 只有计数器未注册：也是缺口，但按提示级；为不掩盖，仍返回 1
    return 1


if __name__ == "__main__":
    sys.exit(main())