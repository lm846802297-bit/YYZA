#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_bg_stock_dangling.py —— `tools/check_bg_stock_dangling.py` 的**沙箱阳性对照**（判据 35dh④／35pj）

⭐ 立项理由：门禁 `check_bg_stock_dangling.py`（库存 bg 悬挂引用）2026-10-21 新增，
   按「每条门禁都要阳性对照」规则必须配一个可重跑的对照，否则 `check_gate_controls.py`
   的 ②/③ 会长期红灯、⑤ 跑不出证据。

⛔ 不写真实工程文件：全部动作在 `tempfile.mkdtemp()` 的假工程里做（门禁支持 `--root`），
   真实仓库只被**读一次**（复制门禁脚本本体）。

🔴 为什么不用 `ctrl_gate_common.run_control`：本门禁读的是**目录快照**（`images/**` 与
   库存目录各上百个文件），而通用驱动器只镜像文本输入 ⇒ 沙箱里目录必然为空 ⇒
   基线自带满屏悬挂引用，对照恒假红（同 `ctrl_image_defined.py` docstring 里踩过的坑）。
   ⇒ 改为自建**最小假工程**：2 张假图 + 51 个 .rpy（满足射程自检 MIN_RPY=50）。

五例（A–E，⛔ 每例都必须能证明门禁「该红时红、修好后绿、射程塌陷判红」）：
    A 基线：引用在位图 ⇒ 期望 rc=0（证明不恒红）
    B V1：剧本 `scene bg_stock1`（图只在库存） ⇒ 期望 rc=1 且输出点名 bg_stock1
    C V2：`image bg_stock1 = "images/bg/…"`（声明指向库存库存文件） ⇒ 期望 rc=1 且点名
    D 复位：把库存图搬回 game images ⇒ 期望 rc=0（证明修好即转绿，⛔ 不是「永远红」）
    E 射程塌陷：删掉库存目录 ⇒ 期望 rc=2（35pd：不知道 ≠ 没问题，必须判红）

用法：python tools/ctrl_bg_stock_dangling.py     （退出码：0＝5/5 成立 ｜ 1＝有例不成立）
"""

import io
import os
import shutil
import subprocess
import sys
import tempfile

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 🔴 35ow／核 D：本文件要 spawn 门禁子进程 ⇒ **必须**让子进程也走 UTF-8
#   （否则中文 Windows 下子进程 stdout 落 GBK，它一 print ✅/❌ 就 UnicodeEncodeError）
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_bg_stock_dangling.py"
PY = sys.executable
FAKE_JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
STOCK_DIR = os.path.join("美术", "有翼之暗_BG", "库存未上屏_TEST")


def _wr(p, s, newline="\n"):
    d = os.path.dirname(p)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(p, "w", encoding="utf-8", newline=newline) as f:
        f.write(s)


def _wr_bin(p, b):
    d = os.path.dirname(p)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(p, "wb") as f:
        f.write(b)


def make_project(sb, *, with_stock=True, script_extra="", alias_extra="", stock_in_game=False):
    """搭一个最小假工程；返回 (script_path, alias_path, stock_file)。

    ⚠️ 每例都从**干净状态**开始（先清空 YYZA/ 与 美术/，只保留 tools/ 里的门禁副本）——
    否则上一例留下的库存文件会让「E 射程塌陷」测不出来（残留文件 ⇒ rc=0 ⇒ 假绿）。
    """
    for d in ("YYZA", "美术"):
        shutil.rmtree(os.path.join(sb, d), ignore_errors=True)
    _wr_bin(os.path.join(sb, "YYZA", "game", "images", "bg", "bg_house.jpg"), FAKE_JPG)
    stock_file = os.path.join(sb, STOCK_DIR, "bg_stock1.jpg")
    if with_stock:
        _wr_bin(stock_file, FAKE_JPG)
    if stock_in_game:
        _wr_bin(os.path.join(sb, "YYZA", "game", "images", "bg", "bg_stock1.jpg"), FAKE_JPG)
    sp = os.path.join(sb, "YYZA", "game", "script", "x.rpy")
    _wr(sp, "label ctrl_probe:\n    scene bg_house\n    return\n" + script_extra)
    # 补齐射程自检要求的 .rpy 个数（MIN_RPY=50）
    for i in range(49):
        _wr(os.path.join(sb, "YYZA", "game", "script", "pad%02d.rpy" % i),
            "# 填充文件（保持 .rpy 数量 ≥ MIN_RPY）\nlabel pad%02d:\n    return\n" % i)
    ap = os.path.join(sb, "YYZA", "game", "images_bg.rpy")
    _wr(ap, 'image bg_house = "images/bg/bg_house.jpg"\n' + alias_extra)
    return sp, ap, stock_file


def run_gate(sb):
    r = subprocess.run([PY, os.path.join(sb, "tools", GATE), "--root", sb],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=sb)
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main():
    src_gate = os.path.join(ROOT, "tools", GATE)
    if not os.path.exists(src_gate):
        print("❌ 门禁不存在：%s" % GATE)
        return 1
    sb = tempfile.mkdtemp(prefix="st_ctrl_bgsd_")
    results = []
    try:
        print("=" * 92)
        print("阳性对照（沙箱）：%s ｜ 假工程 %s ｜ ⛔ 未触碰真实工程文件" % (GATE, sb))
        print("=" * 92)
        dst_tools = os.path.join(sb, "tools")
        if not os.path.isdir(dst_tools):
            os.makedirs(dst_tools)
        shutil.copy2(src_gate, os.path.join(dst_tools, GATE))

        def check(case, want_rc, want_sub, note):
            out, rc = run_gate(sb)
            hit = all(s in out for s in want_sub)
            ok = (rc == want_rc) and hit
            results.append((case, ok))
            print("%s %s ｜ rc=%d（期望 %d）｜ 期望串命中=%s ｜ %s"
                  % ("✅" if ok else "❌", case, rc, want_rc,
                     "全部" if hit else "缺失 %s" % [s for s in want_sub if s not in out], note))
            if not ok:
                for l in out.strip().split("\n")[-6:]:
                    print("     | %s" % l[:110])
            return out

        # ── A 基线 ──
        make_project(sb)
        check("A 基线（引用在位图）", 0, ["RESULT: PASS"], "证明门禁不恒红")

        # ── B V1：剧本引用只在库存里的图 ──
        make_project(sb, script_extra="label ctrl_v1:\n    scene bg_stock1\n    return\n")
        check("B V1 引用指向库存", 1, ["V1 引用指向库存", "bg_stock1"], "证明「引用在但图在库存」抓到")

        # ── C V2：声明指向库存文件 ──
        make_project(sb, alias_extra='image bg_stock1 = "images/bg/bg_stock1.jpg"\n')
        check("C V2 声明指向库存", 1, ["V2 声明指向库存", "bg_stock1"], "证明漏补/漏删声明抓到")

        # ── D 复位：库存图搬回 game ⇒ 转绿 ──
        make_project(sb, stock_in_game=True,
                     script_extra="label ctrl_v1:\n    scene bg_stock1\n    return\n",
                     alias_extra='image bg_stock1 = "images/bg/bg_stock1.jpg"\n')
        check("D 复位后转绿", 0, ["RESULT: PASS"], "证明修好即绿（⛔ 不是永恒红）")

        # ── E 射程塌陷：库存目录被删 ⇒ rc=2 ──
        make_project(sb, with_stock=False)
        check("E 射程塌陷（库存目录缺失）", 2, ["射程自检失败"], "35pd：不知道必须判红")
    finally:
        shutil.rmtree(sb, ignore_errors=True)

    n_ok = sum(1 for _, ok in results if ok)
    print("=" * 92)
    if n_ok == len(results):
        print("✅ 对照成立：%d/%d 例全过 ｜ 沙箱已清理 ｜ 真实工程文件未触碰" % (n_ok, len(results)))
        return 0
    print("❌ 对照不成立：%d/%d 例通过" % (n_ok, len(results)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
