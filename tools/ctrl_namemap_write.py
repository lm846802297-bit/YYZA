# -*- coding: utf-8 -*-
"""ctrl_namemap_write.py —— `check_namemap_write.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有：本器在真实仓库报「0 处写入」= 全绿。
   全绿的检查器最可疑 —— 必须证明它在**有写入时能红**，否则等于摆设。

对照矩阵（沙箱伪造 .rpy）：
   ① `clean`      只读查询（namemap.get / in namemap）      ⇒ rc=0（⛔ 不可误伤）
   ② `subscript`  `namemap["start"] = ...`（`_cbk` 原形态）  ⇒ rc=1
   ③ `alias`      `_nm = ...namemap` 再 `_nm["start"] = ...` ⇒ rc=1（★ 最易漏的形态）
   ④ `method`     `namemap.update(...)`                     ⇒ rc=1
   ④b `augassign` `namemap["start"] += 1`／`|= {...}`        ⇒ rc=1（正则历史漏族）
   ⑤ `gated`      写入但在 `if os.environ.get(...)` 块内     ⇒ rc=1 且标 `[已门控]`
   ⑥ `comment`    写入只出现在注释里                          ⇒ rc=0（⛔ 不可误伤）
   ⑦ `compare`    `namemap["x"] == y`（比较，非赋值）        ⇒ rc=0（⛔ 不可误伤）
   ⑧ `mixed`      有可解析 init 块 ＋ label 内 `$` 下标写入   ⇒ rc=1
                  （2026-11-06 补：钉「AST 覆盖块后不得整文件跳过其余行」）
   ⑨ `mixed_label_aug` 同上且为复合赋值                     ⇒ rc=1 且点名「复合赋值」

⛔ 只读：沙箱写在临时目录，跑完即弃。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符；2＝无法运行。
"""
import io
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECKER = os.path.join(REPO, "tools", "check_namemap_write.py")

CASES = {
    # ① 只读 —— 必须不报
    "clean": [
        'init python:',
        '    _ok = renpy.game.script.namemap.get("start") is not None',
        '    _ok2 = "start" in renpy.game.script.namemap',
    ],
    # ② 下标写入 —— `_cbk_probe` 原形态
    "subscript": [
        'init python:',
        '    renpy.game.script.namemap["start"] = renpy.game.script.namemap["_cbk_probe_label"]',
    ],
    # ③ 别名写入 —— 先取再改，最易漏
    "alias": [
        'init python:',
        '    _nm = renpy.game.script.namemap',
        '    _nm["start"] = _nm["_probe_label"]',
    ],
    # ④ 方法式写入
    "method": [
        'init python:',
        '    renpy.game.script.namemap.update({"start": None})',
    ],
    # ④b 复合赋值 —— 正则版**已知漏判**，AST 版必须抓到
    #   实证（2026-10-28）：正则 `namemap\[...\]\s*=(?!=)` 匹配不到 `+=`（`=` 前是 `+`）
    #   ⇒ 造 `namemap["start"] += 1` 的样本时，正则版报「写入 0 处」= **假绿**。
    "augassign": [
        'init python:',
        '    renpy.game.script.namemap["start"] += 1',
        '    renpy.game.script.namemap["a"] |= {"x": 1}',
    ],
    # ⑤ 写了但加了门控 —— 仍报，但标注 [已门控]
    "gated": [
        'init python:',
        '    import os',
        '    if os.environ.get("YYZA_DEMO") == "1":',
        '        renpy.game.script.namemap["start"] = renpy.game.script.namemap["_demo_label"]',
    ],
    # ⑥ 只出现在注释里 —— 必须不报
    "comment": [
        '# 原代码：renpy.game.script.namemap["start"] = renpy.game.script.namemap["_x"]',
        'init python:',
        '    _y = 1',
    ],
    # ⑦ 比较而非赋值 —— 必须不报
    "compare": [
        'init python:',
        '    _same = renpy.game.script.namemap["start"] == renpy.game.script.namemap["start"]',
    ],
    # ⑧ 混合文件：init 块**能解析**时 ⛔ 不得因此漏掉 label 内 `$` 写入
    #   2026-11-06 实证：旧实现 `if m_init and parsed_all: continue` 会整文件跳过正则 ⇒ 漏报
    "mixed": [
        'init python:',
        '    _ok = renpy.game.script.namemap.get("start") is not None',
        '',
        'label demo:',
        '    $ renpy.game.script.namemap["start"] = renpy.game.script.namemap["probe"]',
        '    return',
    ],
    # ⑨ 同上且为**复合赋值**：正则历史漏族（`\\s*=(?!=)` 匹配不到 `+=`）
    "mixed_label_aug": [
        'init python:',
        '    _ok = renpy.game.script.namemap.get("start")',
        '',
        'label demo:',
        '    $ renpy.game.script.namemap["start"] += 1',
        '    return',
    ],
}

EXPECT = [
    ("clean",     0, None),
    ("subscript", 1, "下标写入"),
    ("alias",     1, "别名写入"),
    ("method",    1, "方法写入"),
    ("augassign", 1, "复合赋值"),
    ("gated",     1, "[已门控]"),
    ("comment",   0, None),
    ("compare",   0, None),
    ("mixed",     1, "下标写入"),
    ("mixed_label_aug", 1, "复合赋值"),
]


def run(game_dir):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--game", game_dir],
                       capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def main():
    print("=" * 78)
    print("ctrl_namemap_write —— 阳性对照（判据 35u）")
    print("=" * 78)

    if not os.path.exists(CHECKER):
        print("❌ 主器不存在: %s" % CHECKER)
        return 2

    tmpdir = tempfile.mkdtemp(prefix="ctrl_nmw_")
    fails = []
    for name, want_rc, want_txt in EXPECT:
        d = os.path.join(tmpdir, name)
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, "demo.rpy"), "w", encoding="utf-8", newline="").write(
            "\n".join(CASES[name]) + "\n")
        rc, out = run(d)
        ok_rc = (rc == want_rc)
        ok_txt = True if want_txt is None else (want_txt in out)
        print("   %s %-10s rc=%d(期望 %d)  点名「%s」%s"
              % ("✅" if (ok_rc and ok_txt) else "❌", name, rc, want_rc,
                 want_txt or "—", "" if ok_txt else "  ⛔ 未命中"))
        if not (ok_rc and ok_txt):
            fails.append(name)
            for line in out.splitlines():
                if "❌" in line or "OVERALL" in line:
                    print("        ↳ %s" % line.strip()[:96])

    print("\n" + "=" * 78)
    total = len(EXPECT)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效"
              % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 符合：三种写入形态能红 · 只读/注释/比较不误伤 · 门控写入照报并标注）"
          % (total, total))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
