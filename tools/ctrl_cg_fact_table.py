#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""tools/ctrl_cg_fact_table.py —— `check_cg_fact_table.py` 的阳性对照（判据 36bx／35fw）

🔴 为什么补这件（2026-11-07）：`check_gate_controls.py` ⓪基线 报
   `②未覆盖且未入白名单＝['check_cg_fact_table.py']` ＋ `③覆盖数 134 < 135`
   ⇒ 该门禁**从未被证明会红**（R1/R2/R3 三条判据全靠纸面声明）。
   ⛔ 而两张白名单（WHITELIST／WHITELIST_NOEXIT）由 ⑦「清零」判据钉死，
   挂豁免会让 ⑦ 变红 ⇒ 唯一正解是**补对照件**，不是写理由。

差分式：每条只改一个变量，基线必须 PASS，注入后必须点名**对应**规则与**对应**条目。
  ① 基线：已签收（日期+证据齐）＋待签收（日期证据皆空）＋限用（齐）⇒ rc=0，
     且待签收条目**只进 R4 样例、⛔ 不判红**（阴性：⛔ 别把「人还没看图」当缺陷）
  ② R1 表缺失（`--table` 指向不存在路径）⇒ rc=1 且点名 R1
  ③ R2 幽灵条目（表里认领、盘上无图）⇒ rc=1 且点名 R2 ＋ 该资产名
  ④ R3 空口签收（状态=一致 但证据空）⇒ rc=1 且点名 R3 ＋ 该资产名
  ⑤ 结构不符（只有表头、0 条有效条目）⇒ rc=2（⛔ 不假装通过、也⛔ 不报成违规）
  ⑥ 阴性·待订正（状态=注释有误待订正）⇒ rc=0，只在 R5 点名（「已知待改」不是可放行稳态，
     但更不该拦整条门禁）

⛔ 全程只在 tempfile 沙箱里造表与假图，**不触碰**真实 `design/art-bible/` 与 `YYZA/game/`。
⛔ 断言只锚 id／规则名，⛔ 不锚「数据的值」（35ym：锚值会在改数据后失效 ⇒ 报假红）。
"""
import csv
import os
import subprocess
import sys
import tempfile

from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree

# 🔴 判据 35hk／check_encoding_guard：spawn 子进程前先给 UTF-8 环境，否则子进程 stdout 落 GBK。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_cg_fact_table.py")
PY = sys.executable

HEADER = ["资产名", "文件路径", "实际宽高", "尺寸形态", "画面事实",
          "登记注释原文", "核对状态", "核对日期", "证据", "备注"]

ID_OK = "cg_ctrl_ok_001"
ID_PENDING = "cg_ctrl_pending_002"
ID_LIMITED = "cg_ctrl_limited_003"
ID_GHOST = "cg_ctrl_ghost_004"


def row(name, rel, state, date="", ev="", fact="ctrl 沙箱假条目"):
    return {"资产名": name, "文件路径": rel, "实际宽高": "1280x720", "尺寸形态": "横屏",
            "画面事实": fact, "登记注释原文": "ctrl", "核对状态": state,
            "核对日期": date, "证据": ev, "备注": "ctrl 沙箱"}


def write_table(path, rows):
    """写表：⛔ 必须 utf-8 **无 BOM**（带 BOM 时首列名变成 `\ufeff资产名` ⇒ 0 行 ⇒ 假 rc=2）。"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def make_png(game, rel):
    p = os.path.join(game, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)


def run(table, game):
    r = subprocess.run([PY, CHECKER, "--table", table, "--game", game],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    if not os.path.exists(CHECKER):
        print("[ctrl] 缺被检器：%s" % CHECKER)
        return 2

    sandbox = tempfile.mkdtemp(prefix="ctrl_cgfact_")
    game = os.path.join(sandbox, "game")
    table = os.path.join(sandbox, "CG画面事实核对表.csv")
    results = []
    try:
        for rel in ("images/cg/ok_001.png", "images/cg/pending_002.png",
                    "images/cg/limited_003.png"):
            make_png(game, rel)

        base = [
            row(ID_OK, "images/cg/ok_001.png", "一致", "2026-11-07", "ctrl:人看过图"),
            row(ID_PENDING, "images/cg/pending_002.png", "待签收"),
            row(ID_LIMITED, "images/cg/limited_003.png", "限用", "2026-11-07", "ctrl:限用场景"),
        ]

        # ── ① 基线：待签收只进 R4 样例，⛔ 不判红 ──
        write_table(table, base)
        rc, out = run(table, game)
        ok1 = (rc == 0 and ID_PENDING in out and "必须修复" not in out)
        print("[ctrl] ①基线 rc=%d 期望0 ｜ 待签收被点名=%s ｜ 未判红=%s ｜ %s"
              % (rc, ID_PENDING in out, "必须修复" not in out, "OK" if ok1 else "FAIL"))
        results.append(("①基线放行（待签收⛔不判红）", ok1))

        # ── ② R1 表未建 ──
        rc, out = run(os.path.join(sandbox, "不存在.csv"), game)
        ok2 = (rc == 1 and "R1" in out and "表未建" in out)
        print("[ctrl] ②R1表缺失 rc=%d 期望1 ｜ 点名R1=%s ｜ %s" % (rc, "R1" in out, "OK" if ok2 else "FAIL"))
        results.append(("②R1表缺失必红", ok2))

        # ── ③ R2 幽灵条目（表里认领、盘上无图）──
        write_table(table, base + [row(ID_GHOST, "images/cg/ghost_004.png", "一致",
                                       "2026-11-07", "ctrl:人看过图")])
        rc, out = run(table, game)
        ok3 = (rc == 1 and "R2" in out and ID_GHOST in out)
        print("[ctrl] ③R2幽灵条目 rc=%d 期望1 ｜ 点名R2=%s ｜ 点名条目=%s ｜ %s"
              % (rc, "R2" in out, ID_GHOST in out, "OK" if ok3 else "FAIL"))
        results.append(("③R2幽灵条目必红", ok3))

        # ── ④ R3 空口签收（状态=一致 但证据空）──
        bad = [dict(r) for r in base]
        bad[0]["证据"] = ""
        write_table(table, bad)
        rc, out = run(table, game)
        ok4 = (rc == 1 and "R3" in out and ID_OK in out)
        print("[ctrl] ④R3空口签收 rc=%d 期望1 ｜ 点名R3=%s ｜ 点名条目=%s ｜ %s"
              % (rc, "R3" in out, ID_OK in out, "OK" if ok4 else "FAIL"))
        results.append(("④R3空口签收必红", ok4))

        # ── ⑤ 结构不符（只有表头）⇒ rc=2，⛔ 不判成违规、也⛔ 不假装通过 ──
        write_table(table, [])
        rc, out = run(table, game)
        ok5 = (rc == 2 and "0 条有效条目" in out)
        print("[ctrl] ⑤结构不符 rc=%d 期望2 ｜ 点名结构不符=%s ｜ %s"
              % (rc, "0 条有效条目" in out, "OK" if ok5 else "FAIL"))
        results.append(("⑤结构不符 rc=2", ok5))

        # ── ⑥ 阴性：待订正只在 R5 点名，⛔ 不判红 ──
        nf = [dict(r) for r in base]
        nf[1]["核对状态"] = "注释有误待订正"
        write_table(table, nf)
        rc, out = run(table, game)
        ok6 = (rc == 0 and "R5" in out and "R4" not in out
               and ID_PENDING in out and "必须修复" not in out)
        print("[ctrl] ⑥待订正不判红 rc=%d 期望0 ｜ 点名R5=%s ｜ R4不再含它=%s ｜ ⛔未误判红=%s ｜ %s"
              % (rc, "R5" in out, "R4" not in out, "必须修复" not in out,
                 "OK" if ok6 else "FAIL"))
        results.append(("⑥待订正⛔不判红", ok6))

        allok = all(v for _, v in results)
        print("[ctrl] 分项：%s" % " ｜ ".join("%s=%s" % (n, "OK" if v else "FAIL")
                                             for n, v in results))
        print("RESULT: %s" % ("PASS" if allok else "FAIL"))
        return 0 if allok else 1
    finally:
        cleanup_safe(sandbox)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
