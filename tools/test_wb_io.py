# -*- coding: utf-8 -*-
"""
wb_io 对抗测试（判据 35fw：新机制必须证明自己能防住，⛔ 不能只跑通就算）

四个场景，全部在**沙箱临时文件**上进行（⛔ 不碰任何生产文件）：
  T1 正常路径：写 9 行、expect_delta=9            ⇒ 应通过
  T2 行数不符：expect_delta=99（谎报）             ⇒ 应 raise 且**文件回滚**
  T3 bug A 复现：把已含 \\r\\n 的文本传给 write_checked ⇒ 内部 normalize，
       不应产出 \\r\\r（治本）；且若绕过 normalize 也会被 \\r\\r 校验抓到
  T4 子串断言：must_not_contain 命中               ⇒ 应 raise 且回滚

任何一条不符合预期 ⇒ 退出码 1。
"""
import datetime
import io
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_io import read_norm, write_checked, backup, splice_lines

SANDBOX = tempfile.mkdtemp(prefix="wb_io_test_")
T = os.path.join(SANDBOX, "target.rpy")
ORIG = "line1\nline2\nline3\n"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print("  [%s] %s %s" % ("PASS" if cond else "FAIL", name, detail))


print("沙箱：%s" % SANDBOX)

# ---- T1 正常路径
io.open(T, "wb").write(ORIG.replace("\n", "\r\n").encode("utf-8"))
text, eol, _ = read_norm(T)
new = text + "a\nb\nc\nd\ne\nf\ng\nh\ni\n"
try:
    info = write_checked(T, new, eol, expect_delta=9, backup_tag="t1")
    check("T1 正常写盘通过", info["delta"] == 9 and info["bare_lf"] == 0,
          "delta=%s bare_lf=%s" % (info["delta"], info["bare_lf"]))
except Exception as e:
    check("T1 正常写盘通过", False, "异常 %r" % (e,))

# ---- T2 谎报行数 ⇒ 必须 raise 且回滚
before = io.open(T, "rb").read()
try:
    write_checked(T, new + "x\n", eol, expect_delta=99, backup_tag="t2")
    check("T2 谎报 delta 被拦", False, "居然没报错")
except RuntimeError as e:
    after = io.open(T, "rb").read()
    check("T2 谎报 delta 被拦", True, "已 raise")
    check("T2 失败后回滚到原内容", after == before,
          "bytes %d -> %d" % (len(before), len(after)))

# ---- T3 bug A 复现：传入已含 CRLF 的 text
# ⚠️ 这里 expect_delta=0 是**正确的**：wb_io 内部先 normalize，脏文本与干净文本
#    归一化后完全相同 ⇒ 行数不变。首版我写 expect_delta=9 反而 FAIL——那是测试
#    断言自己错，不是机制坏（正是 normalize 生效的证据）。
dirty = new.replace("\n", "\r\n")          # 调用方犯了 bug A 的错误
try:
    info = write_checked(T, dirty, eol, expect_delta=0, backup_tag="t3")
    raw = io.open(T, "rb").read()
    check("T3 传入脏 CRLF 文本不出 \\r\\r", b"\r\r" not in raw,
          "bare_lf=%s" % info["bare_lf"])
    check("T3 归一化后与干净文本字节一致",
          raw == new.replace("\n", "\r\n").encode("utf-8"))
except Exception as e:
    check("T3 传入脏 CRLF 文本不出 \\r\\r", False, "异常 %r" % (e,))

# ---- T4 子串断言
try:
    write_checked(T, new + "FORBIDDEN\n", eol, expect_delta=10,
                  backup_tag="t4", must_not_contain=("FORBIDDEN",))
    check("T4 禁止子串被拦", False, "居然没报错")
except RuntimeError:
    raw = io.open(T, "rb").read()
    check("T4 禁止子串被拦", True, "已 raise")
    check("T4 失败后回滚", b"FORBIDDEN" not in raw)

# ---- T5 splice_lines 倒序插入（bug B 的修复）
lines = ["a", "b", "c", "d"]
out = splice_lines(lines, [(1, "X1\nX2"), (3, "Y")])
check("T5 splice 倒序插入正确", out == ["a", "X1", "X2", "b", "c", "Y", "d"],
      "得到 %s" % out)

# ---- T6 同名备份轮转（2026-10-18 治本 · 判据 35ms 附带）
# 事故根因＝`.bak_<tag>` 永远停在**第一次** ⇒ 回滚/取证拿到数天前的版本。
# 现行为：每次写盘前刷新 `.bak_<tag>`＝最近一次，上一代先轮转进日归档（⛔ 不丢）。
T6 = os.path.join(SANDBOX, "rot.rpy")
io.open(T6, "wb").write(b"GEN0\n")
try:
    write_checked(T6, "GEN1\n", "\n", expect_delta=0, backup_tag="rot")
    write_checked(T6, "GEN2\n", "\n", expect_delta=0, backup_tag="rot")
    bak6 = T6 + ".bak_rot"
    got6 = io.open(bak6, "rb").read() if os.path.exists(bak6) else None
    check("T6 同名备份＝最近一次（非第一次）", got6 == b"GEN1\n",
          ".bak_rot=%r（应＝b'GEN1\\n'）" % (got6,))
    arc6 = "%s_%s" % (bak6, datetime.date.today().strftime("%Y%m%d"))
    got6a = io.open(arc6, "rb").read() if os.path.exists(arc6) else None
    check("T6 上一代转日归档且内容不丢", got6a == b"GEN0\n",
          "%s=%r（应＝b'GEN0\\n'）" % (os.path.basename(arc6), got6a))
except Exception as e:
    check("T6 同名备份轮转", False, "异常 %r" % (e,))

# ---- 汇总
ok = all(r[1] for r in results)
print("\n%s  通过 %d / %d" % ("✅ 全部通过" if ok else "❌ 有失败",
                             sum(1 for r in results if r[1]), len(results)))
shutil.rmtree(SANDBOX, ignore_errors=True)
sys.exit(0 if ok else 1)
