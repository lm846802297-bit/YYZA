# -*- coding: utf-8 -*-
"""ctrl_archive_manifest.py —— `tools/archive_baks_keep3.py` manifest **追加留痕**的阳性对照（判据 35u）

🔴 为什么需要它（2026-10-18 真实事故）：
  manifest 是**归档位唯一的源路径留痕**——`.gitignore` 的 `tools/_archive_bak_*/`
  （`git check-ignore` 实证 rc=0）⇒ 归档位不进 git，丢了就永久找不回「哪儿搬来的」。
  而初版用 **`"w"` 重写** manifest ⇒ 第二次 apply 只搬 1 份，就把前几批共 **172 份**
  留痕**覆盖成 1 行**。

本对照在**沙箱**（tempfile.mkdtemp，⛔ 不碰真仓）里跑两轮 apply，构造
「第 1 轮搬得多、第 2 轮搬得少」的真实批次形态：
  · 修好态（append，走 wb_io.write_checked）⇒ 累计登记 **只增不减**
  · 变异态（忠实还原事故版 `"w"` 重写）⇒ 第 2 轮**掉回本次数量** ⇒ 打红

退出码：0 = 对照成立 ｜ 1 = 对照不成立 ｜ 2 = 环境缺失
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "archive_baks_keep3.py")
WB_IO = os.path.join(HERE, "wb_io.py")

TAIL_MARK = "最大 8 份候选"


def build_bug_block():
    """2026-10-18 事故版 manifest 段（`"w"` 重写，只写本次批次）。"""
    return [
        '        man = os.path.join(ARCHIVE, MANIFEST)',
        '        with io.open(man, "w", encoding="utf-8", newline="") as fh:',
        '            fh.write("src\\tsize\\tmoved_to\\tmtime_iso\\n")',
        '            for r in sorted(move, key=lambda x: x["path"]):',
        '                fh.write("%s\\t%d\\t%s\\t%s\\n" % (',
        '                    r["path"], r["size"], r.get("moved_to", ""),',
        '                    datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d %H:%M")))',
        '        _n = sum(1 for _ in io.open(man, encoding="utf-8"))',
        '        if _n != len(move) + 1:',
        '            raise SystemExit("🔴 manifest 行数自检失败：%d ≠ %d" % (_n, len(move) + 1))',
        '        print("manifest：%s（%d 行）" % (man, len(move) + 1))',
    ]


def make_variant(src_text, mutation):
    v = src_text.replace('ARCHIVE = "tools/_archive_bak_20261018"', 'ARCHIVE = "_arc"')
    if not mutation:
        return v
    lines = v.split("\n")
    i0 = next((i for i, l in enumerate(lines)
               if "man = os.path.join(ARCHIVE, MANIFEST)" in l), None)
    i1 = next((i for i, l in enumerate(lines) if TAIL_MARK in l), None)
    assert i0 is not None and i1 is not None and i1 > i0, "定位 manifest 段失败"
    return "\n".join(lines[:i0] + build_bug_block() + lines[i1:])


def _run(tool, cwd):
    subprocess.run([sys.executable, os.path.basename(tool), "--apply",
                    "--min-age", "0", "--keep-intransit"],
                   cwd=cwd, capture_output=True, text=True,
                   encoding="utf-8", errors="replace",
                   env=dict(os.environ, PYTHONIOENCODING="utf-8"))


def _count(d):
    man = os.path.join(d, "_arc", "_manifest_p3b_keep3.tsv")
    if not os.path.exists(man):
        return 0
    ls = [l for l in io.open(man, encoding="utf-8").read().splitlines() if l.strip()]
    return max(0, len(ls) - 1)   # 减去表头


def run_two_rounds(variant_src, tag):
    d = tempfile.mkdtemp(prefix="ctrl_man_%s_" % tag)
    try:
        tool = os.path.join(d, "mb.py")
        io.open(tool, "w", encoding="utf-8").write(variant_src)
        shutil.copy2(WB_IO, os.path.join(d, "wb_io.py"))   # 新版 import wb_io

        # 第 1 轮：6 宿主 × 6 份备份 ⇒ KEEP=3 ⇒ 每宿主搬 3 ⇒ 共 18
        for i in range(6):
            io.open(os.path.join(d, "doc%d.md" % i), "w", encoding="utf-8").write("v1\n")
            for k in range(6):
                bak = os.path.join(d, "doc%d.md.bak_tag%d" % (i, k))
                io.open(bak, "w", encoding="utf-8").write("v1\n")
                os.utime(bak, (1e9 + k, 1e9 + k))
        _run(tool, d)
        counts = [_count(d)]

        # 第 2 轮：新增 1 个宿主 ⇒ 只搬 3 份（比第 1 轮的 18 少）＝ 真实事故批次形态
        io.open(os.path.join(d, "newdoc.md"), "w", encoding="utf-8").write("v2\n")
        for k in range(6):
            bak = os.path.join(d, "newdoc.md.bak_t%d" % k)
            io.open(bak, "w", encoding="utf-8").write("v2\n")
            os.utime(bak, (1.1e9 + k, 1.1e9 + k))
        _run(tool, d)
        counts.append(_count(d))
        return counts
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    for p in (SRC, WB_IO):
        if not os.path.exists(p):
            print("!! 缺失: %s" % p)
            return 2
    src = io.open(SRC, encoding="utf-8").read()

    good = make_variant(src, mutation=False)
    mut = make_variant(src, mutation=True)
    compile(good, "good.py", "exec")
    compile(mut, "mut.py", "exec")   # 变异体必须能过语法，否则是本对照的 bug

    c_good = run_two_rounds(good, "good")
    c_mut = run_two_rounds(mut, "mut")
    print("① 修好态（append＋wb_io） 两轮累计登记：%s" % c_good)
    print("② 变异态（事故版 write）  两轮累计登记：%s" % c_mut)

    ok = True
    if c_good[0] > 0 and c_good[1] >= c_good[0]:
        print("   ✅ append 态：只增不减（%d → %d）" % (c_good[0], c_good[1]))
    else:
        print("   ❌ append 态竟未累计：%s" % (c_good,))
        ok = False

    if c_mut[0] > 0 and c_mut[1] < c_mut[0]:
        print("   ✅ write 态：第 2 轮掉回本次数量（%d → %d）⇒ 留痕丢失可复现"
              % (c_mut[0], c_mut[1]))
    else:
        print("   ❌ write 态未复现丢失（%s）⇒ 对照打不红" % (c_mut,))
        ok = False

    print()
    if ok:
        print("✅ 阳性对照成立：manifest 追加留痕缺陷可被打红、修好后变绿")
        return 0
    print("❌ 阳性对照不成立")
    return 1


if __name__ == "__main__":
    sys.exit(main())
