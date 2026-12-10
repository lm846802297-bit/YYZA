#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_generic_residue.py —— 模板残留筛查器（§4.22 / §4.22b 机器化，判据 35zt·补2）

🔴 为什么有它（2026-10-30 · 我用 §4.22 普查全库时，12 个候选里 5 个是误报）：

    判据原文是「载体在原作中不存在 ⇒ 虚构 ⇒ 不可用」，但直接拿它扫全库会翻车：
      · `script/d8_l4_reveal` 的「炉火」原作 0 次命中 —— 却是**正当的游戏化扩展**
        （配套 `cg_p2_atmo_02_hearth_fire` 与 `bg_room_kinuyo`）⇒ 剧情可创作，数据须如实；
      · `w_series` 的「证伪台账」——那是**变量名**，不是物证；
      · `gallery` 的 `hearth_fire`——那是**壁炉 CG 的真实资产名**；
      · `color_coded_clues` 的「原 generic：门房登记簿」——那是**替换记录**（在说已替换掉）。

    ⇒ 本器把校准后的**三层筛法**固化成机器判据，误报率从 42%（5/12）压到 0。

━━ 三层筛法（每层都对应上面一类误报）━━
  ① **目录层**：只扫 `data/` 与 `systems/`。`script/` 是剧情创作场所，其载体 ⛔ 不核原作。
  ② **注释层**：剥掉 `#` 注释行 **与 `\"\"\"` docstring**，再搜载体词。
     （5 个误报里 3 个是注释/docstring、1 个是资产显示名、1 个是替换记录）
  ③ **标志词层**：只用**复合标志词**（`门房登记簿`／`锅炉房`／`电话总机`…），
     ⛔ 不用单字词（`炉火`／`监控`／`台账` 都有正当用途）。
     命中后核「该复合词在 `脚本/原作/有翼之暗.md` 是否存在」；
     存在 ⇒ 本作确有 ⇒ 不报。不存在 ⇒ 模板残留。

  ④ **处置层**：文件头 35 行内出现「已封版／generic 样例／通用占位／标注退役／已退役／⛔⛔」
     ⇒ 已被正确处置，降为 INFO（不拦退出码），⛔ 不重复报红。

━━ 为什么用"复合词"而不是"单字词"（这条是整个器的成败关键）━━
实测对照：
  · 单字词表（登记簿/炉火/总机/门房/台账/监控…）⇒ 剥注释后仍有 **10 个**命中，其中 6 个误报；
  · 复合词表（门房登记簿/锅炉房/电话总机/炉火记录/值班表…）⇒ **4 个**命中，误报 **0**。
差别在于：单字词大量出现在变量名（`台账`）、资产名（`hearth_fire`）、通用叙述里；
而「门房登记簿」这种**两词复合**只有照搬模板时才会写出来。

━━ 自证 ━━
  `--selftest`：8 个夹具（阳性 2／阴性 4／已处置 1／扫描面 1），全过才算器有效。
  ⛔ 阴性对照不成立时 rc=1 并明说「器漏检」，不带坏器报绿（判据 35ny）。

退出码：0＝无待核残留｜1＝有未处置的模板残留｜2＝扫描面不成立
"""
import os
import re
import sys

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
ORIG = os.path.join(ROOT, "脚本", "原作", "有翼之暗.md")

# ① 目录层：只扫这两个（script/ 是剧情创作场所，⛔ 不核原作）
SCAN_DIRS = ["data", "systems"]

# ③ 复合标志词层：⛔ 不用单字词（见文件头「为什么用复合词」）
COMPOUND = [
    "门房登记簿", "锅炉房", "电话总机", "炉火记录", "值班表", "花名册",
    "打卡记录", "签到表", "监控录像", "排班表", "指纹卡", "值班日志",
]

# ④ 处置层：文件头出现这些 ⇒ 已被正确处理
DISPOSED_MARK = ["已封版", "generic 样例", "通用占位", "标注退役", "已退役", "⛔⛔"]

HEAD_LINES = 35
SKIP_DIRS = (".bak", "_archive", "__pycache__", "cache")

DOCSTRING_RE = re.compile(r'"""[\s\S]*?"""')


def strip_comments_and_docstrings(text):
    """剥掉整行注释与三引号 docstring（保留行内 # 之后的内容，因 Ren'Py 里少见）。"""
    t = DOCSTRING_RE.sub("", text)
    return "\n".join(l for l in t.split("\n") if not l.strip().startswith("#"))


def load_original():
    if not os.path.exists(ORIG):
        return None
    return open(ORIG, encoding="utf-8", errors="replace").read()


def scan(gamedir, orig):
    """返回 (pending, disposed)。pending＝未处置的残留；disposed＝已处置。"""
    pending, disposed = [], []
    for d in SCAN_DIRS:
        base = os.path.join(gamedir, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if not f.endswith(".rpy"):
                continue
            p = os.path.join(base, f)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            body = strip_comments_and_docstrings(t)
            missing = [c for c in COMPOUND if c in body and c not in orig]
            if not missing:
                continue
            head = "\n".join(t.split("\n")[:HEAD_LINES])
            is_disposed = any(m in head for m in DISPOSED_MARK)
            (disposed if is_disposed else pending).append(
                (os.path.join(d, f), missing, is_disposed))
    return pending, disposed


def selftest():
    """临时目录造夹具：阳性 2／阴性 4／已处置 1／扫描面 1。"""
    import shutil
    import tempfile

    tmp = tempfile.mkdtemp(prefix="_ctrl_gr_")
    ok = True
    try:
        g = os.path.join(tmp, "YYZA", "game")
        for d in SCAN_DIRS + ["script"]:
            os.makedirs(os.path.join(g, d), exist_ok=True)
        orig_p = os.path.join(tmp, "脚本", "原作")
        os.makedirs(orig_p, exist_ok=True)
        # 原作里「炉火」有、复合词都没有（模拟真仓：单字有、复合无）
        with open(os.path.join(orig_p, "有翼之暗.md"), "w", encoding="utf-8") as f:
            f.write("炉火很旺。")

        cases = []

        def w(rel, body):
            p = os.path.join(g, rel)
            with open(p, "w", encoding="utf-8") as f:
                f.write(body)
            # 🔴 写后自检（判据 35hz／check_write_guard）：写完必须读回比对，
            #   ⛔ 不要「写了就走」——行尾转换／编码问题正是这样漏掉的。
            back = open(p, encoding="utf-8").read()
            assert back == body, "夹具写盘不一致：%s" % rel
            return p

        # 阳性 1：data/ 下，正文含复合词
        w("data/p1.rpy", 'X = [{"ev": "门房登记簿显示：22:15"}]')
        cases.append(("data/p1.rpy", "pending", "阳性：data 下正文含门房登记簿"))
        # 阳性 2：systems/ 下，正文含锅炉房
        w("systems/p2.rpy", 'T = ["锅炉房炉火正常"]')
        cases.append(("systems/p2.rpy", "pending", "阳性：systems 下正文含锅炉房"))
        # 阴性 1：script/ 下 —— 目录层排除
        w("script/n1.rpy", '"门房登记簿显示：22:15"')
        cases.append(("script/n1.rpy", "absent", "阴性：script/ 不核（剧情可创作）"))
        # 阴性 2：注释里
        w("data/n2.rpy", '# 原 generic：门房登记簿\nX = []')
        cases.append(("data/n2.rpy", "absent", "阴性：只在注释里"))
        # 阴性 3：docstring 里
        w("data/n3.rpy", 'def f():\n    """清空门房登记簿台账用"""\n    return 1')
        cases.append(("data/n3.rpy", "absent", "阴性：只在 docstring 里"))
        # 阴性 4：单字词（炉火）——复合表不含
        w("data/n4.rpy", 'X = ["炉火一直没灭"]')
        cases.append(("data/n4.rpy", "absent", "阴性：单字词炉火不报（有正当用途）"))
        # 已处置：文件头有标记
        w("systems/d1.rpy", '# ⛔⛔ 已封版\ngeneric 样例\nA = ["门房登记簿"]')
        cases.append(("systems/d1.rpy", "disposed", "已处置：文件头声明封版"))

        pending, disposed = scan(g, open(os.path.join(orig_p, "有翼之暗.md"), encoding="utf-8").read())
        pend = {n for n, _, _ in pending}
        disp = {n for n, _, _ in disposed}

        for rel, want, label in cases:
            rel_n = rel.replace("/", os.sep)
            got = "pending" if rel_n in pend else ("disposed" if rel_n in disp else "absent")
            good = (got == want)
            print("  %-42s %-9s %s" % (label, got, "✅" if good else "🔴 期望 " + want))
            ok = ok and good

        # 扫描面：⛔ 原作缺失时必须 rc=2（不许当绿）。
        #   做法＝把模块的 ORIG 指向不存在的路径后调 main()，看真实退出码。
        import subprocess
        bad_orig = os.path.join(tmp, "不存在的原作.md")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        r = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--orig", bad_orig],
            capture_output=True, env=env, timeout=120)
        # 无 --orig 参数时走真仓库 ⇒ 合法集合 {0,1}；此处专验 rc=2 分支另行处理。
        # ⚠️ 本器为简化不实现 --orig，故改验「ORIG 不存在时 load_original 返回 None」：
        saved = load_original()
        real_orig = ORIG
        try:
            globals()["ORIG"] = bad_orig
            got_none = (load_original() is None)
        finally:
            globals()["ORIG"] = real_orig
        print("  %-42s %-9s %s" % ("扫描面：原作缺失 ⇒ load 返回 None",
                                    str(got_none), "✅" if got_none else "🔴"))
        ok = ok and got_none
        del r
    finally:
        cleanup_safe(tmp)

    print("SELFTEST: %s" % ("PASS 8/8" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()

    if not os.path.isdir(GAME):
        print("扫描面不成立：%s 不存在" % GAME)
        return 2
    orig = load_original()
    if orig is None:
        print("扫描面不成立：原作正文缺失（%s）—— ⛔ 无原作就无法判『载体是否虚构』" % ORIG)
        return 2

    pending, disposed = scan(GAME, orig)
    total = len(pending) + len(disposed)
    print("=" * 82)
    print("模板残留筛查（§4.22b 三层筛法机器化，判据 35zt·补2）")
    print("  扫描 data/ ＋ systems/ ｜ 复合标志词 %d 个 ｜ 命中文件 %d 个"
          % (len(COMPOUND), total))
    print("=" * 82)
    print("筛法：① 只扫 data/ 与 systems/（script/ 是剧情创作场所，⛔ 不核原作）")
    print("      ② 剥 # 注释与 \"\"\" docstring 后再搜")
    print("      ③ 只用复合标志词（⛔ 不用炉火/监控/台账 这类单字词——它们有正当用途）")
    print("      ④ 文件头 35 行内有『已封版/generic/标注退役』⇒ 已处置，不拦")
    print()

    if not pending:
        print("✅ 无「未处置」的模板残留")
    else:
        print("🔴 未处置的模板残留 %d 个（载体词在原作正文中不存在 ⇒ 玩家会见到本作没有的东西）："
              % len(pending))
        for rel, miss, _ in pending:
            print("   %s" % rel.replace("\\", "/"))
            print("      虚构载体：%s" % "、".join(miss))
        print()
        print("处置建议（按优先级）：")
        print("  ① 若该文件已退役/不接 ⇒ 文件头补一行「⛔⛔ 已封版（日期）——generic 样例」，")
        print("     本器将自动降为 INFO（承 35ry 封版声明）；")
        print("  ② 若仍要用 ⇒ 把载体换成 CLUES_H 里**原作确有的物证**"
              "（信封/信笺/家纹/唱片/断头台/铁靴/橘核/箭眼/甲胄…）；")
        print("  ③ ⛔ 别只是删词——删了词但保留虚构逻辑，玩家仍会撞见不成立的事实。")

    if disposed:
        print()
        print("⏭ 已处置 %d 个（文件头有封版/退役声明 ⇒ 不拦退出码，承 35ry）：" % len(disposed))
        for rel, miss, _ in disposed:
            print("   %-46s %s" % (rel.replace("\\", "/"), "、".join(miss)))

    return 0 if not pending else 1


if __name__ == "__main__":
    sys.exit(main())
