# -*- coding: utf-8 -*-
"""阳性对照：`tools/check_audio_asset_levels.py` 真能拦住它声称要拦的东西。

为什么必须有：本项目判据「恒绿不可信」——器天天绿不等于器有效。
本对照构造 6 个情形，逐个断言退出码与点名内容：
  S1 健康表（只有 12 条存量尾巴）              ⇒ rc=0
  S2 新增偏轻资产（`I=-30 → -30`，不在基线）   ⇒ rc=1 且点名 new_quiet.mp3
  S3 新增偏响资产但系数已压到位（`-14 ×0.5 → -20`）⇒ rc=0（⛔ 不许拿原始响度误报）
  S4 sfx 漏压（播后真峰值 +0.2）               ⇒ rc=1 且点名 loud_sfx.wav
  S5 表文件缺失                                ⇒ rc=3
  S6 表里没有任何测量注释                      ⇒ rc=3

用法：python tools/ctrl_audio_asset_levels.py
退出码：0=全部符合预期｜1=有情形不符（打印实际 rc 与输出尾部）
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_audio_asset_levels.py")

HEAD = """# ctrl fixture（自动生成）
define AUDIO_LEVEL = {
"""


def row(path, coef, raw_i, raw_tp, post_i, post_tp):
    return ('    "%s": %.4f,  # I=%.1f TP=%+.1f → %.1f/%+.1f\n'
            % (path, coef, raw_i, raw_tp, post_i, post_tp))


def body(extra_rows):
    out = io.StringIO()
    out.write(HEAD)
    out.write("    # ---- bgm ----\n")
    # 一条健康 + 两条存量尾巴
    out.write(row("audio/bgm/bgm_ok.mp3", 1.0, -18.0, -3.0, -18.0, -3.0))
    out.write(row("audio/bgm/bgm_reveal.mp3", 3.9811, -34.7, -19.4, -22.7, -7.4))
    out.write(row("audio/bgm/bgm_ed.mp3", 1.2303, -23.2, -2.8, -21.4, -1.0))
    out.write("    # ---- sfx ----\n")
    out.write(row("audio/sfx/sfx_ok.wav", 1.0, -20.0, -4.0, -20.0, -4.0))
    for r in extra_rows:
        out.write(r)
    out.write("}\n")
    return out.getvalue()


def run(table_path):
    p = subprocess.run([sys.executable, CHECKER, "--table", table_path],
                       capture_output=True, env=dict(os.environ))
    return p.returncode, (p.stdout or b"").decode("utf-8", "replace") + \
        (p.stderr or b"").decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_asset_levels_")
    cases = []

    def table(name, text):
        path = os.path.join(tmp, name)
        with io.open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    # S1 健康表
    p1 = table("s1_healthy.rpy", body([]))
    cases.append(("S1 健康表 ⇒ rc=0", p1, 0, None))
    # S2 新增偏轻
    p2 = table("s2_new_quiet.rpy", body([row("audio/bgm/new_quiet.mp3", 1.0, -30.0, -6.0, -30.0, -6.0)]))
    cases.append(("S2 新增偏轻 ⇒ rc=1 点名", p2, 1, "new_quiet.mp3"))
    # S3 偏响但已压到位
    p3 = table("s3_loud_compressed.rpy",
               body([row("audio/bgm/loud_ok.mp3", 0.5, -14.0, -0.2, -20.0, -6.0)]))
    cases.append(("S3 偏响已压到位 ⇒ rc=0", p3, 0, None))
    # S4 sfx 漏压
    p4 = table("s4_sfx_loud.rpy", body([row("audio/sfx/loud_sfx.wav", 1.0, -16.0, 0.2, -16.0, 0.2)]))
    cases.append(("S4 sfx 漏压 ⇒ rc=1 点名", p4, 1, "loud_sfx.wav"))
    # S5 表缺失
    p5 = os.path.join(tmp, "s5_missing.rpy")
    cases.append(("S5 表缺失 ⇒ rc=3", p5, 3, "ENV"))
    # S6 无注释
    p6 = table("s6_no_annot.rpy", 'define AUDIO_LEVEL = {\n    "audio/bgm/x.mp3": 1.0,\n}\n')
    cases.append(("S6 无测量注释 ⇒ rc=3", p6, 3, "ENV"))

    bad = 0
    for label, path, want_rc, want_text in cases:
        rc, out = run(path)
        ok = (rc == want_rc) and (want_text is None or want_text in out)
        print("%s %s（rc=%d 期望 %d）" % ("✅" if ok else "❌", label, rc, want_rc))
        if not ok:
            bad += 1
            tail = "\n".join(out.strip().splitlines()[-6:])
            print("    实际输出尾部：\n%s" % tail)

    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
    if not rmtree_safe(tmp, tries=3):
        print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))
    total = len(cases)
    print("\n结果：%d/%d 情形符合预期" % (total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
