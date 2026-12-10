# -*- coding: utf-8 -*-
"""文件26一键验收：连锁清算矩阵（W 系列 · 方向链 7×12）生成物漂移、
运行时四常量结构、关键常量正则校验与矩阵定义文档锚点。

验收对象：
  数据层  YYZA/game/data/w_series.rpy（由 tools/gen_w_series.py 生成）
  定义层  脚本/真相圣经/有翼之暗_连锁清算矩阵_文件26_20260930.md
上游契约：gen_w_series.py 模块头 + w_series.rpy 第 9-16 行「验收锚点」。
"""
from pathlib import Path
import re
import subprocess
import sys

# 🔴 2026-10-13 补编码护栏（判据 35hk）：本文件 L234 曾 print `↔`（U+2194）而 **无护栏**，
#    在 GBK 管道下（run_checks.py / check_gate_controls.py 抓子进程时不设 PYTHONIOENCODING）
#    会 UnicodeEncodeError 自崩。由 tools/check_encoding_guard.py 抓获（登记前跑出 1 违例）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "YYZA/game/data/w_series.rpy"
MATRIX_DOC = ROOT / "脚本/真相圣经/有翼之暗_连锁清算矩阵_文件26_20260930.md"

# Windows 控制台默认 GBK：本脚本输出含 ⊂/≤/⚠ 等符号，强制 UTF-8 且不因
# 无法编码的字符崩溃（与 verify_file25.py 的 subprocess(errors="replace") 同策略）。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

FAIL = []


def run(label, args):
    """子进程级验收（与 verify_file25.py 同格式）。"""
    print("\n== {} ==".format(label))
    p = subprocess.run(args, cwd=ROOT, encoding="utf-8", errors="replace")
    if p.returncode:
        print("FAIL: {} (exit {})".format(label, p.returncode))
        return False
    print("PASS: {}".format(label))
    return True


def ok(label, cond, detail=""):
    state = "PASS" if cond else "FAIL"
    print("{}: {}{}".format(state, label, ("  [{}]".format(detail)) if detail else ""))
    if not cond:
        FAIL.append(label)
    return bool(cond)


def constants_block(text):
    """截取 w_series.rpy 「生成常量区」正文（去掉注释行与空行）。"""
    start = text.find("生成常量区（gen_w_series.py")
    end = text.find("生成常量区结束")
    if start < 0 or end < 0 or end <= start:
        return None
    body = text[text.find("\n", start) + 1:end]
    return [ln for ln in body.split("\n") if ln.strip() and not ln.lstrip().startswith("#")]


def regex_checks():
    """正则校验关键常量：（1）生成块与生成器逐字符一致；（2）语义锚点。"""
    text = RUNTIME.read_text(encoding="utf-8")

    # ── (1) 常量区 ↔ gen_w_series.rpy_blocks() 逐行一致性（防手改漂移）──
    if not ok("常量区定位（生成常量区 / 生成常量区结束 标记）",
              constants_block(text) is not None):
        return
    body = constants_block(text)
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import gen_w_series
    except Exception as exc:  # pragma: no cover - 报告导入失败而非崩溃
        ok("导入 tools/gen_w_series.py", False, repr(exc))
        return

    for name, block in gen_w_series.rpy_blocks().items():
        want = [ln for ln in block.rstrip("\n").split("\n")
                if ln.strip() and not ln.lstrip().startswith("#")]
        pat = re.compile(r"^    " + re.escape(name) + r"\s*=")
        pos = None
        for i, ln in enumerate(body):
            if pat.match(ln):
                pos = i
                break
        if pos is None:
            ok("常量 {} 定义行存在".format(name), False)
            continue
        got = body[pos:pos + len(want)]
        ok("常量块 {} 与生成器逐行一致（{} 行）".format(name, len(want)),
           got == want,
           "drift" if got != want else "match")

    # ── (2) 语义锚点（键名 / 取值 / 续行格式）──
    anchors = [
        ("W1_CHAIN 定义", r"^    W1_CHAIN = \["),
        ("W2_SEGMENTS 定义", r"^    W2_SEGMENTS = \["),
        ("W3_PROFILE 定义", r"^    W3_PROFILE = \{"),
        ("W4_CONVERGENCE 定义", r"^    W4_CONVERGENCE = \{"),
        ("W3_PROFILE.status = 'warn'", r"'status': 'warn'"),
        ("W4.no_omnipotent_solver = True", r"'no_omnipotent_solver': True"),
        ("W4 首尾交集含日纱位", r"'U1∩U7\(ok\)': \['日纱位'\]"),
        ("W1 首环 killer 畝傍", r"'killer': '畝傍'"),
        ("W1 末环 unit U-7", r"'unit': 'U-7'"),
        ("P7-b 可证伪断言注释", r"证伪链上任一环"),
    ]
    for label, pattern in anchors:
        ok("正则锚点 {}".format(label), re.search(pattern, text, re.M) is not None)


def matrix_struct_checks():
    """W1/W2/W3/W4 四常量结构验收（取自运行时，非文档臆测）。"""
    if str(ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(ROOT / "tools"))
    try:
        import gen_w_series
        runtime = gen_w_series.extract_runtime()
    except Exception as exc:
        ok("解析运行时四常量", False, repr(exc))
        return

    # ── W1 连锁清算链：7 环 · U-1→U-7 · 首环 killer=畝傍 · 末环 unit=U-7 ──
    chain = runtime.get("W1_CHAIN") or []
    ok("W1_CHAIN 为 7 环", len(chain) == 7, "len=%d" % len(chain))
    units = [r.get("unit") for r in chain]
    ok("W1_CHAIN 单元序 = U-1…U-7",
       units == ["U-%d" % i for i in range(1, 8)], "units=%s" % units)
    ok("W1_CHAIN 首环 killer=畝傍",
       bool(chain) and chain[0].get("killer") == "畝傍",
       "killer=%r" % (chain[0].get("killer") if chain else None))
    ok("W1_CHAIN 末环 unit=U-7",
       bool(chain) and chain[-1].get("unit") == "U-7")
    days = [r.get("day") for r in chain]
    ok("W1_CHAIN day 单调不降（方向链时间序）",
       all(isinstance(d, int) for d in days)
       and all(days[i] <= days[i + 1] for i in range(len(days) - 1)),
       "days=%s" % days)
    ok("W1_CHAIN 每环含 unit/day/killer/label/evidence",
       all({"unit", "day", "killer", "label", "evidence"} <= set(r) for r in chain))
    ok("W1_CHAIN evidence 均为 list（不编造行号的环为 []）",
       all(isinstance(r.get("evidence"), list) for r in chain))

    # ── W2 分段接力：3 段 ──
    # 🔴 2026-10-10 修：原硬编码 `["设计","执行","补终"]` —— 与**设计文档**不符。
    #   依据：`脚本/真相圣经/有翼之暗_连锁清算矩阵_文件26_20260930.md`
    #     L173 「(U-7, 1香月) ⚠终 | U-7 补位方案待核；P10 装置假说不作为当前已确认实现」
    #     L286 「P10 装置总括（待核手法假说）——不作为当前清算结构或正式实现证据」
    #     L306 「结论：W2 的已确认部分是多侍摩设→香月继；U-7 的补位不再由 P10 装置假说承担」
    #   ⇒ 第三段名为「补终（待核）」、evidence 为空（P10 不实装）**才是设计意图**。
    #   ⛔ 旧期望值会让「生成器已对齐设计」被误判为 FAIL。
    segs = runtime.get("W2_SEGMENTS") or []
    ok("W2_SEGMENTS 为 3 段", len(segs) == 3, "len=%d" % len(segs))
    _want = ["设计", "执行", "补终（待核）"]
    ok("W2_SEGMENTS 段名 = 设计/执行/补终（待核）",
       [s.get("segment") for s in segs] == _want,
       "segments=%s" % [s.get("segment") for s in segs])
    ok("W2_SEGMENTS 每段含 segment/who/covers/evidence/note",
       all({"segment", "who", "covers", "evidence", "note"} <= set(s) for s in segs))
    ok("W2_SEGMENTS covers 均属 U-1…U-7",
       all(set(s.get("covers") or []) <= {"U-%d" % i for i in range(1, 8)} for s in segs))

    # ── W3 双核并新型：status == warn ──
    w3 = runtime.get("W3_PROFILE") or {}
    ok("W3_PROFILE.status == 'warn'", w3.get("status") == "warn",
       "status=%r" % w3.get("status"))
    ok("W3_PROFILE.name == 双核并新型", w3.get("name") == "双核并新型")

    # ── W4 终局收敛律：no_omnipotent_solver=True · 含日纱位 ──
    w4 = runtime.get("W4_CONVERGENCE") or {}
    ok("W4_CONVERGENCE.no_omnipotent_solver is True",
       w4.get("no_omnipotent_solver") is True)
    flat = repr(w4)
    ok("W4_CONVERGENCE 含「日纱位」", "日纱位" in flat)
    ok("W4 首尾交集 U1∩U7(ok) = ['日纱位']",
       (w4.get("first_last") or {}).get("U1∩U7(ok)") == ["日纱位"],
       "got=%r" % (w4.get("first_last") or {}).get("U1∩U7(ok)"))
    ok("W4 all7(ok) 为空（无全能解的结构性证据）",
       (w4.get("first_last") or {}).get("all7(ok)") == [])
    ok("W4 single_ok_by_unit 覆盖 U-1…U-7",
       set((w4.get("single_ok_by_unit") or {})) == {"U-%d" % i for i in range(1, 8)})

    # ── 生成器源码与运行时一致性（同一真值源，非重复断言）──
    src = gen_w_series.constants()
    ok("运行时四常量 == gen_w_series.constants()",
       src == {k: runtime.get(k) for k in src},
       "names=%s" % "、".join(src))


def doc_checks():
    """矩阵定义文档锚点（7×12 · 四结构 · 关键结论）。"""
    if not MATRIX_DOC.exists():
        ok("矩阵定义文档存在", False, str(MATRIX_DOC))
        return
    doc = MATRIX_DOC.read_text(encoding="utf-8")
    anchors = [
        ("标题含「文件 26」", r"文件 26"),
        ("方向链 7×12", r"7×12"),
        ("行 = 分析单元 U-1 ～ U-7", r"U-1 ～ U-7"),
        ("列 = 12 个角色", r"12 个角色"),
        ("U-7 三终局收束", r"三终局"),
        ("W1 骨架 4✅", r"骨架"),
        ("21.3「没有全能解」", r"没有全能解"),
        ("U-7 黑洞发现", r"黑洞"),
    ]
    for label, pattern in anchors:
        ok("文档锚点 {}".format(label), re.search(pattern, doc) is not None)


def main():
    print("FILE26 验收：连锁清算矩阵（W 系列 · 方向链 7×12）")
    checks = [
        ("W系列常量漂移", [sys.executable, "tools/gen_w_series.py", "--check"]),
    ]
    passed = all(run(label, args) for label, args in checks)

    print("\n== W1～W4 结构验收（运行时）==")
    matrix_struct_checks()

    print("\n== 关键常量正则校验（RPY ↔ 生成器）==")
    regex_checks()

    print("\n== 矩阵定义文档锚点（文件26 Markdown）==")
    doc_checks()

    ok_all = passed and not FAIL
    if FAIL:
        print("\n未通过项：")
        for name in FAIL:
            print("  - {}".format(name))
    print("\nFILE26 VERIFY: {}".format("PASS" if ok_all else "FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
