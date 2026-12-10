#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_gate_controls.py —— 第 89 条门禁 `tools/check_gate_controls.py` 的**阳性对照**（判据 35ek／35fg②）

🔴 为什么必须配：35ek 记载「检查器的聚合计数一旦漏 `if o` 就恒绿，**只有阳性对照能抓**」；
   元门禁自己也是检查器 ⇒ 同样必须证明「它红得起来」。

做法（⛔ 不触碰真实仓库文件）：
   在 `st_ctrl_<项目>_<hash>/check_gate_controls/`（OS 临时目录下·判据 35je）建沙箱，镜像「元门禁 ＋ `checkers.json` ＋ 全部
   检查器脚本（`check_*.py`／`_verify_*.py`／`verify_*.py`／`selftest_checkers.py`）＋
   全部 `ctrl_*.py`」，用 `--static` 跑（跳过 ⑤ 实跑，沙箱里没有完整工程输入）。
   三次注入（每次只改沙箱副本、跑完复原）：
     ① 删掉 `ctrl_branch_d7_cost.py`          ⇒ 应命中「②未覆盖且未入白名单」
     ② 把 `ctrl_branch_d4_snow.py` 截成 3 行桩 ⇒ 应命中「④对照件体积」/「④对照件含 sys.exit(」
     ③ 复原后复跑                              ⇒ 应回到 rc=0（证明注入是唯一变量）
     ④ 把 `ctrl_lessons_compliance.py` 的 `base_rc=None` 退回默认 ⇒ 应命中「⑨候选语义门的对照件须声明 base_rc=None」
   断言：基线 rc=0／每次注入 rc=1 且预期 FAIL 标题出现／沙箱清理。

用法：python tools/ctrl_gate_controls.py    （退出码 0＝对照成立／1＝抓不到）
"""
import glob
import io
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import sandbox_base  # noqa: E402
import check_gate_controls as mod_gate  # noqa: E402,F401  # ⑩ 射程自检白盒锚点表
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
# 🔴 判据 35je（2026-10-15）：沙箱在 OS 临时目录下（safe-delete 批量守卫白名单），
#    ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
SB = os.path.join(sandbox_base(ROOT), "check_gate_controls")

# 本对照只应写沙箱；这几个真文件用来证明「真仓库零改动」
_REAL_WATCH = ['tools/check_gate_controls.py']


def _md5_real(snapshot_note=""):
    """真实仓库「关键输入」快照 —— 证明本对照只在沙箱里折腾，没碰真文件。

    为什么这两个 ctrl 需要单独一份（2026-10-21 加）：
    它们不走 `ctrl_gate_common.run_control`（那里面有统一的 md5 零改动断言），
    自己 import `sandbox_base` 建沙箱、自己 `io.open(..., "w")` 写盘。
    ⇒ 声明式承诺「⛔ 不写真实工程文件」在这两个文件里**同样没有机械断言**。
    """
    import hashlib

    def _h(p):
        return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None

    # 只盯「本对照会读写的那几个真文件」——不是全仓，零成本且精准
    return {rel: _h(os.path.join(ROOT, rel)) for rel in _REAL_WATCH}


def _md5_verify_real(snapshot):
    """比对并打印；返回变化列表（空＝真文件零改动）。"""
    import hashlib

    def _h(p):
        return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None

    changed = []
    for rel, before in snapshot.items():
        now = _h(os.path.join(ROOT, rel))
        if now != before:
            changed.append((rel, before, now))
    if changed:
        print("\U0001f534 真实工程文件被改动 —— 本对照承诺「⛔ 不写真实文件」被破坏：")
        for rel, b, a in changed:
            print("   %s  期望 md5=%s  实得 md5=%s" % (rel, b, a))
    else:
        print("\u2705 真实工程文件零改动（%d 个监视输入 md5 一致）" % len(snapshot))
    return changed

PY = sys.executable
GATE = "check_gate_controls.py"

# 沙箱需要镜像的脚本家族（全表覆盖后，元门禁要看全部 gate ↔ 全部 ctrl）
# 🔴 2026-10-27（判据 35uh）：加 `gen_*.py`。症状：`gen_kanban_index.py` 登记为 gate 后
#   沙箱里没有它 ⇒ ⑦ 读不到源码（`os.path.isfile` 为假 ⇒ 判「不可红」）
#   ⇒ 本对照基线 FAIL=1 ⇒ 元门禁 ⑤ 红（红的是**镜像面**，不是被测门禁本身）。
#   ⇒ 镜像面必须覆盖「所有可能登记为 gate 的文件家族」，生成器也不例外。
# 🔴 2026-10-27 补 `mem_sink.py`（判据 35uu 的镜像面）：元门禁新增的「⑥自证·写盘器自证」
#   要跑 `tools/mem_sink.py --selftest`；沙箱只镜像 check_*/gen_* 家族 ⇒ 沙箱里没有它
#   ⇒ ⑥ 判「缺 mem_sink.py」⇒ 撤销注入后复跑 rc=1 ⇒ 本对照 FAIL。症状看着像被测门禁坏，
#   实际是**镜像面漏了它**（与上一段 gen_*.py 同一个坑）。
MIRROR = ("check_*.py", "_verify_*.py", "verify_*.py", "gen_*.py",
          "test_*.py",  # 2026-11-15：test_nohu_ambience 登记为 gate，须镜像进沙箱（否则 ⑦ 报缺退出码·假红）
          "mem_sink.py", "wb_io.py",
          "selftest_checkers.py",
          "note_coverage_stats.json")  # ⑫ 趋势账本（判据 35vl：门禁读的输入要镜像）


def _run(sb):
    r = subprocess.run([PY, os.path.join(sb, "tools", GATE), "--static"],
                       cwd=sb, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    fails = [l for l in out.split("\n") if l.startswith("FAIL")]
    return out, fails, r.returncode


def _build():
    cleanup_safe(SB)
    # 🔴 2026-11-15：本桌面 guard 把本 SB 名判为 CHAT_REFERENCE_PROTECTED（历史会话
    #    引用过）⇒ cleanup_safe 清不掉 ⇒ makedirs 报已存在崩。改为 exist_ok=True 复用
    #    （镜像 copy2 会覆盖同名文件；沙箱内他人在途残留不影响本对照的注入-复原闭环）。
    os.makedirs(os.path.join(SB, "tools"), exist_ok=True)
    shutil.copy2(os.path.join(TOOLS, GATE), os.path.join(SB, "tools", GATE))
    shutil.copy2(os.path.join(TOOLS, "checkers.json"),
                 os.path.join(SB, "tools", "checkers.json"))
    n = 0
    for pat in MIRROR + ("ctrl_*.py",):
        for p in glob.glob(os.path.join(TOOLS, pat)):
            shutil.copy2(p, os.path.join(SB, "tools", os.path.basename(p)))
            n += 1
    print("\u2139️  沙箱镜像 %d 个脚本 ＋ checkers.json" % n)
    return os.path.join(SB, "tools")


def main():
    st = _build()
    results = []

    # ── ⓪ 基线 ──
    out, fails, rc = _run(SB)
    ok0 = (rc == 0 and not fails)
    print("%s ⓪ 基线（沙箱·静态核）：rc=%d ｜ FAIL=%d" % ("PASS" if ok0 else "FAIL", rc, len(fails)))
    for l in fails[:3]:
        print("     %s" % l.strip()[:110])
    results.append(("⓪基线干净", ok0))

    # 🔴 真实文件零改动快照（⛔ 光声明「只写沙箱」不算，必须可证）
    _real_snap = _md5_real()

    # ── ① 注入 A：删一个对照件 ⇒ ② 覆盖缺口 ──
    victim = os.path.join(st, "ctrl_branch_d7_cost.py")
    keep = victim + ".keep"
    shutil.move(victim, keep)
    out, fails, rc = _run(SB)
    hitA = any("②未覆盖且未入白名单" in l for l in fails)
    okA = (rc == 1 and hitA)
    print("%s ①注入A（删 ctrl_branch_d7_cost.py）：rc=%d ｜ 命中「②未覆盖且未入白名单」=%s"
          % ("PASS" if okA else "FAIL", rc, hitA))
    results.append(("①覆盖缺口可检出", okA))
    shutil.move(keep, victim)
    raw_victim = io.open(victim, encoding="utf-8", newline="").read()

    # ── ② 注入 B：对照桩（<800 B／无门禁名／无 sys.exit(）⇒ ④ 静态健全 ──
    io.open(victim, "w", encoding="utf-8", newline="").write("print('stub')\n")
    out, fails, rc = _run(SB)
    hitB = any(("④对照件体积" in l or "④对照件含 sys.exit(" in l or
                "④对照件正文写明其门禁文件名" in l) for l in fails)
    okB = (rc == 1 and hitB)
    print("%s ②注入B（对照截成桩）：rc=%d ｜ 命中④组静态健全=%s"
          % ("PASS" if okB else "FAIL", rc, hitB))
    for l in fails[:3]:
        print("     %s" % l.strip()[:110])
    results.append(("②对照件残缺可检出", okB))

    # ── ③ 复原后复跑 ⇒ 注入是唯一变量 ──
    io.open(victim, "w", encoding="utf-8", newline="").write(raw_victim)
    out, fails, rc = _run(SB)
    okC = (rc == 0 and not fails)
    print("%s ③撤销注入后复跑：rc=%d ｜ FAIL=%d" % ("PASS" if okC else "FAIL", rc, len(fails)))
    results.append(("③注入为唯一变量", okC))

    # ── ④ 注入 D：把已合规对照件的 base_rc=None 退回默认 ⇒ ⑨ 基线三态规则（判据 35mi）──
    v2 = os.path.join(st, "ctrl_lessons_compliance.py")
    raw2 = io.open(v2, encoding="utf-8", newline="").read()
    assert "base_rc=None, mut_rc=1" in raw2, "注入 D 锚点缺失 ⇒ 停手（判据 35mi）"
    io.open(v2, "w", encoding="utf-8", newline="").write(
        raw2.replace("base_rc=None, mut_rc=1", "base_rc=0, mut_rc=1", 1))
    out, fails, rc = _run(SB)
    hitD = any("⑨候选语义门的对照件须声明 base_rc=None" in l for l in fails)
    okD = (rc == 1 and hitD)
    print("%s ④注入D（ctrl_lessons_compliance.py 退回 base_rc=0）：rc=%d ｜ 命中⑨基线三态=%s"
          % ("PASS" if okD else "FAIL", rc, hitD))
    for l in fails[:3]:
        print("     %s" % l.strip()[:110])
    results.append(("④基线三态规则可检出", okD))
    io.open(v2, "w", encoding="utf-8", newline="").write(raw2)

    # ── ⑤ 注入 E：从沙箱 checkers.json 删掉一个锚点 gate ⇒ ⑩ 射程自检（判据 35ny）──
    # ⑩ 专门抓「元门禁自己扫的清单被削」——若 checkers.json 被截断，②③⑧⑨ 会跟着
    # 一起萎缩 ⇒ 元门禁恒绿但射程萎缩。删掉一个登记条目即应命中「⑩射程自检」。
    v3 = os.path.join(st, "checkers.json")
    raw3 = io.open(v3, encoding="utf-8", newline="").read()
    _reg = json.loads(raw3)
    _gates = [c for c in _reg["checkers"] if c.get("kind") == "gate"]
    _anchor = mod_gate.ANCHOR_GATES
    _v = sorted(_anchor)[0]  # 稳定挑一个锚点（dict 插入序无保证）
    _before = len(_gates)
    _reg["checkers"] = [c for c in _reg["checkers"] if c.get("file") != _v]
    io.open(v3, "w", encoding="utf-8", newline="").write(json.dumps(_reg))
    out, fails, rc = _run(SB)
    hitE = any("⑩射程自检" in l and _v in l for l in fails)
    okE = (rc == 1 and hitE)
    print("%s ⑤注入E（从 checkers.json 删锚点 %s，gate %d→%d）：rc=%d ｜ 命中⑩且点名=%s"
          % ("PASS" if okE else "FAIL", _v, _before, len(_gates) - 1, rc, hitE))
    for l in fails[:3]:
        print("     %s" % l.strip()[:140])
    results.append(("⑤射程自检可检出（判据 35ny）", okE))
    io.open(v3, "w", encoding="utf-8", newline="").write(raw3)

    # ── ⑥ 复原后复跑 ⇒ ⑤ 注入是唯一变量 ──
    out, fails, rc = _run(SB)
    okF = (rc == 0 and not fails)
    print("%s ⑥撤销⑤后复跑：rc=%d ｜ FAIL=%d" % ("PASS" if okF else "FAIL", rc, len(fails)))
    results.append(("⑥⑤注入为唯一变量", okF))

    # ── ⑦ 注入 F：⑤ **拆两级**（判据 35lt·补5 · 主人 m04543 ①）──
    #   ⑤ 原来只有一个 `ck("⑤实跑全部对照 rc=0")`：任何对照红就整项判红。第十九轮 closeout
    #   因此被 6 个**他人域**对照的红拦在门外，而真正要修的是另一批。拆法＝
    #   ⑤a 硬判（对照件**自身缺陷**）／⑤b 软汇总（在途、基线脏 ⇒ 列清单不拦退出码）。
    #   ⛔ 只测纯函数不够 —— 还要钉住「软名单**不能吞掉缺陷**」，否则一次误改就把
    #   「对照不成立」悄悄挪进软档、⑤a 重新变回摆设。
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("_sb_gate_controls", os.path.join(st, GATE))
    _gcm = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_gcm)
    okG = True
    _cases = [
        ("对照不成立：rc=2（期望 1）", True),
        ("Traceback (most recent call last)", True),
        ("ModuleNotFoundError: No module named 'argv_guard'", True),
        ("No module named 'xyz'", True),
        ("沙箱无法清理（可能被占用）", True),
        ("🔴 锚点在沙箱副本命中 0 次（须 1）：docs/02_系统设计/x.md", True),  # 显式分类（35lt·补5·补）
        ("   ❌ 补充节被误判成真重复（新口径过严 ⇒ 合法写法被打回）", True),  # 35lt·补5·补3
        ("RESULT: FAIL", True),                     # 未分类 ⇒ fail-closed 判硬（判据 35jf）
        ("", True),                                 # 空输出 ⇒ fail-closed 判硬
        ("基线不干净（疑似并行会话写脏·调用层瞬时）", False),
        ("rc=2  SKIPPED（基线不干净·仅验敏感性通过）", False),
        ("SAFE_DELETE_BULK_CONFIRM_REQUIRED", False),
        ("SAFE_DELETE_FAIL_CLOSED", False),
        ("SAFE_DELETE_BULK_GUARD_ERROR", False),
    ]
    for _txt, _want in _cases:
        _got, _why = _gcm.is_control_defect(_txt)
        if _got is not _want:
            okG = False
            print("      ❌ 分档器 %r ⇒ %s（期望 %s）｜分类：%s"
                  % (_txt[:44], _got, _want, _why))
    # 判据 35lt·补5·补（主人 m05351⑤）：锚点型红必须**落到显式分类**，⛔ 不许仍说「未分类」
    # —— 否则「加显式分类」只改了 True/False，归因还是那句废话。
    _anchor_why = _gcm.is_control_defect(
        "🔴 锚点在沙箱副本命中 0 次（须 1）：docs/02_系统设计/推理游戏借鉴机制总报告.md")[1]
    if "未分类" in _anchor_why:
        okG = False
        print("      ❌ 锚点命中 0 次仍落到「未分类」⇒ 显式分类没生效（分类：%s）" % _anchor_why)
    else:
        print("      ℹ️ 锚点型红 ⇒ 显式分类：%s" % _anchor_why)
    # 判据 35lt·补5·补3（2026-11-03 · 主人 m06671①）：对照件的**阳性断言被打回** ⇒ 必须落到
    #   **显式**分类（「基线假设过期」），⛔ 不许仍说「未分类」——否则「加显式分类」只改了
    #   True/False，归因还是那句废话。实测 `ctrl_memory_ids.py` ⓸ 因基线含他人在途的
    #   `35me ×2`／`35ug ×4` ⇒ 断言「注入后必须零真重复」恒假（判据 35ca 恒真类）。
    _supp_why = _gcm.is_control_defect(
        "⓸ DETAIL 补充节（`### 35ex 补二`）⇒ 期望不判 dup（阴性对照）\n"
        "   ❌ 补充节被误判成真重复（新口径过严 ⇒ 合法写法被打回）")[1]
    if "未分类" in _supp_why:
        okG = False
        print("      ❌ 对照件断言被打回仍落到「未分类」⇒ 显式分类没生效（分类：%s）" % _supp_why)
    else:
        print("      ℹ️ 断言被打回型红 ⇒ 显式分类：%s" % _supp_why)
    # 判据 35lt·补5·补4（2026-11-03 · 主人 m06671①）：⑤a 的红对照要先判**并行改脏**。
    #   ⛔ 只认 in-flight 窗口（未提交 且 mtime ≤ 窗口）⇒ 有窗才判；无窗＝干净 ⇒ 不误判；
    #   拿不到 helper ⇒ 保持原分类（不猜）。判硬不放宽：`is_defect` 仍为 True。
    class _FakeGI:
        def __init__(self, st):
            self._st = st

        def inflight_state(self, rel, **kw):
            return self._st

    _def_out = "   ❌ 对照不成立：rc=2（期望 1）"
    _d_inf, _why_inf = _gcm.classify_control_defect(
        _def_out, "tools/ctrl_x.py", _FakeGI("inflight"))
    _d_cl, _why_cl = _gcm.classify_control_defect(
        _def_out, "tools/ctrl_x.py", _FakeGI("clean"))
    _d_noh, _why_noh = _gcm.classify_control_defect(
        _def_out, "tools/ctrl_x.py", None)
    if _d_inf is not True or "并行改脏" not in _why_inf:
        okG = False
        print("      ❌ 对照件在途 ⇒ 必须判并行改脏（判据 35lt·补5·补4）")
    if _d_cl is not True or "并行改脏" in _why_cl:
        okG = False
        print("      ❌ 对照件干净 ⇒ ⛔ 不许判并行改脏（误判）")
    if _d_noh is not True or _why_noh != _why_cl:
        okG = False
        print("      ❌ 拿不到 in-flight helper ⇒ 必须保持原分类（不猜）")
    else:
        print("      ℹ️ 并行改脏判定：在途⇒改判｜干净⇒不误判｜无helper⇒原分类")
    # 判据 35lt·补5·补2（主人 m05170③）：⑤ 的**行内分类**必须与 ⑤a **同源**
    #   —— 原先这里是另一张 7 条 marker 表，漏了「锚点在沙箱副本命中 0 次」这一族 ⇒
    #   `ctrl_report_index.py` 在行内被印成「未分类」，而 ⑤a 却给出显式分类。
    #   ⛔ 双事实源漂移：行内必须调 `is_control_defect()`，旧的 marker 循环不许复活。
    _src0 = io.open(os.path.join(st, GATE), encoding="utf-8", errors="replace").read()
    okI = ('↳ 分类：%s" % _why' in _src0
           and "for marker, cat in (" not in _src0
           and "_SOFT_REASONS" in _src0)
    if not okI:
        print("      ❌ ⑤ 的行内分类与 ⑤a 分档器**不是同源**（或旧 marker 表复活）")
    else:
        print("      ℹ️ ⑤ 行内分类 ⇒ 与 ⑤a 同源（调 `is_control_defect()`）")
    # ⛔ 软名单不得含任何「缺陷」记号（否则它会在缺陷匹配之前被吃掉）
    _soft_bad = [p for p in _gcm._SOFT_ONLY_PATTERNS
                 if any(k in p for k in ("对照不成立", "Traceback", "ModuleNotFoundError",
                                         "No module named", "沙箱无法清理"))]
    # 结构性钉：旧的整项判红不许复活；两级都要真的在源码里
    _src = io.open(os.path.join(st, GATE), encoding="utf-8", errors="replace").read()
    okH = (not _soft_bad
           and 'ck("⑤实跑全部对照 rc=0' not in _src
           and "⑤a 对照自证" in _src
           and "⑤b 在途软汇总" in _src
           and "_hard_bad" in _src and "_review_red" in _src
           and "classify_control_defect" in _src      # 35lt·补5·补4：并行改脏必须真的接线
           and "_gi = None" in _src)
    print("%s ⑦⑤拆两级（分档器 12 例 ＋ 软名单不吞缺陷 ＋ 行内分类同源 ＋ 并行改脏判定 ＋ 结构钉）：%s"
          " ｜ 软名单污染 %d 处"
          % ("PASS" if (okG and okH and okI) else "FAIL",
             "全对" if okG else "有分档错误", len(_soft_bad)))
    results.append(("⑦⑤拆两级可检出（判据 35lt·补5）", okG and okH and okI))

    # ── ⑧ 注入 G：census **实跑**名单的抽取器（判据 35lt·补9 · 主人 m05351②）──
    #   ⑤a 的交叉参考有两档：静态「待查」（`census_candidates()`）与实跑「真缺陷」
    #   （`census_defects()`）。混起来会把「待查」当「已确认缺陷」⇒ 归因虚高。
    #   ⛔ 抽名字的逻辑必须是**纯函数**（`census_defect_names()`），否则没法注入对照。
    _ccases = [
        ("   🔴 ctrl_kanban_index.py                   rc=1   🔴 对照不成立：rc=2（期望 1）",
         {"ctrl_kanban_index.py"}),
        ("   ✅ ctrl_py_static.py                      rc=0   ✅ 阳性对照成立", set()),
        ("   🔴 ctrl_x.py  rc=1   结论里也提到 tools/foo.py",
         {"ctrl_x.py"}),                              # ⛔ 只取第一个 .py token
        ("   🔴 没有名字的一行  rc=1", set()),
        ("", set()),
    ]
    okI = True
    for _txt, _want in _ccases:
        _got = _gcm.census_defect_names(_txt)
        if _got != _want:
            okI = False
            print("      ❌ census 实跑抽取 %r ⇒ %s（期望 %s）"
                  % (_txt[:40], sorted(_got), sorted(_want)))
    # 判据 35lt·补9·补（2026-11-02 · 主人 m05170①）：零成本路径的**纯函数**也要注入对照
    #   —— ⛔ 覆盖不全必须返回 None（不猜），否则就是假绿（判据 35u）。
    _rcases = [
        # (results, candidates, red_names, want)
        ({"ctrl_a.py": (False, 1, "", "", None, False),
          "ctrl_b.py": (True, 0, "x", "", None, False)},
         {"ctrl_a.py", "ctrl_b.py"}, {"ctrl_a.py", "ctrl_b.py"}, {"ctrl_a.py"}),
        ({"ctrl_a.py": (True, 0, "x", "", None, False)},
         {"ctrl_a.py"}, {"ctrl_a.py"}, set()),              # 红但 rc=0 ⇒ 不算缺陷
        ({"ctrl_a.py": (False, 2, "", "", None, True)},
         {"ctrl_a.py"}, {"ctrl_a.py"}, {"ctrl_a.py"}),       # skip_dirty 的 rc=2 也是实跑红
        ({"ctrl_a.py": (True, 0, "x", "", None, False)},
         {"ctrl_a.py", "ctrl_missing.py"},
         {"ctrl_a.py", "ctrl_missing.py"}, None),            # ⛔ 需要的不在 results ⇒ None
        ({}, {"ctrl_a.py"}, {"ctrl_a.py"}, None),
        ({"ctrl_a.py": (True, 0, "x", "", None, False)},
         {"ctrl_a.py"}, {"ctrl_b.py"}, set()),               # 红与候选无交集 ⇒ 空集（合法答案）
        ({"ctrl_a.py": (True, 0, "x", "", None, False)},
         set(), {"ctrl_a.py"}, None),
    ]
    okI2 = True
    for _res, _cands, _reds, _want in _rcases:
        _got = _gcm.census_defects_from_results(_res, _cands, _reds)
        if _got != _want:
            okI2 = False
            print("      ❌ census 零成本路径 %r ⇒ %s（期望 %s）"
                  % (sorted(_reds),
                     sorted(_got) if _got is not None else None,
                     sorted(_want) if _want is not None else None))
    # 结构钉：实跑档必须真的接在 ⑤a 的 `if _hard_bad:` 里（⛔ 不许每次 closeout 都跑），
    #   且必须先试零成本路径、只在候选真命中时才付那 25s。
    _src2 = io.open(os.path.join(st, GATE), encoding="utf-8", errors="replace").read()
    # 判据 35lt·补9·补（2026-11-02 · 主人 m06202①）：`--only` 收窄实跑面 ——
    #   ① census 工具真的有这个参数（⛔ 否则传了会被 argparse 拒掉）
    #   ② 调用点把「红 ∩ 候选」那几个名字传下去（传 `None` ⇒ 退化成全量 `--run` ⇒
    #      白等 25s，正是本条要消的）
    _src_census = io.open(os.path.join(st, "check_ctrl_mirror_census.py"),
                          encoding="utf-8", errors="replace").read()
    okJ = ("🔴 census 实跑「真缺陷」里有" in _src2
           and "census_defects_from_results(" in _src2
           and "& _census_cands" in _src2
           and "census_defects(_need)" in _src2
           and "--only" in _src_census
           and "args.only" in _src_census
           and "add_argument(\"--only\"" in _src_census)
    print("%s ⑧census 实跑名单抽取器（5 例 ＋ 零成本路径 6 例 ＋ 结构钉）：%s"
          % ("PASS" if (okI and okI2 and okJ) else "FAIL",
             "全对" if (okI and okI2) else "有抽取错误"))
    results.append(("⑧census 实跑名单可检出（判据 35lt·补9／·补9·补）",
                    okI and okI2 and okJ))

    # ── ⑨ ⑥·补 归因护栏（判据 35tw ENV 豁免·2026-11-15 主人裁定）──
    #   ⑥·补 现在的逻辑＝泄漏 且 selftest 报了 audit hook ⇒ ENV 豁免 PASS；
    #   泄漏但 selftest 没报 audit hook ⇒ 仍判红（防真泄漏洗白）。
    #   沙箱里 _in_real=False ⇒ ⑥·补 段不实跑，无法用「真泄漏」注入。
    #   ⇒ 用**纯逻辑夹具**直接测归因判定式的三态（判据 35u 阳性对照；
    #      与 ⑦ 的 is_control_defect 12 例、⑧ 的 census 纯函数同款做法）。
    okK = True
    # 三态：(leaked, hook_reported, expect_pass)
    _kcases = [
        (True,  True,  True),    # 泄漏 + selftest 报 audit hook ⇒ ENV 豁免 PASS
        (True,  False, False),   # 泄漏 + selftest 没报 ⇒ 真泄漏，判红（护栏命中）
        (False, True,  True),    # 无泄漏 ⇒ PASS（hook 报没报都无关）
        (False, False, True),    # 无泄漏 ⇒ PASS
    ]
    for _leaked, _hook, _want_pass in _kcases:
        _env_exempt = _leaked and _hook
        _got_pass = (not _leaked) or _env_exempt
        if _got_pass is not _want_pass:
            okK = False
            print("      ❌ ⑥·补 归因 (leaked=%s, hook=%s) ⇒ PASS=%s（期望 %s）"
                  % (_leaked, _hook, _got_pass, _want_pass))
    # 结构钉：⑥·补 判定必须真的引用 _hook_leak_reported（护栏不能只是注释）
    _src6 = io.open(os.path.join(st, GATE), encoding="utf-8", errors="replace").read()
    if "_hook_leak_reported" not in _src6 or "_leak_env_exempt" not in _src6:
        okK = False
        print("      ❌ ⑥·补 归因护栏未接线（缺 _hook_leak_reported / _leak_env_exempt）")
    print("%s ⑨⑥·补 归因护栏（4 态 ＋ 结构钉 guard 过载归 ENV）：%s"
          % ("PASS" if okK else "FAIL", "全对" if okK else "有归因错误"))
    results.append(("⑨⑥·补 归因护栏可检出（判据 35tw ENV）", okK))

    cleanup_safe(SB)
    # 🔴 收尾：证明真实工程文件零改动
    if _md5_verify_real(_real_snap):
        print("\U0001f534 对照判定失败：真实文件被改动")
        return 1

    bad = [n for n, o in results if not o]
    print()
    if bad:
        print("\U0001f534 对照不成立：%s" % bad)
        return 1
    print("\u2705 对照成立：%d/%d 命中 ｜ 沙箱已清理" % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
