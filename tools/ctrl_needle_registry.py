# -*- coding: utf-8 -*-
"""阳性对照：滚动读数登记门禁 `check_needle_registry.py`（判据 35lu·补3）。

## 为什么这个对照必须自己造沙箱

被测门禁的判据是「**字符串常量**里有没有抄死的 `PASS=<数字>`」。
仓库里现在已经是 0 候选（6 处全部迁进 `NEEDLES`）——**恒绿就是最大的风险**
（判据 35jm：打勾不等于器有效）。⇒ 本对照不镜像真仓库，而是**临时目录自建四个样本**，
逐个验证「该报的报、该放的放」。

## 五层断言

    层1 纯函数（`scan_source`）6 例：字面量▶报／`PASS=%d`▶不报／docstring▶不报／
        注释行▶不报（注释不是字符串）／裸 `FAIL=0`▶不报（35jg 收窄口径）／语法错▶None
    层2 点名豁免（`classify` + `ALLOW`）2 例：登记过▶进 allowed／没登记▶进 candidates
    层3 登记表自我排除 1 例：`tools/ctrl_gate_common.py` 里的读数不算候选（它是唯一的家）
    层4 端到端 `--selftest`：rc=0 且输出含 `SELFTEST PASS`
    层5 真机 `--json`：键齐／射程 ≥ 下限／rc 与候选数一致（现网应 0 候选 ⇒ rc=0）

⛔ 层5 的「0 候选」是**结论**不是**前提**：层1–3 已独立证明本器会报。
"""
import json
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import check_needle_registry as CNR  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_needle_registry.py"
PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("   ✅ %s" % name)
    else:
        FAIL += 1
        print("   🔴 %s%s" % (name, (" ｜ " + extra) if extra else ""))


def _run(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, os.path.join(HERE, GATE)] + list(args),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=os.path.dirname(HERE), timeout=180)


SRC = '''# -*- coding: utf-8 -*-
"""docstring 里 PASS=999 不算候选。"""
A = "汇总: PASS=86 FAIL=0"
B = "汇总: PASS=%d FAIL=0"
C = "PASS=%s" % 3
D = "⑤ 还原后复跑（须回到 FAIL=0）"
# 注释里 PASS=86 FAIL=0 也不算
E = needle("estate_map.summary")
'''


def layer1():
    print("\n── 层1 纯函数 scan_source（6 例）──")
    hits = CNR.scan_source("tools/ctrl_x.py", SRC)
    lines = [h[0] for h in hits]
    ck("字面量 PASS=86 ⇒ 报（L3）", lines == [3], "实际行号 %r" % (lines,))
    ck("PASS=%d / PASS=%s 不报", all(h[1].find("%") < 0 for h in hits))
    ck("docstring 里的 PASS=999 不报", all("999" not in h[1] for h in hits))
    ck("裸 FAIL=0 的提示语不报（35jg 收窄）",
       all("须回到 FAIL=0" not in h[1] for h in hits))
    ck("注释行不算（注释不是字符串常量）", len(hits) == 1)
    ck("语法错 ⇒ None（⛔ 不静默当干净）",
       CNR.scan_source("tools/ctrl_bad.py", "def f(:\n") is None)


def layer2():
    print("\n── 层2 点名豁免 classify（2 例）──")
    saved = dict(CNR.ALLOW)
    try:
        CNR.ALLOW.clear()
        c, a = CNR.classify("tools/ctrl_x.py", [(4, "汇总: PASS=86 FAIL=0")])
        ck("未登记 ⇒ 进 candidates", len(c) == 1 and not a)
        CNR.ALLOW[("tools/ctrl_x.py", "汇总: PASS=86 FAIL=0")] = "夹具条数恒定（沙箱语料不变）"
        c2, a2 = CNR.classify("tools/ctrl_x.py", [(4, "汇总: PASS=86 FAIL=0")])
        ck("点名登记 ⇒ 进 allowed 且带理由",
           not c2 and len(a2) == 1 and "夹具" in a2[0][2])
    finally:
        CNR.ALLOW.clear()
        CNR.ALLOW.update(saved)


def layer3():
    print("\n── 层3 登记表自我排除（1 例）──")
    d = tempfile.mkdtemp(prefix="needlectr_")
    try:
        os.makedirs(os.path.join(d, "tools"))
        # 登记表文件里**本来就该有**读数 ⇒ 若被算候选，本器会自家红
        reg = os.path.join(d, "tools", "ctrl_gate_common.py")
        open(reg, "w", encoding="utf-8").write(
            'NEEDLES = {"k": ("check_x.py", "汇总: PASS=9 FAIL=0")}\n')
        other = os.path.join(d, "tools", "ctrl_y.py")
        open(other, "w", encoding="utf-8").write('BAD = "汇总: PASS=7 FAIL=0"\n')
        cands, _allowed, files, problems = CNR.check(root=d)
        ck("登记表文件被跳过（不算候选）",
           files == 1 and all(not c[0].endswith("ctrl_gate_common.py") for c in cands))
        ck("同目录另一份 ctrl 的读数仍被报",
           len(cands) == 1 and cands[0][0].endswith("ctrl_y.py"))
        ck("无解析失败", not problems)
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(d, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(d))


def layer4():
    print("\n── 层4 端到端 --selftest ──")
    r = _run("--selftest")
    ck("--selftest rc=0", r.returncode == 0, "rc=%d" % r.returncode)
    ck("输出含 SELFTEST PASS", "SELFTEST PASS" in r.stdout)
    ck("输出含阳性点名", "✅ 抓到" in r.stdout)


def layer5():
    print("\n── 层5 真机 --json（5 例）──")
    r = _run("--json")
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:
        ck("--json 可解析", False, repr(e))
        return
    ck("键齐（files/candidates/allowed/problems/rc）",
       set(d) == {"files", "candidates", "allowed", "problems", "rc"})
    ck("射程 ≥ 下限 %d（%d 个 ctrl）" % (CNR.MIN_FILES, d.get("files", 0)),
       d.get("files", 0) >= CNR.MIN_FILES)
    ck("rc 与候选数一致", d["rc"] == (1 if (d["candidates"] or d["problems"]) else 0))
    ck("现网真机 rc=0（0 候选）", r.returncode == 0 and not d["candidates"],
       "候选 %d 项" % len(d["candidates"]))
    ck("无解析失败", not d["problems"])


def main():
    print("=" * 92)
    print("阳性对照：%s（判据 35lu·补3）" % GATE)
    print("=" * 92)
    layer1()
    layer2()
    layer3()
    layer4()
    layer5()
    print("\n" + "=" * 92)
    print("对照结果：PASS %d ｜ FAIL %d" % (PASS, FAIL))
    if FAIL == 0:
        print("✅ 对照通过（层1 纯函数 6 项 ＋ 层2 豁免 2 项 ＋ 层3 自我排除 3 项 ＋ "
              "层4 端到端 3 项 ＋ 层5 真机 5 项）")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
