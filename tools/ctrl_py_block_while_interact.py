# -*- coding: utf-8 -*-
"""`tools/check_py_block_while_interact.py` 的阳性对照（借鉴清单 §三十一·J·②）。

判据（35dh④／35ek／35fw）：新检查器必须自带 ctrl，否则「全绿」只说明没报错、不说明器有效。
本对照自带 tempfile 沙箱夹具（`--root` 指夹具，⛔ 不读真仓），五情形各断言 **rc** 与
**关键输出片段**（⛔ 只断言 rc）：

  1) 健康文件（脚本级 while，`$ x=0` 后跟 `while`，无 python 块）   ⇒ rc=0 无候选
  2) python 块函数体内 while + display_menu（**真候选**）            ⇒ rc=1 点名该 while 与调用
  3) 同 2 但函数 docstring 含 `[已确认幂等]` 白名单                  ⇒ rc=0（被抑制）
  4) python 块内 while 但**不含**交互（纯计算）                      ⇒ rc=0（不误报）
  5) 空目录（无任何 .rpy）                                           ⇒ rc=2（分母0恒绿，判据 35ny）
  6) python 块函数体内 while + renpy.input（另一种交互）             ⇒ rc=1（覆盖多交互形态）

判据 35mi（候选语义门 base_rc=None 对齐）：本器 ok_rc=[0]／review_rc=[1]，**基线态不假定为 0**
（真仓随时可能新增非幂等 while ⇒ 判候选）。本对照自带 tempfile 夹具 ⇒ 基线与病变都由夹具裁定：
`base_rc=None` 在此是「不依赖真实基线」的真话，下面 `expect=` 表给出每情形期望退出码。
"""
import os
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据：spawn 前设进 os.environ

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_py_block_while_interact.py")

# 判据 35mi：base_rc=None（无空格字面量），候选语义门对齐
base_rc=None
expect={
    "脚本级while": 0,
    "python块真候选": 1,
    "白名单抑制": 0,
    "纯计算不误报": 0,
    "空目录分母0": 2,
    "多交互形态": 1,
}


def _write(root, name, body):
    path = os.path.join(root, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    return path


# 夹具：脚本级 while（不在 python 块内 ⇒ 不在本器射程）
FIX_SCRIPT_WHILE = '''\
# -*- coding: utf-8 -*-
default _cb_round = 1
$ _cb_round = 1
while _cb_round <= 3:
    show screen some_screen
    pause 1.0
    $ _cb_round = _cb_round + 1
'''

# 夹具：python 块函数体内 while + display_menu（真候选）
FIX_TRUE_POS = '''\
# -*- coding: utf-8 -*-
init python:
    def bad_reflect(day):
        _opts = get(day)
        while True:
            _picked = renpy.display_menu([("p", None)] + _opts, interact=True)
            if _picked is not None:
                break
'''

# 夹具：同上但 docstring 含白名单标记
FIX_WHITELISTED = '''\
# -*- coding: utf-8 -*-
init python:
    def good_reflect(day):
        """节奏仪式。
        [已确认幂等] skip 短路 + 二周目跳过 ⇒ 读档重放不卡死。
        """
        _opts = get(day)
        while True:
            _picked = renpy.display_menu([("p", None)] + _opts, interact=True)
            if _picked is not None:
                break
'''

# 夹具：python 块函数体内 while 但纯计算（无交互 ⇒ 不报）
FIX_PURE_COMPUTE = '''\
# -*- coding: utf-8 -*-
init python:
    def sum_until(arr, limit):
        total = 0
        i = 0
        while i < len(arr) and total < limit:
            total = total + arr[i]
            i = i + 1
        return total
'''

# 夹具：python 块函数体内 while + renpy.input（多交互形态）
FIX_RENPY_INPUT = '''\
# -*- coding: utf-8 -*-
init python:
    def ask_loop():
        while True:
            _v = renpy.input("name?")
            if _v:
                break
        return _v
'''


def run(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    root = tempfile.mkdtemp(prefix="cpbwi_")
    fails = []
    try:
        # 1+4) 脚本级 while（不进射程）+ 纯计算 while（无交互）共存 ⇒ 扫描面非空（4>0）且都该 0 候选
        for fn in os.listdir(root):
            os.remove(os.path.join(root, fn))
        _write(root, "script_while.rpy", FIX_SCRIPT_WHILE)      # 脚本级（排除）
        _write(root, "pure_compute.rpy", FIX_PURE_COMPUTE)      # python块纯计算（不误报）
        rc, out = run(root)
        if rc != expect["脚本级while"]:
            fails.append("情形1 脚本级while+纯计算：期望 rc=0，实际 rc=%d\n%s" % (rc, out))
        if "无候选" not in out:
            fails.append("情形1 输出需含「无候选」（脚本级 while 不进射程、纯计算不误报）\n%s" % out)
        if "共 1 处" not in out:
            fails.append("情形1 分母自证：需报告「python块函数体内 while 共 1 处」（只有纯计算那条）\n%s" % out)

        # 2) python 块真候选
        for fn in os.listdir(root):
            os.remove(os.path.join(root, fn))
        _write(root, "true_pos.rpy", FIX_TRUE_POS)
        rc, out = run(root)
        if rc != expect["python块真候选"]:
            fails.append("情形2 python块真候选：期望 rc=1，实际 rc=%d\n%s" % (rc, out))
        if "display_menu" not in out:
            fails.append("情形2 输出需点名 display_menu\n%s" % out)
        if "true_pos.rpy" not in out:
            fails.append("情形2 输出需点名文件 true_pos.rpy\n%s" % out)

        # 3) 白名单抑制：[已确认幂等] 标记 ⇒ 候选被抑制
        for fn in os.listdir(root):
            os.remove(os.path.join(root, fn))
        _write(root, "whitelisted.rpy", FIX_WHITELISTED)
        rc, out = run(root)
        if rc != expect["白名单抑制"]:
            fails.append("情形3 白名单抑制：期望 rc=0（[已确认幂等] 抑制），实际 rc=%d\n%s" % (rc, out))
        if "无候选" not in out:
            fails.append("情形3 输出需含「无候选」（白名单生效）\n%s" % out)

        # 4) 空目录分母0 ⇒ rc=2 不可信
        for fn in os.listdir(root):
            os.remove(os.path.join(root, fn))
        rc, out = run(root)
        if rc != expect["空目录分母0"]:
            fails.append("情形4 空目录分母0：期望 rc=2，实际 rc=%d\n%s" % (rc, out))
        if "扫描面为空" not in out:
            fails.append("情形4 输出需含「扫描面为空」（判据 35ny 分母自证）\n%s" % out)

        # 5) 多交互形态（renpy.input）
        for fn in os.listdir(root):
            os.remove(os.path.join(root, fn))
        _write(root, "renpy_input.rpy", FIX_RENPY_INPUT)
        rc, out = run(root)
        if rc != expect["多交互形态"]:
            fails.append("情形5 多交互形态：期望 rc=1，实际 rc=%d\n%s" % (rc, out))
        if "renpy.input" not in out:
            fails.append("情形5 输出需点名 renpy.input\n%s" % out)

        if fails:
            print("❌ 阳性对照 %d/5 失败：\n" % len(fails))
            for f in fails:
                print(f + "\n" + "-" * 60)
            return 1
        print("✅ 阳性对照 5/5 通过（脚本级while+纯计算/python块真候选/白名单抑制/空目录分母0/多交互形态）")
        return 0
    finally:
        cleanup_safe(root)


if __name__ == "__main__":
    sys.exit(main())
