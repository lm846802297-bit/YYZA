#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_check_art_binding.py —— check_art_binding.py 的**阳性对照**（只读，自建夹具）

为什么要有它
----------------------------------------------------------------------------
「恒绿的检查器」比没有检查器更危险：它让人以为查过了。本对照用 tempfile 现造 3 段
最小夹具，用 `--root` 参数注入（⛔ 不碰真仓任何文件），逐段断言检查器**该红就红、该绿就绿**：

  段 1 全合法（图在盘上 + 有 image 声明 + 剧本有 scene）      ⇒ rc=0，该图判 OK
  段 2 有图无注册（盘上有图、全仓零 image 声明）              ⇒ rc=1，RED 行**点名**该图
  段 3 有注册无挂点（声明了但剧本零 scene/show/引用）         ⇒ rc=0，WARN 行**点名**该图

三段都成立 ⇒ 打印 `RESULT: PASS（3/3 段成立）`、rc=0；
任一段不成立 ⇒ 打印 `RESULT: FAIL（<哪段>）`、rc=1。
（对照自身 rc 语义与项目其它 ctrl_* 一致：0=对照通过，1=对照失败。）

⛔ 不写仓库、不读真仓：夹具全在 `tempfile.mkdtemp()` 里，退出时删除。
用法：python tools/ctrl_check_art_binding.py [--checker <check_art_binding.py 路径>]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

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


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")   # 报错信息也别落 GBK（check_ctrl_encoding_guard 会拦）
except Exception:
    pass

HERE = Path(__file__).resolve().parent
DEFAULT_CHECKER = HERE / "check_art_binding.py"


def make_fixture(root, decls, arts, script_body):
    """造一个最小 Ren'Py 项目骨架：game/images/bg/* + game/images.rpy + game/script/x.rpy。"""
    game = root / "YYZA" / "game"
    bg = game / "images" / "bg"
    bg.mkdir(parents=True, exist_ok=True)
    for name in arts:
        (bg / name).write_bytes(b"\xff\xd8\xff\xd9")      # 极小 JPEG 头尾，只需能被扫到
    rpy = ["# 夹具：image 声明（形态 A：image <名> = \"<字面路径>\"）"]
    for img_name, rel in decls:
        rpy.append('image %s = "%s"' % (img_name, rel))
    (game / "images.rpy").write_text("\n".join(rpy) + "\n", encoding="utf-8")
    (game / "script").mkdir(parents=True, exist_ok=True)
    (game / "script" / "x.rpy").write_text(script_body, encoding="utf-8")
    return root


def run_checker(checker, root):
    """跑检查器，返回 (rc, stdout, json_dict|None)。

    ⚠️ 子进程必须显式给 UTF-8 环境（`check_encoding_guard.py` 会拦）：
    本机 Windows 默认 cp936，子进程里任何 `print()` 中文都会落 GBK 而父进程按 utf-8 解 ⇒ mojibake、
    甚至 UnicodeEncodeError 直接打断检查器。两者都给：`PYTHONIOENCODING` 管文本层、`PYTHONUTF8` 管默
    认编码（子进程再 fork 孙进程时也不丢）。
    """
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, str(checker), "--root", str(root), "--json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    data = None
    try:
        data = json.loads(proc.stdout)
    except Exception:
        data = None
    return proc.returncode, proc.stdout + proc.stderr, data


def find_item(data, name):
    for it in (data or {}).get("items", []):
        if it.get("name") == name:
            return it
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="check_art_binding.py 阳性对照（3 段夹具 ＋ 4 条附带体检）")
    ap.add_argument("--checker", default=str(DEFAULT_CHECKER), help="被测检查器路径")
    args = ap.parse_args(argv)
    checker = Path(args.checker)
    if not checker.is_file():
        print("[ENV  ] 找不到被测检查器：%s" % checker)
        return 3

    tmp = Path(tempfile.mkdtemp(prefix="ctrl_art_binding_"))
    fails = []
    try:
        # ---------------- 段 1：全合法 ⇒ rc=0 + 该图 OK
        root1 = make_fixture(
            tmp / "seg1",
            decls=[("bg_fixture_ok", "images/bg/bg_fixture_ok.jpg")],
            arts=["bg_fixture_ok.jpg"],
            script_body='label start:\n    scene bg_fixture_ok\n    "段 1：注册 + 挂点齐全"\n',
        )
        rc1, out1, d1 = run_checker(checker, root1)
        it1 = find_item(d1, "bg_fixture_ok")
        ok1 = (rc1 == 0 and it1 is not None and it1.get("status") == "OK")
        print("[%s] 段 1 rc=%d 明细=%s" % ("OK   " if ok1 else "FAIL ",
                                          rc1, (it1 or {}).get("status", "缺行")))
        if not ok1:
            fails.append("段 1（全合法应 rc=0 且判 OK）")

        # ---------------- 段 2：有图无注册 ⇒ rc=1 + RED 行点名
        root2 = make_fixture(
            tmp / "seg2",
            decls=[],
            arts=["bg_fixture_orphan.jpg"],
            script_body='label start:\n    "段 2：图在盘上，但没有任何 image 声明"\n',
        )
        rc2, out2, d2 = run_checker(checker, root2)
        it2 = find_item(d2, "bg_fixture_orphan")
        named2 = any("bg_fixture_orphan" in ln and ln.startswith("[RED")
                     for ln in out2.splitlines()) or (it2 or {}).get("status") == "RED"
        ok2 = (rc2 == 1 and named2)
        print("[%s] 段 2 rc=%d 明细=%s" % ("OK   " if ok2 else "FAIL ",
                                          rc2, (it2 or {}).get("status", "缺行")))
        if not ok2:
            fails.append("段 2（有图无注册应 rc=1 且 RED 点名）")

        # ---------------- 段 3：有注册无挂点 ⇒ rc=0 + WARN 行点名
        root3 = make_fixture(
            tmp / "seg3",
            decls=[("bg_fixture_dead", "images/bg/bg_fixture_dead.jpg")],
            arts=["bg_fixture_dead.jpg"],
            script_body='label start:\n    "段 3：声明了，但剧本零引用"\n',
        )
        rc3, out3, d3 = run_checker(checker, root3)
        it3 = find_item(d3, "bg_fixture_dead")
        ok3 = (rc3 == 0 and it3 is not None and it3.get("status") == "WARN")
        print("[%s] 段 3 rc=%d 明细=%s" % ("OK   " if ok3 else "FAIL ",
                                          rc3, (it3 or {}).get("status", "缺行")))
        if not ok3:
            fails.append("段 3（有注册无挂点应 rc=0 且 WARN 点名）")

        # ---------------- 段 4（附带体检，不计入 3/3）：目录不存在 ⇒ rc=3
        import os
        import time
        root4 = tmp / "seg4_nogame"
        os.makedirs(str(root4), exist_ok=True)
        rc4, out4, _ = run_checker(checker, root4)
        print("[%s] 附带：目录不存在 rc=%d（期望 3）"
              % ("OK   " if rc4 == 3 else "FAIL ", rc4))
        if rc4 != 3:
            fails.append("附带①（目录不存在应 rc=3）")

        # ---------------- 段 5（附带体检，不计入 3/3）：候选未投放（本任务要抓的坑）
        root5 = make_fixture(
            tmp / "seg5",
            decls=[("bg_fixture_live", "images/bg/bg_fixture_live.jpg")],
            arts=["bg_fixture_live.jpg"],
            script_body='label start:\n    scene bg_fixture_live\n',
        )
        # 活文件做旧 30 天，临时区造一张同名变体（bg_fixture_live_v2）且 mtime = 现在
        old = time.time() - 30 * 86400
        os.utime(str(root5 / "YYZA/game/images/bg/bg_fixture_live.jpg"), (old, old))
        regen = root5 / "YYZA/game/images/bg/_tmp_regen"
        regen.mkdir(parents=True, exist_ok=True)
        (regen / "bg_fixture_live_v2.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        rc5, out5, d5 = run_checker(checker, root5)
        cands = (d5 or {}).get("candidates", [])
        ok5 = (rc5 == 0 and len(cands) == 1
               and "bg_fixture_live_v2.jpg" in (cands[0].get("candidate") or ""))
        print("[%s] 附带：候选未投放 rc=%d 命中=%d（期望 rc=0、命中 1）"
              % ("OK   " if ok5 else "FAIL ", rc5, len(cands)))
        if not ok5:
            fails.append("附带②（临时区新图未投放应报候选）")
        # ---------------- 附带③：D2 挂点时机——钩点远早于「现象明写」⇒ ORDER WARN（rc 仍 0）
        # 判据 35fw：D2 是新加的判定，必须证明它**会红**，⛔ 只测「没报错」＝没验。
        root6 = make_fixture(
            tmp / "seg6",
            decls=[("bg_nohu_palace_clock", "images/bg/bg_nohu_palace_clock.jpg")],
            arts=["bg_nohu_palace_clock.jpg"],
            script_body='label start:\n    "（段 6：只验 D2 时机，图本身合法）"\n',
        )
        # 判定文件必须与 check_art_binding.ORDER_ANCHORS 里登记的一致（script/nohu_ch10.rpy）；
        # 钩点在第 2 行、「宫殿里有时钟」推到第 62 行 ⇒ 差 −60 行，远超 ORDER_GAP(40) ⇒ 必须 WARN。
        filler = "".join('    "（填充 %d）"\n' % i for i in range(58))
        (root6 / "YYZA" / "game" / "script" / "nohu_ch10.rpy").write_text(
            'label ch10_order_fixture:\n'
            '    scene bg_nohu_palace_clock\n'
            + filler +
            '    "（宫殿里有时钟。）"\n', encoding="utf-8")
        rc6, out6, d6 = run_checker(checker, root6)
        order6 = [o for o in (d6 or {}).get("order", []) if o.get("name") == "bg_nohu_palace_clock"]
        ok6 = (rc6 == 0 and len(order6) == 1 and order6[0].get("status") == "WARN")
        print("[%s] 附带：D2 提前点破 rc=%d 时机=%s（期望 rc=0、WARN）"
              % ("OK   " if ok6 else "FAIL ", rc6,
                 (order6[0].get("status") if order6 else "缺行")))
        if not ok6:
            fails.append("附带③（钩点早于明写超容差应 ORDER WARN）")
    finally:
        cleanup_safe(str(tmp))

    if fails:
        print("RESULT: FAIL（%s）" % "；".join(fails))
        return 1
    print("RESULT: PASS（3/3 段成立）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
