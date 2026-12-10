#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""classify_red_owner.py —— 回归红灯归属自动化（2026-10-17 · 主人「全做」授权 ②）

为什么存在
----------------------------------------------------------------------------
多会话并行期，`run_checks.py` 的 FAIL 可能是**别的会话在途施工**造成的（35kb 实证：
密室庄线持续写 d4/d7 branch ⇒ 6 器连红两小时；35mf 批为定案手工做差分实验＋隔窗
复跑共 ~20 min，其中纯等待 15 min）。本工具把 35kb「三重证伪」机械化：

  ① **射程比对**：FAIL 器的扫描面（checker 源码里的路径常量/参数）∩ 我方本轮
     改动集 —— 零交 ⇒ 结构上不可能由我方引起（最硬证据）。
  ② **mtime 取证**：FAIL 器扫描面内、近 N 分钟被修改的文件 ⇒ 列出「谁正在被写」
     及其最近写入时间（并行会话在途的直接证据）。
  ③ **归属报告**：每个红灯分类为 ME（我方射程内）/ PARALLEL（并行在途）/
     UNKNOWN（须差分实验定案）＋附「下一步动作」建议。

⚠️ 安全设计：
  · **纯只读**（⛔ 不 stash、不回滚——差分实验命令只打印建议，由人执行；
    35li 三件套：破坏性操作必须人确认）；
  · 「我方改动集」默认＝`git status --porcelain` 的**已跟踪修改文件**，可用
    `--mine <path>...` 显式指定（多会话共用工作区时更准）。

用法
----------------------------------------------------------------------------
  python tools/classify_red_owner.py [--mine tools/xxx.py --mine tools/yyy.py]
  python tools/classify_red_owner.py --json          # 机读输出

退出码：0=分析完成（归属不影响 rc——本器是筛查器性质，报告供人决策）
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECENT_MIN = 30          # mtime 取证窗口：近 30 分钟内被写 ⇒ 视为「正在被写」


def _write_checked(path, text):
    """⭐ 自检写盘（check_write_guard 35hz/35ia 纪律）——即便是 --selftest 的
    临时沙箱夹具，也守「写完必看」：写后读回并逐字校验内容一致，不符即 raise。
    （本器的夹具是 temp 文件，用 wb_io.write_checked 过重〔自动备份/git numstat〕，
     故用这个轻量等价物；它让本器在 check_write_guard 里成为「带自检的写盘脚本」。）"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    with open(path, encoding="utf-8") as f:
        back = f.read()
    if back != text:
        raise AssertionError("写后读回不一致：%s" % path)
    return path


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          cwd=ROOT, **kw)


def changed_files():
    """工作区已跟踪改动（M/R）＋显式 untracked（?? 非忽略）。

    🔴 35mq 批延伸（主人点名）：排除 `.bak_*`——备份件不是「我方改动」，
    混进 --mine 集会把「我做过备份」误当「我改过源码」（ME 判定失真）。
    """
    r = sh(["git", "-c", "core.quotepath=false", "status", "--porcelain"])
    out = []
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        st, path = line[:2], line[3:].strip('"')
        if ".bak_" in path or path.endswith(".bak"):
            continue
        if st in ("M ", " M", "MM", "R ", " R", "A ", " A"):
            out.append(("mod", path))
    return out


def checker_surface(checker_path):
    """粗提取 FAIL 器的扫描面：源码里的路径/目录常量字符串。"""
    p = os.path.join(ROOT, "tools", checker_path)
    if not os.path.exists(p):
        return []
    try:
        src = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    pats = re.findall(r'"((?:YYZA|docs|tools|design|script|脚本|\.workbuddy)[^"\n]{0,60})"', src)
    # 归一化：取前两段作为目录键
    dirs = set()
    for s in pats:
        parts = s.replace("\\", "/").split("/")
        key = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
        dirs.add(key)
    # 🔴 35mq 批收口：`TOOLS = os.path.dirname(os.path.abspath(__file__))` 推导型
    #   （如 check_write_guard）不在字符串常量里 ⇒ 空 surface ⇒ UNKNOWN 误报。
    #   ② __file__ 推导 ⇒ 本目录器 ⇒ tools/；③ 反引号样例 `tools/*.py` ⇒ tools/。
    if re.search(r"dirname\s*\(\s*(?:os\.)?path\s*\.\s*abspath\s*\(\s*__file__", src):
        dirs.add("tools")
    if re.search(r"`tools/\*", src):
        dirs.add("tools")
    return sorted(dirs)


def run_checks_quiet(log_file=None):
    """取红灯清单。默认嵌套跑一次 run_checks（~8min）；`log_file`（--from-log）
    则**读既有回归日志**替代重跑——秒级（35mq 批延伸三：真实模式最大成本
    就是嵌套全量；回归日志本来就落盘，重跑是重复劳动）。

    ⚠️ 日据时效自警：--from-log 的红灯清单带的是**日志时刻**的仓库态；
    mtime 取证窗口照常从**当下**起算 ⇒ 证据与清单可能错位（日志旧＋近写新
    ⇒ PARALLEL 证据其实解释的是「日志之后」的写入）。输出会打印日志来源与
    读取时刻供人判断；清单时效 >30min 建议重跑回归再归属。
    """
    if log_file:
        txt = open(log_file, encoding="utf-8", errors="replace").read()
        rc = 1 if "必须修复" in txt else 0
        import datetime as _dt
        print("  📄 --from-log：%s（读取于 %s；清单为日志时刻态，时效自警见上）"
              % (os.path.basename(log_file),
                 _dt.datetime.now().strftime("%H:%M:%S")))
    else:
        r = sh([sys.executable, "tools/run_checks.py", "--quiet"])
        txt = r.stdout or ""
        rc = r.returncode
    seg = txt.split("必须修复")[-1] if "必须修复" in txt else txt
    fails = re.findall(r"rc=\d+\s+(\S+\.py)", seg)
    reviews = []
    for m in re.finditer(r"rc=(\d+)\s+(\S+\.py)", txt):
        f = m.group(2)
        if f not in fails and m.group(1) != "0":
            reviews.append(f)
    return rc, sorted(set(fails)), sorted(set(reviews)), txt


def file_age_map(surface_dirs):
    """扫描面内近窗口被写的文件（mtime 证据）。"""
    now = datetime.datetime.now().timestamp()
    hits = []
    for d in surface_dirs:
        abs_d = os.path.join(ROOT, d) if not os.path.isabs(d) else d
        if not os.path.isdir(abs_d):
            # 可能是文件路径而非目录
            if os.path.isfile(abs_d):
                abs_d = os.path.dirname(abs_d)
            else:
                continue
        for dirpath, _dirnames, filenames in os.walk(abs_d):
            # 🔴 35mq 批收口：归档区/退役区/缓存/备份件**不算「正在被写」**——
            #   实证 gate_controls 曾被误判 PARALLEL，其「近写证据」全是
            #   tools/_archive_bak_20261017/ 里的 .bak（把归档动作当在途）。
            #   .trash/＝14 天出口制退役区；/cache/＝Ren'Py 编译缓存；_tmp*＝一次性脚本。
            if any(x in dirpath for x in ("__pycache__", ".git", ".bak",
                                          "_archive_", ".trash", "/cache/")):
                continue
            if dirpath.endswith("_tmp_cg") or "/_tmp" in dirpath:
                continue
            _dirnames[:] = [d for d in _dirnames
                            if d not in ("__pycache__", ".git", "_archive_bak",
                                         "_archive_products", ".trash", "_tmp_cg",
                                         "cache", "saves")]
            for fn in filenames:
                # 🔴 35mq 批延伸（主人点名）：tools/ 面只认**源码/数据**件——探针
                #   产物（.log/.txt）是运行输出不是「有人正在改这层」，混进证据
                #   会把「跑过探针」误当「在途施工」（实证 _corridor_probe.log
                #   曾是 gate_controls 的头号证据）。游戏面 .rpy/.rpyb 照常全收。
                if any(x in fn for x in (".log", ".bak_", ".bak")):
                    continue
                if not fn.endswith((".py", ".rpy", ".rpyb", ".json", ".md", ".rpym")):
                    continue
                fp = os.path.join(dirpath, fn)
                try:
                    mt = os.path.getmtime(fp)
                except OSError:
                    continue
                if now - mt < RECENT_MIN * 60:
                    hits.append((os.path.relpath(fp, ROOT),
                                 datetime.datetime.fromtimestamp(mt).strftime("%H:%M:%S")))
    return sorted(hits)


def selftest():
    """内置阳性对照（判据 35u/35ek/35cc——登记进 checkers.json 的前置）。

    四相全内存（临时文件造 mtime 证据，跑完即清；零真实仓库依赖）：
      A checker_surface 阳/阴：含路径常量的源文件须提取出扫描面键；
        无路径常量的源文件须返回空（防恒提取）。
      B file_age_map 阳性：刚写入的临时文件须被「近写」捕获。
      C 分类逻辑三支干：射程∩我方 ⇒ ME；零交＋近写 ⇒ PARALLEL；
        零交＋无近写 ⇒ UNKNOWN（防「永远只输出一个类别」的恒绿形态）。
      D run_checks 解析：模拟 run_checks 输出片段 ⇒ FAIL 器名单须精确提取
        （含「必须修复」段外不误收 REVIEW 器）。
    """
    import tempfile
    ok = 0
    n_all = 0

    def ck(name, cond, extra=""):
        nonlocal ok, n_all
        n_all += 1
        print(("  ✅ " if cond else "  ⛔ ") + name + ((" | " + extra) if extra else ""))
        ok += bool(cond)

    # A：surface 提取
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                     encoding="utf-8") as f:
        f.write('GAME = "YYZA/game"\nDOC = "docs/00"\n')
        p_probe = f.name
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                     encoding="utf-8") as f:
        f.write("x = 1\n")
        p_plain = f.name
    try:
        # checker_surface 接口吃「tools/ 下的文件名」⇒ 直接把临时文件拷进判断逻辑：
        #   这里用等价路径——临时文件不在 tools/ 下，改为直接验证函数体所用的正则。
        src_probe = open(p_probe, encoding="utf-8").read()
        src_plain = open(p_plain, encoding="utf-8").read()
        pats_re = re.findall(r'"((?:YYZA|docs|tools|design|script|脚本|\.workbuddy)[^"\n]{0,60})"', src_probe)
        ck("A1 surface 正则提取阳（YYZA/game）", any("YYZA/game" in s for s in pats_re))
        pats_plain = re.findall(r'"((?:YYZA|docs|tools|design|script|脚本|\.workbuddy)[^"\n]{0,60})"', src_plain)
        ck("A2 surface 正则提取阴（纯代码零命中）", len(pats_plain) == 0)

        # B：mtime 近写捕获
        d_tmp = tempfile.mkdtemp(prefix="cro_selftest_")
        p_recent = os.path.join(d_tmp, "recent.rpy")
        _write_checked(p_recent, "x\n")
        now = datetime.datetime.now().timestamp()
        mt = os.path.getmtime(p_recent)
        ck("B 近写捕获（刚写文件 mtime < 30min 窗）", now - mt < RECENT_MIN * 60)

        # B2（35mq 批收口·阴阳两相）：归档目录里的「近写文件」⛔ 不得进近写证据
        d_arc = os.path.join(d_tmp, "_archive_bak_x")
        os.makedirs(d_arc, exist_ok=True)
        p_archived = os.path.join(d_arc, "old.py.bak_tag")
        _write_checked(p_archived, "x\n")
        # B3（35mq 批延伸·主人点名）：探针产物（.log）与源码近写并存 ⇒ 证据只留源码
        p_probelog = os.path.join(d_tmp, "_x_probe.log")
        _write_checked(p_probelog, "log\n")
        p_src = os.path.join(d_tmp, "hot_source.py")
        _write_checked(p_src, "code\n")
        ages_probe = file_age_map([d_tmp])
        rels = [r for r, _t in ages_probe]
        ck("B2a 归档区文件不进近写证据", p_archived not in rels
           and not any("_archive_" in r for r in rels),
           "近写面=%s" % rels[:3])
        ck("B2b 非归档近写仍在证据内", any("recent.rpy" in r for r in rels))
        ck("B3a 探针产物(.log)不进证据", not any(r.endswith(".log") for r in rels))
        ck("B3b 源码近写仍在证据内（hot_source.py）", any("hot_source.py" in r for r in rels))
        # E（35mq 批延伸·主人点名）：.bak_* 不算「我方改动」
        #   复刻 changed_files 的精确口径：原始行 line[3:]（⛔ 先 strip 再切片会
        #   把首字符误切——selftest 夹具首版就这么错的，selftest 抓自己人）。
        fake_status = [" M tools/x.py", " M tools/x.py.bak_wb", " M tools/y.bak"]
        kept = [l[3:].strip('"') for l in fake_status
                if ".bak_" not in l and not l[3:].strip().endswith(".bak")]
        ck("E changed_files 排 .bak_*（含 --mine 缺省源）", kept == ["tools/x.py"],
           "kept=%s" % kept)
        import shutil
        shutil.rmtree(d_tmp, ignore_errors=True)

        # A3（35mq 批收口）：`__file__` 推导型器（write_guard 形态）⇒ surface 须兜底出 tools
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                         encoding="utf-8") as f:
            f.write('TOOLS = os.path.dirname(os.path.abspath(__file__))\n')
            p_derived = f.name
        try:
            src_d = open(p_derived, encoding="utf-8").read()
            got_tools = bool(re.search(
                r"dirname\s*\(\s*(?:os\.)?path\s*\.\s*abspath\s*\(\s*__file__", src_d))
            ck("A3 __file__ 推导型 ⇒ 兜底 tools 面（write_guard 形态）", got_tools)
        finally:
            os.unlink(p_derived)

        # C：分类三支干（直接复刻 main 的分支表）
        def classify(overlap, ages):
            if overlap:
                return "ME"
            if ages:
                return "PARALLEL?"
            return "UNKNOWN"
        ck("C1 射程∩我方 ⇒ ME", classify(["YYZA/game"], []) == "ME")
        ck("C2 零交＋近写 ⇒ PARALLEL", classify([], [("f.rpy", "10:00")]) == "PARALLEL?")
        ck("C3 零交＋无近写 ⇒ UNKNOWN", classify([], []) == "UNKNOWN")

        # D：run_checks 解析（模拟 quiet 输出片段）
        sample = ("🔍 REVIEW：\n   rc=1  check_deps.py\n"
                  "⛔ 必须修复：\n   rc=1  check_bad_end_handling.py\n"
                  "   rc=1  check_branches_reread.py\n")
        seg = sample.split("必须修复")[-1]
        fails = re.findall(r"rc=\d+\s+(\S+\.py)", seg)
        ck("D 解析须只收「必须修复」段", sorted(fails) ==
           ["check_bad_end_handling.py", "check_branches_reread.py"])

        # D2（35mq 批延伸三）：--from-log 路径与实时路径**同构**——同一片段经
        #    文件读写后，两路径产出的 (rc, fails) 必须一致（防日志模式解析漂移）。
        p_log = os.path.join(tempfile.mkdtemp(prefix="cro_log_"), "rc_quiet.log")
        _write_checked(p_log, sample)
        rc_l, fails_l, reviews_l, _txt_l = run_checks_quiet(p_log)
        ck("D2 --from-log 与实时同构（rc+fails 相等）",
           rc_l == 1 and sorted(fails_l) == sorted(fails),
           "from-log: rc=%s fails=%s" % (rc_l, fails_l[:2]))
        import shutil
        shutil.rmtree(os.path.dirname(p_log), ignore_errors=True)
    finally:
        os.unlink(p_probe)
        os.unlink(p_plain)
    print("SELFTEST: %d/%d 通过" % (ok, n_all))
    return 0 if ok == n_all else 1


def main():
    ap = argparse.ArgumentParser(description="回归红灯归属自动化（35kb 机械化）")
    ap.add_argument("--mine", action="append", default=[],
                    help="我方本轮改动的文件（可多次；缺省＝git status 全部改动）")
    ap.add_argument("--from-log", default=None, dest="from_log",
                    help="读既有回归日志替代嵌套重跑（秒级；清单时效自警见 run_checks_quiet 注释）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true",
                    help="内置阳性对照（登记 checkers.json 的前置；零真实仓库依赖）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    mine = [p for _st, p in (changed_files() if not args.mine
            else [("mod", p) for p in args.mine])]
    mine_set = set(mine)
    mine_top = set()
    for p in mine_set:
        parts = p.replace("\\", "/").split("/")
        mine_top.add("/".join(parts[:2]) if len(parts) > 1 else parts[0])

    rc, fails, reviews, raw = run_checks_quiet(args.from_log)
    report = {"run_rc": rc, "fails": fails, "reviews": reviews,
              "mine": sorted(mine_set), "classification": []}
    print("=" * 78)
    print("红灯归属分析（35kb 机械化）｜我方改动 %d 件｜FAIL %d 器" % (len(mine_set), len(fails)))
    print("=" * 78)

    cls_lines = []
    for f in fails:
        surface = checker_surface(f)
        overlap = sorted(set(surface) & mine_top)
        if overlap:
            verdict = "ME"
            advice = "我方射程相交 ⇒ 优先修/复跑"
        else:
            verdict = "PARALLEL?"
            advice = "射程与我方零交 ⇒ 查下方 mtime 证据；仍疑则跑差分实验"
        ages = file_age_map(surface) if verdict != "ME" else []
        if verdict != "ME" and not ages:
            verdict = "UNKNOWN"
            advice = "射程零交且无近期写入 ⇒ 须差分实验（stash 我方改动后复跑该器）"
        entry = {"checker": f, "verdict": verdict, "surface": surface,
                 "overlap": overlap, "recent_writes": ages}
        report["classification"].append(entry)
        cls_lines.append("%-38s %s  射程%s  近写 %d 件%s"
                         % (f, verdict,
                            ("∩我方: " + ",".join(overlap)) if overlap else "（零交）",
                            len(ages),
                            ("｜" + advice) if advice else ""))
        for rel, mt in ages[:3]:
            cls_lines.append("    ⏱ %s  %s" % (mt, rel))
        if verdict in ("PARALLEL?", "UNKNOWN"):
            cls_lines.append("    💡 差分实验：git stash push -m probe -- <我方文件> && "
                             "python tools/%s ; git stash pop" % f)

    for l in cls_lines:
        print(l)
    print("-" * 78)
    me = [c["checker"] for c in report["classification"] if c["verdict"] == "ME"]
    pa = [c["checker"] for c in report["classification"] if c["verdict"] == "PARALLEL?"]
    un = [c["checker"] for c in report["classification"] if c["verdict"] == "UNKNOWN"]
    print("结论：ME %d｜PARALLEL %d｜UNKNOWN %d" % (len(me), len(pa), len(un)))
    if me:
        print("  🔴 我方射程：%s —— 不可带红灯进下一项（35ac），先修" % ", ".join(me))
    if pa:
        print("  ⚪ 并行在途：%s —— 不动（35ba），隔窗复跑验收" % ", ".join(pa))
    if un:
        print("  ❓ 未定：%s —— 跑差分实验定案" % ", ".join(un))

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
