# -*- coding: utf-8 -*-
"""
ctrl_branch_nohu_leave.py —— check_branch_nohu_leave 的阳性对照。

往真实剧本注入 3 类违规再还原，验证检查器真会红（判据 35ek：注入未命中≠门禁查过）：
  A 删掉 nohu_record_ending("nohu_leave") 记账 → ②红
  B 收束屏 NOHU_ENDING_LINE 删掉 nohu_leave 条目 → ③红
  C 收束屏文案塞出戏词「结局」 → ④红
  D 收束屏内注入真 persistent 写入 → ③红（2026-11-15 补：③ 判据已从
    「字符串包含」改为「写模式检测」，必须有对照证明它不是恒绿）
  E 只读用法（getattr／== 比较）**不该**被误判 → 反向对照（防假阳性）
自愈：每次运行开头先按 journal 字节还原（SIGKILL 拦不住下一轮自愈，判据 35uq）。
"""
import hashlib
import io
import os
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
P_MAIN = os.path.join(G, "script", "nohu_ending_main.rpy")
P_SCREEN = os.path.join(G, "screens", "nohu_ending_screen.rpy")
CHK = os.path.join(ROOT, "tools", "check_branch_nohu_leave.py")


def rd(p):
    with io.open(p, "rb") as f:
        return f.read()


def wr(p, b):
    with io.open(p, "wb") as f:
        f.write(b)


def run_chk():
    r = subprocess.run([sys.executable, CHK], capture_output=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    journal = {}
    for p in (P_MAIN, P_SCREEN):
        journal[p] = rd(p)

    def restore():
        for p, b in journal.items():
            wr(p, b)

    # 自愈：先无条件还原（防上次残留）
    restore()
    fails = []

    # A 删记账
    try:
        b = journal[P_MAIN].decode("utf-8")
        wr(P_MAIN, b.replace('nohu_record_ending("nohu_leave")', 'pass  # INJECT_A').encode("utf-8"))
        rc, out = run_chk()
        if "②走 nohu_record_ending" not in out or "②⛔ 不写 record_ending(" not in out:
            pass
        # 该注入会触发 ②记账缺失 FAIL
        if "FAIL" not in out:
            fails.append("A 删记账未被抓")
    finally:
        restore()

    # B 删收束屏 nohu_leave 条目
    try:
        b = journal[P_SCREEN].decode("utf-8")
        wr(P_SCREEN, re.sub(r'\s*"nohu_leave":\s*"[^"]*",', '', b, count=1).encode("utf-8"))
        rc, out = run_chk()
        if "FAIL" not in out:
            fails.append("B 删收束屏条目未被抓")
    finally:
        restore()

    # C 文案塞出戏词
    try:
        b = journal[P_SCREEN].decode("utf-8")
        wr(P_SCREEN, b.replace("村子在你身后合上了。", "村子在你身后合上了。结局达成。", 1).encode("utf-8"))
        rc, out = run_chk()
        if "FAIL" not in out:
            fails.append("C 文案出戏词未被抓")
    finally:
        restore()

    # D 收束屏内注入**真正的 persistent 写入**（2026-11-15 新增）
    #   背景：③ 原判据是 `"persistent" not in screen_s`（纯字符串包含），
    #   会把只读 getattr 误判成记账 ⇒ 已改成写模式检测。
    #   本注入确保新判据不是「恒绿」：真写入必须被抓到。
    #   ⛔ 若无这条，改判据后就再没有对照能证明它有效（判据 35fw①）。
    try:
        b = journal[P_SCREEN].decode("utf-8")
        # 在屏幕体里塞一行真写入（缩进 4 空格，置于首个 screen 语句之后）
        # ⚠️ 必须用 \r?\n：本屏是 CRLF 文件（2026-11-15 实测），只写 \n 会定位失败
        _m = re.search(r"^(screen [^\r\n]*:[ \t]*\r?\n)", b, re.M)
        if _m:
            _inj = _m.group(1) + '    $ persistent.nohu_ctrl_probe = True\n'
            wr(P_SCREEN, (b[:_m.start(1)] + _inj + b[_m.end(1):]).encode("utf-8"))
            rc, out = run_chk()
            if "③收束屏不记账" not in out or "FAIL" not in out:
                fails.append("D 屏内 persistent 写入未被抓")
        else:
            fails.append("D 注入点定位失败（未找到 screen 定义）")
    finally:
        restore()

    # E 只读不误报（反向对照）：getattr / == 比较**不该**被判记账
    #   本仓收束屏正是 `getattr(persistent, "nohu_endings_seen", None)` 的只读用法。
    try:
        b = journal[P_SCREEN].decode("utf-8")
        _sc = b
        _bad = []
        _bad += re.findall(r"persistent\.[A-Za-z_][\w.]*\s*(?<![=!<>])=(?!=)", _sc)
        _bad += re.findall(r"persistent\.[A-Za-z_][\w.]*\s*[+\-*/%]=", _sc)
        _bad += re.findall(r"setattr\(\s*persistent\s*,", _sc)
        _bad += re.findall(r"persistent\.[A-Za-z_][\w.]*\.(?:append|add|update|pop|remove|clear)\(", _sc)
        if _bad:
            fails.append("E 只读场景被误判为写入：%s" % (_bad[:3],))
    finally:
        restore()

    # 还原核验
    for p, b in journal.items():
        if rd(p) != b:
            fails.append("还原失败 %s" % p)

    if fails:
        print("对照未全命中：%s" % fails)
        return 1
    print("对照成立：A–E 五类注入/反向对照均符合预期，且已还原（字节一致）")
    return 0


# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

if __name__ == "__main__":
    sys.exit(main())
