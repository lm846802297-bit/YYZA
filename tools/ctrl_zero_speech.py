# -*- coding: utf-8 -*-
"""tools/ctrl_zero_speech.py —— check_zero_denominator 台词抽取面的阳性+阴性对照（判据 35u/35ny）。

⭐ 为什么必须有：2026-10-30 给 check_zero_denominator 补了「裸台词」抽取面（原自述
   「⛔ 未覆盖：裸台词」）。补完跑出来是 **0 处** —— 但「0 处」有两种可能：
   ① 玩家面真的干净；② 抽取面根本没接上（典型假绿，判据 35ny/35u）。
   只看到 0 就收工是**不可接受**的，必须用注入证明它有牙。

对照矩阵：
   ① p1  台词含「已解锁」            ⇒ 必须命中（有说话者）
   ② p2  旁白含「完成度」            ⇒ 必须命中（无说话者）
   ③ n1  「还剩最后一个假设。」      ⇒ 必须不命中（世界内语气，非系统腔）
   ④ n2  「三条线索，谁都没有说谎。」⇒ 必须不命中（角色在总结）
   ⑤ n5  _probe.rpy（_ 前缀）        ⇒ 必须不命中（探针不入库）
   ⑥ n3  cg_bench label 内           ⇒ 必须不命中（开发段）
   ⑦ n4  括号续行（Python 数据结构） ⇒ 必须不命中

🔴 退出码：0＝全部符合预期；1＝有对照不符。
"""
import importlib.util
import os
import shutil
import sys
import tempfile

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出（本文件含 ✅ 等符号）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

spec = importlib.util.spec_from_file_location("czd", "tools/check_zero_denominator.py")
czd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(czd)

TMP = tempfile.mkdtemp(prefix="_speech_ctrl_")
fails = []


def check(label, cond):
    print("  %-46s %s" % (label, "✅" if cond else "🔴"))
    if not cond:
        fails.append(label)


try:
    g = os.path.join(TMP, "game")
    os.makedirs(os.path.join(g, "script"), exist_ok=True)

    def w(rel, body):
        p = os.path.join(g, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(body)
        return p

    # ① 阳性：台词里出现系统腔
    w("script/p1.rpy", 'label a:\n    kazuki "已解锁 3 条"\n')
    # ② 阳性：旁白里出现系统腔（无说话者）
    w("script/p2.rpy", 'label b:\n    "（完成度 80%）"\n')
    # ③ 阴性：正常台词（含"还剩"，但不在窄表）
    w("script/n1.rpy", 'label c:\n    makkato "还剩最后一个假设。"\n')
    # ④ 阴性：正常台词（含中文数词）
    w("script/n2.rpy", 'label d:\n    "三条线索，谁都没有说谎。"\n')
    # ⑤ 阴性：探针文件（_ 前缀）
    w("script/_probe.rpy", 'label e:\n    kazuki "已解锁 3 条"\n')
    # ⑥ 阴性：dev-bench label
    w("script/n3.rpy", 'label cg_bench_gold:\n    "已完成度 100%"\n')
    # ⑦ 阴性：括号续行（Python 数据结构）
    w("script/n4.rpy", 'X = (\n    "已解锁 3 条"\n)\n')

    for rel in ["script/p1.rpy", "script/p2.rpy", "script/n1.rpy", "script/n2.rpy",
                "script/_probe.rpy", "script/n3.rpy", "script/n4.rpy"]:
        p = os.path.join(g, rel)
        lines = open(p, encoding="utf-8").read().split("\n")
        got = czd.scan_speech(rel, lines)
        print("%s → %s" % (rel, got if got else "无命中"))

    def hits(rel):
        p = os.path.join(g, rel)
        return czd.scan_speech(rel, open(p, encoding="utf-8").read().split("\n"))

    print()
    check("阳性：台词含系统腔 ⇒ 命中", len(hits("script/p1.rpy")) == 1)
    check("阳性：旁白含系统腔 ⇒ 命中", len(hits("script/p2.rpy")) == 1)
    check("阴性：'还剩最后一个假设' 不命中", len(hits("script/n1.rpy")) == 0)
    check("阴性：'三条线索' 不命中", len(hits("script/n2.rpy")) == 0)
    check("阴性：_probe 文件被排除", len(hits("script/_probe.rpy")) == 0)
    check("阴性：cg_bench label 被排除", len(hits("script/n3.rpy")) == 0)
    check("阴性：括号续行被排除", len(hits("script/n4.rpy")) == 0)
finally:
    cleanup_safe(TMP)

print("-" * 70)
if fails:
    print("RESULT: FAIL " + ", ".join(fails))
    raise SystemExit(1)
print("RESULT: PASS（7/7：2 阳性 + 5 阴性，抽取面确实在工作且有护栏）")
