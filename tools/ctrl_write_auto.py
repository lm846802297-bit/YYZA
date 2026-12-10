#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""阳性对照：`tools/wb_io.py` 的 `write_auto()` 是否真的「按原行尾写回」。

判据（35wg）：生成器写文本产物必须显式行尾，或者走 `write_auto`（探原行尾 ⇒ 写回同一行尾）。
本器用临时目录造两个文件（一个纯 CRLF、一个纯 LF），各用 `write_auto` 写 3 行，
再按字节统计 CRLF / 裸 LF ⇒ 断言「行尾零漂移」。

退出码：0 = 对照成立（两例都零漂移）；1 = 对照失败（wb_io.write_auto 行为退化了）。
⛔ 本器只写系统临时目录，不碰仓库文件；不需要任何第三方库。
"""

import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TOOLS = os.path.dirname(os.path.abspath(__file__))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

BODY = ["alpha", "beta", "gamma"]


def eol_counts(path):
    raw = io.open(path, "rb").read()
    crlf = raw.count(b"\r\n")
    bare = raw.count(b"\n") - crlf
    return crlf, bare


def run_case(tmp, name, eol):
    path = os.path.join(tmp, name)
    with io.open(path, "wb") as f:
        f.write(eol.join(["旧一", "旧二"]).encode("utf-8") + eol.encode("utf-8"))
    before = eol_counts(path)

    import wb_io

    wb_io.write_auto(path, eol.join(BODY) + eol, backup_tag="ctrl_write_auto")
    after = eol_counts(path)

    want = (3, 0) if eol == "\r\n" else (0, 3)
    ok = after == want
    print("  %-4s 原行尾 %-6s ｜ 写前 CRLF/裸LF=%s ｜ 写后=%s ｜ 期望=%s ⇒ %s"
          % (name, "CRLF" if eol == "\r\n" else "LF", before, after, want,
             "✅" if ok else "❌"))
    return ok


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_write_auto_")
    try:
        fails = 0
        print("=" * 78)
        print("阳性对照：wb_io.write_auto() 行尾保真（判据 35wg）")
        print("=" * 78)
        if not run_case(tmp, "crlf.txt", "\r\n"):
            fails += 1
        if not run_case(tmp, "lf.txt", "\n"):
            fails += 1
        print("-" * 78)
        if fails:
            print("❌ 对照失败 %d 例 ⇒ write_auto 未按原行尾写回（判据 35wg 失守）" % fails)
            return 1
        print("✅ 对照成立：CRLF 文件 CRLF=3/裸LF=0，LF 文件 CRLF=0/裸LF=3 ⇒ 行尾零漂移")
        return 0
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))


if __name__ == "__main__":
    sys.exit(main())
