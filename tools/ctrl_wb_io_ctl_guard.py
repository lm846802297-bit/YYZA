#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_wb_io_ctl_guard.py —— wb_io 控制符断言的阳性对照（判据 35u/35gs/35ek）

四相验证（全在临时目录，零真实工程写入）：
  A 正常文本写入成功（阴性——断言不得误伤正常写盘）
  B 注入 0x08（`\\b` 被解释成退格真值）⇒ write_checked 须当场 raise ValueError
  C 注入 0x1D（`\\35h` 八进制转义形态）⇒ 同须 raise
  D allow_ctl=True 显式放行 ⇒ 须能写入（豁免支干）
  E TAB(0x09) 不在禁集 ⇒ 正常写入（口径与 check_md_control_chars 一致）

退出码：0=对照通过 ｜ 1=对照失败
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_io import write_checked  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

fails = []


def ck(name, ok, extra=""):
    print(("  PASS " if ok else "  FAIL ") + name + ((" | " + extra) if extra else ""))
    if not ok:
        fails.append(name)


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_wb_io_ctl_")
    p = os.path.join(tmp, "probe.md")
    print("=" * 80)
    print("阳性对照 · wb_io.write_checked 控制符断言（35gs 写盘点拦截）")
    print("=" * 80)

    # A 阴性：正常文本
    try:
        write_checked(p, "# 正常文本\n正文一行\n", "\n", backup_tag="probe")
        ck("A 正常文本写入成功", True)
    except Exception as e:
        ck("A 正常文本写入成功", False, repr(e)[:70])

    # B 阳性：0x08
    try:
        write_checked(p, "# 注入\n`边界不产生`（0x08 在此）\n".replace("0x08 在此", "\x08 在此"),
                      "\n", backup_tag="probe2")
        ck("B 0x08 当场拒绝", False, "未 raise＝断言失效")
    except ValueError:
        ck("B 0x08 当场拒绝", True)
    except Exception as e:
        ck("B 0x08 当场拒绝", False, "非 ValueError: " + repr(e)[:60])

    # C 阳性：0x1D
    try:
        write_checked(p, "# 注入 0x1D\n" + chr(0x1D) + " 判据号蒸发形态\n",
                      "\n", backup_tag="probe3")
        ck("C 0x1D 当场拒绝", False, "未 raise＝断言失效")
    except ValueError:
        ck("C 0x1D 当场拒绝", True)
    except Exception as e:
        ck("C 0x1D 当场拒绝", False, "非 ValueError: " + repr(e)[:60])

    # D 豁免支干：allow_ctl=True
    try:
        write_checked(p, "# 显式放行\n" + chr(0x08) + "\n", "\n",
                      backup_tag="probe4", allow_ctl=True)
        ck("D allow_ctl=True 放行", True)
    except Exception as e:
        ck("D allow_ctl=True 放行", False, repr(e)[:70])

    # E TAB 合法
    try:
        write_checked(p, "# TAB 合法\n\t缩进行\n", "\n", backup_tag="probe5")
        ck("E TAB(0x09) 不误伤", True)
    except Exception as e:
        ck("E TAB(0x09) 不误伤", False, repr(e)[:70])

    # 残留验证：B/C 的 raise 不得留下 .bak 噪声（断言在写盘前）
    baks = [f for f in os.listdir(tmp) if ".bak_" in f]
    ck("F 无 .bak 残留增量（断言在写盘前）",
       len(baks) <= 3, "baks=%s" % baks)   # A/D/E 各留一个合法

    print()
    if fails:
        print("⛔ 阳性对照失败 %d 项：%s" % (len(fails), " / ".join(fails)))
        return 1
    print("✅ 阳性对照通过 —— A 阴性 ＋ B/C 阳性 ＋ D 豁免 ＋ E TAB 口径 ＋ F 无残留")
    return 0


if __name__ == "__main__":
    sys.exit(main())
