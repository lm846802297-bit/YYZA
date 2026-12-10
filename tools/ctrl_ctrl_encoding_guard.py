# -*- coding: utf-8 -*-
"""ctrl_ctrl_encoding_guard.py —— `tools/check_ctrl_encoding_guard.py` 的阳性对照（判据 35u）。

测试：check_ctrl_encoding_guard 能正确识别有/无编码护栏的 ctrl_*.py。

退出码：0 = 对照成立 ｜ 1 = 对照不成立 ｜ 2 = 环境缺失
"""
import io
import os
import shutil
import subprocess
import sys
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rm
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "check_ctrl_encoding_guard.py")
WB_IO = os.path.join(HERE, "wb_io.py")

if not os.path.exists(SRC):
    print(f"!! 主器缺失: {SRC}")
    sys.exit(2)

SRC_TEXT = io.open(SRC, encoding="utf-8").read()


def run_check(variant_src):
    """在沙箱跑检查器，返回 (rc, stdout)。沙箱里放两个测试文件：有护栏 / 无护栏。"""
    d = tempfile.mkdtemp(prefix="ctrl_enc_test_")
    try:
        # 先 patch TOOLS 路径，再写文件
        test_dir = os.path.join(d, "_ctrl_test")
        patched_src = variant_src.replace(
            'TOOLS = os.path.join(ROOT, "tools")',
            f'TOOLS = {test_dir!r}'
        )

        tool = os.path.join(d, "check.py")
        io.open(tool, "w", encoding="utf-8").write(patched_src)
        shutil.copy2(WB_IO, os.path.join(d, "wb_io.py"))

        # 造两个测试文件
        os.makedirs(test_dir, exist_ok=True)

        # 有护栏
        good = os.path.join(test_dir, "ctrl_good.py")
        io.open(good, "w", encoding="utf-8").write("""# -*- coding: utf-8 -*-
import sys
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
print("ok")
""")

        # 无护栏
        bad = os.path.join(test_dir, "ctrl_bad.py")
        io.open(bad, "w", encoding="utf-8").write("""# -*- coding: utf-8 -*-
print("bad")
""")

        r = subprocess.run(
            [sys.executable, "check.py"],
            cwd=d, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            env=dict(os.environ, PYTHONIOENCODING="utf-8")
        )
        return r.returncode, r.stdout
    finally:
        cleanup_safe(d)


def main():
    if not os.path.exists(SRC):
        print(f"!! 主器缺失: {SRC}")
        return 2

    # 正常版（自身有护栏） → 应该检出 1 个违规（ctrl_bad）
    rc, out = run_check(SRC_TEXT)
    print(f"① 正常版（自身有护栏）：rc={rc}")
    if rc != 1 or "ctrl_bad" not in out or "ctrl_good" in out:
        print("   ❌ 正常版判定异常")
        print(out[-500:])
        return 1
    print("   ✅ 只报 ctrl_bad 缺护栏")

    # 变异版：把检查器自身的 reconfigure 删掉
    # 即使检查器自身没护栏，它的检测逻辑仍应工作（能检出测试文件的缺失）
    lines = SRC_TEXT.split("\n")
    mut_lines = []
    i = 0
    while i < len(lines):
        if "if hasattr(sys.stdout, \"reconfigure\"):" in lines[i]:
            i += 3  # 跳过 if + 两行 reconfigure
            continue
        mut_lines.append(lines[i])
        i += 1
    mut_src = "\n".join(mut_lines)
    compile(mut_src, "mut.py", "exec")

    rc, out = run_check(mut_src)
    print(f"② 变异版（自身无护栏）：rc={rc}")
    if rc != 1 or "ctrl_bad" not in out or "ctrl_good" in out:
        print("   ❌ 变异版判定异常")
        print(out[-500:])
        return 1
    print("   ✅ 即使自身无护栏，仍能正确检出测试文件的缺失")

    print("\n✅ 阳性对照成立：check_ctrl_encoding_guard 可打红、逻辑独立于自身护栏")
    return 0


if __name__ == "__main__":
    sys.exit(main())