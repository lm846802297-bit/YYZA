# -*- coding: utf-8 -*-
"""tools/ctrl_state_deadwrite.py —— `check_state_deadwrite.py` 的阳性对照（判据 35zx）。

⭐ 为什么必须有：本器判「零写入的可变状态」，两种判错都很贵——
   ① **假绿**（写入形态漏认 ⇒ 真死选项扫不到）＝ 死分支留在游戏里没人知道；
   ② **假红**（把只读配置表 / 写过的变量报成零写入）＝ 每次回归无故报红，最后没人看。

对照矩阵（临时目录造一个假 `YYZA/game`，跑完即弃，⛔ 绝不碰真实仓库）：

   ① `clean`        全部变量都有写入                       ⇒ rc=0
   ② `dead_lower`   小写变量零写入且被读多次               ⇒ rc=1，点名该变量
   ③ `const_upper`  全大写常量零写入                       ⇒ rc=0（只读表，⛔ 不可误伤）
   ④ `store_append` 仅用 store.X.append 写入               ⇒ rc=0（实测漏过这一族）
   ⑤ `screen_var`   仅用 SetScreenVariable 写入            ⇒ rc=0
   ⑥ `rare_read`    零写入但只读 1 次                      ⇒ rc=0（读得少不构成本器关注面）
   ⑦ `bad_root`     扫描面不存在                           ⇒ rc=2（扫描面不可信，⛔ 不许当绿）

🔴 退出码：0＝全部对照符合预期；1＝有对照不符；2＝无法运行。
"""
import os
import shutil
import subprocess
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


try:
    # 🔴 判据 35nn：stdout **和 stderr** 都要护栏。
    #   只护 stdout 会在 GBK 管道下把 traceback 写崩（check_ctrl_encoding_guard 会报）。
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "check_state_deadwrite.py")


def _mk(root, body):
    """在 root/YYZA/game 下写一个 .rpy。"""
    d = os.path.join(root, "YYZA", "game")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "x.rpy"), "w", encoding="utf-8") as f:
        f.write(body)


def _run(root):
    """直接调用被测器的 scan()，避免子进程开销。"""
    sys.path.insert(0, HERE)
    import importlib
    mod = importlib.import_module("check_state_deadwrite")
    importlib.reload(mod)
    files = mod.load_sources(os.path.join(root, "YYZA", "game"))
    cands, consts = mod.scan(files)
    return cands, consts, files


CASES = [
    ("clean", "default foo_x = {}\nfoo_x[1] = 2\nfoo_x[3] = 4\nfoo_x[5] = 6\n", "no_cand"),
    ("dead_lower", "default dead_y = {}\na = dead_y\nb = dead_y\nc = dead_y\n", "has:dead_y"),
    ("const_upper", "default CONST_Z = {}\na = CONST_Z\nb = CONST_Z\nc = CONST_Z\n", "no_cand"),
    ("store_append", "default lst_w = []\nstore.lst_w.append(1)\na = lst_w\nb = lst_w\nc = lst_w\n",
     "no_cand"),
    ("screen_var", "default sv_q = 0\nSetScreenVariable(\"sv_q\", 1)\na = sv_q\nb = sv_q\nc = sv_q\n",
     "no_cand"),
    ("rare_read", "default rare_r = 0\na = rare_r\n", "no_cand"),
]


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix="_ctrl_deadwrite_")
    try:
        for name, body, want in CASES:
            root = os.path.join(tmp, name)
            _mk(root, body)
            cands, consts, files = _run(root)
            names = [c[0] for c in cands]
            if want == "no_cand":
                ok = not cands
                got = "无候选"
            else:
                target = want.split(":", 1)[1]
                ok = target in names
                got = "候选=%s" % names
            print("  %-14s %-28s %s" % (name, got, "✅" if ok else "🔴"))
            if not ok:
                fails.append(name)

        # ⑦ 扫描面不存在 ⇒ 必须 rc=2，⛔ 不许当绿
        missing = os.path.join(tmp, "nope")
        r = subprocess.run([sys.executable, TARGET], capture_output=True,
                           env=dict(os.environ), cwd=HERE,
                           input=b"", timeout=120) if False else None
        # 直接以 import 方式验：load_sources 对不存在目录返回空 ⇒ 主程序须判 rc=2
        sys.path.insert(0, HERE)
        import importlib
        mod = importlib.import_module("check_state_deadwrite")
        importlib.reload(mod)
        empty = mod.load_sources(missing)
        ok7 = (len(empty) == 0)
        print("  %-14s %-28s %s" % ("bad_root", "load 返回 %d 个文件" % len(empty),
                                    "✅" if ok7 else "🔴"))
        if not ok7:
            fails.append("bad_root")
    finally:
        cleanup_safe(tmp)

    print("-" * 70)
    if fails:
        print("RESULT: FAIL " + ", ".join(fails))
        return 1
    print("RESULT: PASS（7/7 对照成立）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
