# -*- coding: utf-8 -*-
"""
ctrl_write_guard.py —— check_write_guard.py 的**阳性对照**（判据 35fw：检查器必须证明自己能红）

这个人造脚本**故意**「只写盘、不写后自检」——它必须被门禁抓成违规。
若门禁没抓到它 ⇒ 门禁恒绿/失效 ⇒ 门禁自身判 FAIL。

⚠️ 安全设计（判据 35fq：阳性对照是危险品）：
  · 本文件**不真的写任何生产文件**——`_ctrl_guard_target` 指向一个临时路径，
    且 main() 默认不执行；被 import 时零副作用。
  · 白名单点名制（check_write_guard.py 的 WHITELIST）把它排除在"真实违规"之外，
    所以它不会让门禁永远红灯。
"""
import io
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_CTRL_TARGET = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "_ctrl_guard_target.tmp")


def _unsafe_write():
    """❌ 反面教材：写盘后不看行数、不看行尾、不 diff。"""
    text = "hello\nworld\n"
    tmp = _CTRL_TARGET + ".tmp"
    with io.open(tmp, "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(tmp, _CTRL_TARGET)


# ✅ 正面示范（**故意只写在这里当说明，不落成可执行代码**——否则本文件会含
#    write_checked 关键词而被门禁判成"有自检"，阳性对照就失效了）：
#
#     from wb_io import read_norm, write_checked
#     text, eol, _ = read_norm(path)
#     write_checked(path, text, eol, expect_delta=9)   # 行数增量不符即回滚并 raise


if __name__ == "__main__":
    print("本文件是阳性对照件，默认不执行任何写盘。")
    print("如需看反面教材，请 review _unsafe_write() 的源码。")
    sys.exit(0)
