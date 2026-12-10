#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_bg_namemap_reality.py —— `check_bg_namemap_reality.py` 的**沙箱阳性对照**（判据 35dh④／35yr）

⭐ 立项理由：门禁 `check_bg_namemap_reality.py`（映射表↔实物对账）2026-10-29 新增，
   按「每条门禁都要阳性对照」规则必须配一个可重跑的对照，否则 `check_gate_controls.py`
   的 ②/③ 会长期红灯、⑤ 跑不出证据。

⛔ 不写真实工程文件：全部动作在 `tempfile.mkdtemp()` 的**最小假工程**里做（门禁支持 `--root`），
   真实仓库只被读一次（复制门禁脚本本体）。假工程含 51 个 .rpy 以满足射程自检 MIN_RPY=50。

六例（A–F，每例都必须证明「该红时红、修好后绿、射程塌陷判红、豁免不吞真红」）：
    A 基线：表 1 张、图在位 ⇒ rc=0（证明不恒红）
    B R1：表 2 张，第 2 张两处都无 ⇒ rc=1 且点名
    C R2：第 2 张只在库存、且剧本 scene 引用 ⇒ rc=1 且点名
    D 修好：把库存图搬进游戏目录 ⇒ rc=0 且退化为「盘有表无」，证明修好即转绿
    E 射程塌陷：删掉库存目录 ⇒ rc=2（35pd：不知道 ≠ 没问题）
    F 豁免不吞真红：把 R1 的名字写进豁免表 ⇒ rc=0（豁免生效），
      但**再让剧本引用它以外的另一张缺口** ⇒ 仍 rc=1（豁免没有把器变成恒绿）

用法：python tools/ctrl_bg_namemap_reality.py
退出码：0＝6/6 成立 ｜ 1＝有例不成立 ｜ 3＝环境不满足
"""

import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "check_bg_namemap_reality.py")
if not os.path.isfile(GATE):
    print("ENV: 找不到被检门禁 %s" % GATE)
    sys.exit(3)

MAP_HEAD = "编号,ASCII 文件名,空间,时段,天气,分组/状态,内容描述,源文件,落盘\n"


def _mkroot(tmp):
    """最小假工程：游戏目录 1 张在位图 + 库存 1 张 + 51 个 .rpy。"""
    r = os.path.join(tmp, "proj")
    bg = os.path.join(r, "YYZA", "game", "images", "bg")
    st = os.path.join(r, "美术", "有翼之暗_BG", "库存未上屏_20261021")
    sc = os.path.join(r, "YYZA", "game", "script")
    ab = os.path.join(r, "design", "art-bible")
    for d in (bg, st, sc, ab):
        os.makedirs(d, exist_ok=True)
    open(os.path.join(bg, "bg_ok_one.jpg"), "wb").write(b"\xff\xd8\xff")
    open(os.path.join(st, "bg_stock_two.jpg"), "wb").write(b"\xff\xd8\xff")
    # 满射程：51 个 .rpy（1 个含引用，其余空壳）
    open(os.path.join(sc, "a_main.rpy"), "w", encoding="utf-8").write(
        "label start:\n    scene bg_ok_one\n    return\n")
    for i in range(50):
        open(os.path.join(sc, "z%02d.rpy" % i), "w", encoding="utf-8").write("# filler\n")
    return r, bg, st, ab, sc


def _writemap(ab, names):
    p = os.path.join(ab, "bg_命名映射表_v4.csv")
    body = MAP_HEAD
    for i, n in enumerate(names):
        body += "%02d,%s,测试空间,夜,,常态,测试用,%s.jpg,1 KB\n" % (i + 1, n, n)
    io.open(p, "w", encoding="utf-8", newline="").write(body)
    return p


def _run(gate_root, allow=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    p = subprocess.run([sys.executable, GATE, "--root", gate_root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, p.stdout + p.stderr


def _writeallow(gate_root, names):
    """把豁免表写进假工程的 tools/ 位置？—— 门禁读的是**脚本旁的** tools/，
    因此对照里改用「复制门禁到临时 tools/」策略见 run()。"""
    return None


def run():
    tmp = tempfile.mkdtemp(prefix="_ctrl_namemap_")
    fails = []

    def chk(no, name, cond, detail=""):
        print(("  ✅ %s %s" if cond else "  🔴 %s %s") % (no, name) + ("  " + detail if detail else ""))
        if not cond:
            fails.append(no + " " + name)

    try:
        root, bg, st, ab, sc = _mkroot(tmp)
        # 把门禁与本文件复制进假工程的 tools/，使 ALLOWLIST 解析落到假工程
        faketools = os.path.join(root, "tools")
        os.makedirs(faketools, exist_ok=True)
        shutil.copyfile(GATE, os.path.join(faketools, "check_bg_namemap_reality.py"))
        gate = os.path.join(faketools, "check_bg_namemap_reality.py")
        # 🔴 假工程里必须同时给**豁免表**：门禁读脚本旁 tools/ 下的表，
        #   缺表 ⇒ rc=2「射程自检失败」（那是正确行为，但会让 A–E 全假红）。
        #   ⛔ 这不是放宽判据，是补齐沙箱的射程前提。
        io.open(os.path.join(faketools, "bg_namemap_allowlist.json"), "w",
                encoding="utf-8", newline="").write('{"entries": []}')

        def run_gate(extra=()):
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            p = subprocess.run([sys.executable, gate, "--root", root] + list(extra),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=env)
            return p.returncode, p.stdout + p.stderr

        # A 基线
        _writemap(ab, ["bg_ok_one"])
        rc, out = run_gate()
        chk("A", "基线（表1张·图在位）⇒ rc=0", rc == 0, "rc=%d" % rc)

        # B R1：第 2 张两处都无
        _writemap(ab, ["bg_ok_one", "bg_ghost_zzz"])
        rc, out = run_gate()
        chk("B", "R1 两处都无 ⇒ rc=1 且点名", rc == 1 and "bg_ghost_zzz" in out,
            "rc=%d" % rc)

        # C R2：只在库存 + 剧本引用
        _writemap(ab, ["bg_ok_one", "bg_stock_two"])
        rc, out = run_gate()
        chk("C", "不引用时：仅库存 ⇒ rc=0（R3 不算违规）", rc == 0,
            "rc=%d" % rc)
        open(os.path.join(sc, "a_main.rpy"), "w", encoding="utf-8").write(
            "label start:\n    scene bg_ok_one\n    scene bg_stock_two\n    return\n")
        rc, out = run_gate()
        chk("D", "R2 仅库存且剧本在用 ⇒ rc=1 且点名", rc == 1 and "bg_stock_two" in out,
            "rc=%d" % rc)

        # E 修好：库存图搬进游戏目录 ⇒ rc=0
        shutil.copyfile(os.path.join(st, "bg_stock_two.jpg"),
                        os.path.join(bg, "bg_stock_two.jpg"))
        rc, out = run_gate()
        chk("E", "修好（搬进游戏目录）⇒ rc=0（不恒红）", rc == 0, "rc=%d" % rc)

        # F 射程塌陷 ⇒ rc=2
        # 🔴 2026-10-29 修（判据 35xo）：原写法 `shutil.rmtree(root/美术, ignore_errors=True)`
        #    在本机**必然失效**——桌面端 audit hook 会拦目录删除，且**拒绝在
        #    `ignore_errors` 生效前就抛出**（实测于 %TEMP%：删文件 OK／删任意层级目录
        #    均 PermissionError，连 os.rename 也拦）。⇒ 注入落空、目录仍在、
        #    门禁 rc=0，F 段假失败（7/8）。
        #    ✅ 正解：用门禁新增的 `--stock-globs` 指到一条**不存在的相对路径**——
        #       纯 Python 状态、零文件系统操作 ⇒ 注入必然生效，语义与「目录消失」等价。
        rc, out = run_gate(["--stock-globs", "nonexistent_stock_dir_*/"])
        chk("F", "射程塌陷（库存目录不存在）⇒ rc=2", rc == 2, "rc=%d" % rc)

        # G 豁免不吞真红：重建库存目录，造两个缺口，只豁免其一
        st2 = os.path.join(root, "美术", "有翼之暗_BG", "库存未上屏_20261021")
        os.makedirs(st2, exist_ok=True)
        _writemap(ab, ["bg_ok_one", "bg_gap_a", "bg_gap_b"])
        allow = {"entries": [
            {"image": "bg_gap_a", "space": "测试", "state": "常态",
             "reason": "测试用已裁定不追", "evidence": "ctrl 沙箱", "since": "2026-10-29"}]}
        io.open(os.path.join(faketools, "bg_namemap_allowlist.json"), "w",
                encoding="utf-8", newline="").write(json.dumps(allow, ensure_ascii=False))
        rc, out = run_gate()
        # 只看 R1 违规段（豁免段本来就会点名 bg_gap_a，那是**必须打印**的，不算漏）
        r1_seg = out.split("R1 豁免")[0] if "R1 豁免" in out else out.split("SUMMARY")[0]
        chk("G", "豁免 bg_gap_a 生效、但 bg_gap_b 仍报红 ⇒ rc=1 且 R1 段只点名 b",
            rc == 1 and "bg_gap_b" in r1_seg and "bg_gap_a" not in r1_seg,
            "rc=%d" % rc)

        # H 豁免不必要提示：给 bg_ok_one 也写豁免（它有图）⇒ 应打 WARN 但不改 rc
        allow["entries"].append({"image": "bg_ok_one", "space": "测试", "state": "常态",
                                 "reason": "测试用冗余豁免", "evidence": "ctrl 沙箱",
                                 "since": "2026-10-29"})
        io.open(os.path.join(faketools, "bg_namemap_allowlist.json"), "w",
                encoding="utf-8", newline="").write(json.dumps(allow, ensure_ascii=False))
        rc, out = run_gate()
        chk("H", "冗余豁免 ⇒ 提示「已不必要」且不改变 rc",
            "已不必要" in out and rc == 1, "rc=%d" % rc)
    finally:
        try:
            # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
            #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
            if not rmtree_safe(tmp, tries=3):
                print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))
        except Exception:
            pass

    n = 8
    print("\nCTRL %s（%d/%d）" % ("PASS" if not fails else "FAIL", n - len(fails), n))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(run())
