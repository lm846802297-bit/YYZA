# -*- coding: utf-8 -*-
"""tools/check_audio_levels_parse.py —— gen_audio_levels 解析链的**常驻自检**（screen）

为什么有它（2026-11-01 实证）：
    报告 v2.0 改版后 gen_audio_levels 的 v1 正则对新表 **0 行可解析** ⇒ 生成器回 rc=3
    （ENV 语义 ⛔ 不拦门禁）⇒ 是「音频资产门拦下提交」才暴露的。格式漂移的失败模式是
    **静默的**：--measure 0 行 → rc=3，gate-only 里看不见。⇒ 本器把两件事变成常驻读数：

    ① 生成器 --selftest（内联 fixture 三形态：v2.0 行／显式 +TP／n-a 静音行＋v1 兼容
       ＋两条负例〔无 YYZA/game/ 前缀不入表／表头分隔行零误收〕）
    ② 真报告解析行数 ≥ 磁盘音频数的 95%（报告改版 ⇒ 解析塌到 0 ⇒ 立刻红）

    自检有牙（注入旧 bug 实测）：去掉数字类 [-+]? ⇒ 3 项红；禁用 v2.0 正则 ⇒ 4 项红。

rc：0＝通过 ｜ 1＝候选（自检红／解析塌方） ｜ 2＝报告不存在（ENV）
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import gen_audio_levels as G  # noqa: E402

REPORT = os.path.join(ROOT, "docs", "03_质检与审计", "_audio_diagnostics_latest.md")
EXTS = (".ogg", ".mp3", ".wav", ".flac")


def disk_audio_count():
    """磁盘上 audio/ 下的音频文件数（与生成器同口径：递归全部子目录）。"""
    n = 0
    for dirpath, _dirs, files in os.walk(G.AUDIO):
        for fn in files:
            if os.path.splitext(fn)[1].lower() in EXTS:
                n += 1
    return n


def main():
    fails = []

    # ① 生成器自检（三形态阳性对照）——独立进程，rc 契约 0/1
    # 🔴 子进程必须显式给 UTF-8 环境（35nn 族）：否则 Windows 下子进程 stdout 落 GBK，
    #    它打印的 ✅／中文诊断在管道里乱码 ⇒ 假红或读数不可读。
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run(
        [sys.executable, os.path.join(HERE, "gen_audio_levels.py"), "--selftest"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    tail = [l for l in (p.stdout or "").splitlines() if l.strip()][-2:]
    if p.returncode == 0:
        print("① 生成器 --selftest：%s" % (tail[-1] if tail else "PASS"))
    else:
        print("① 生成器 --selftest 红（rc=%d）：" % p.returncode)
        for l in tail:
            print("     %s" % l)
        fails.append("selftest")

    # ② 真报告解析行数 vs 磁盘音频数（格式漂移 ⇒ 解析塌方 ⇒ 立刻红）
    if not os.path.exists(REPORT):
        print("② ENV 报告不存在：%s" % os.path.relpath(REPORT, ROOT))
        return 2
    rows = G.parse_measure(REPORT)
    disk = disk_audio_count()
    ratio = (len(rows) / disk) if disk else 0.0
    if disk and ratio >= 0.95:
        print("② 真报告解析 %d 行 / 磁盘 %d 个（%.1f%% ≥95%%）" % (len(rows), disk, ratio * 100))
    else:
        print("② 🔴 解析塌方：真报告只解析到 %d 行 / 磁盘 %d 个（%.1f%% <95%%）"
              " ⇒ 报告格式大概率又改版了" % (len(rows), disk, ratio * 100))
        print("     ⇒ 先看 gen_audio_levels 的三个正则（ROW_RE / ROW_RE_V2 / ROW_RE_V2_NA）"
              "是否还认 §2.3 的列序")
        fails.append("parse-collapse")

    if fails:
        print("RESULT: FAIL（%s）" % "、".join(fails))
        return 1
    print("RESULT: PASS（自检 5/5 ＋ 真报告解析完整）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
