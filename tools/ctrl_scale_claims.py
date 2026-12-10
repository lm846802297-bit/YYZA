#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_scale_claims.py —— **阳性对照**：tools/check_scale_claims.py（C 项筛查器）

⛔ 文件名**故意不带 `check_` 前缀**（判据 35uy）：本文件不是回归里的检查器，
   而是「证明那个检查器真的会红、也真的不乱红」的对照。带 `check_` 会被一键回归当门禁跑。

【做法】在 `%TEMP%` 下自建夹具（⛔ 不在 `tools/` 留任何夹具/产物），
   调 `check_scale_claims.py --root <夹具>`，断言三件事：

  ① **阳性 100% 命中**（6 例）：覆盖全部五种量词档 ＋ 真命中形态复刻
       pos01 真命中复刻          `103 个 systems ／ 约 88,219 行` ＋「实测规模」
       pos02 千分位·行           `工程规模：合计 6,200 行`
       pos03 句                  `全库台词总计 2,400 句`
       pos04 万行                `全项目体量约 1.8 万行`
       pos05 小时                `全项目工作量合计 120 小时`
       pos06 个（阈值边界 100）  `全库 100 个检查器`
     ⇒ 任一漏报 ⇒ 该档阈值/正则坏了（尤其 pos06：100 是 `≥` 不是 `>`）。

  ② **阴性 0 假报**（7 例）：五种「合规但像命中」形态 ＋ 局部计数 ＋ 阈值下界
       neg01 原作引用基线        大数字 8790 行，但**无规模词** ⇒ 不是规模断言
       neg02 单篇行数（真形态）  变更表行（`|` 开头＋日期）里的 5,114／5,685 行
                                 ——**含「全库」「合计」**，靠**行级排除**才不报（最硬的一例）
       neg03 工时估算            `预计 35-40 小时`，无规模词
       neg04 历史快照            `当时 11,568 行`，无规模词
       neg05 单批统计            `104 个 label`，无规模词
       neg06 局部计数            某批 66 个文件（< 100 阈值）
       neg07 阈值下界            4,999 行／1,999 句／99 个／23 小时，四条都差一点

  ③ **退出码契约**（仓内习惯 0/1/2）：
       全夹具          ⇒ rc=1（有候选）＋ 候选正好只落在 pos 上
       只放阴性夹具    ⇒ rc=0（PASS，无候选）
       空目录          ⇒ rc=2（射程为空，⛔ 不算通过）

  ④ **白名单匹配/失效**（v3 补 · 主人 m00625 第②条）：直接 import `scan()` 传白名单表——
       命中条目 ⇒ 候选移入「放行」；一条匹配不到的条目 ⇒ 必须进「失效」并在真仓里计入 rc=1
       （⛔ 白名单烂掉＝恒绿风险，本对照盯它）。
  ⑤ **射程 .rpy/.py**：脚本 docstring／注释里的规模断言也必须被扫到（v3 第③条）。
  ⑥ **自身排除**：`SELF_SKIP`（本器／对照／白名单文件）不许进真仓扫描面——
       否则器会用自己的假数字给自己造候选。
  ⑦ **真仓白名单不许失效**：每跑一次就验一遍 38 条是否仍全部命中真实行。
  ⑧ **白名单老化**（主人 m00732 第①②条）：造 3 条临时白名单（checked=2020／今天／缺失）
       ⇒ `allow_status()` 必须给出「条目 3 · 失效 1（文件缺）· 超期 2（过期＋缺 checked）」；
       另验真仓 38 条 file-level 失效 0。

⚠️ 已知口径取舍（如实披露，⛔ 不是「已覆盖」）：
   · neg03/04/05 在真实仓里**仍会被报**——那几行真形态带着「总计／合计」，
     字面同时满足三条件（仓内实测：工时估算 2 条、P0 快照 2 条、单批 label 2 条）。
     本对照只证明「**没有规模词就不是规模断言**」这条界线是真的，不假装那些行不报。
     ⇒ v3 起这些已逐条人工判定并登记进 `tools/scale_claims_allow.json`（38 条）。
   · neg02 是真形态（含规模词）被行级排除拦下的例子 ⇒ 这条排除必须一直有对照。
   · 白名单登记的是**判定当时**的读数（本身是快照）；某行被编辑 ⇒ 条目失效 ⇒ rc=1 逼重判。

退出码：0＝三组断言全部成立 ｜ 1＝有断言失败（逐条点名哪条错了）。
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_scale_claims.py")
SEP = "=" * 88

# ── 阳性夹具：每条都应被报出来（覆盖五种量词档 ＋ 真命中复刻）──
POS_CASES = [
    ("pos01", "真命中复刻·行/个",
     "> 📊 **实测规模**：`YYZA/game/systems/` **103 个 systems ／ 剧本＋系统 258 个／约 88,219 行**"),
    ("pos02", "千分位·行",
     "本工程规模：合计 6,200 行（含探针脚本）"),
    ("pos03", "句",
     "全库台词总计 2,400 句（其中 script 占 1,800 句）"),
    ("pos04", "万行",
     "全项目体量约 1.8 万行（目标带 1.2–1.8 万行）"),
    ("pos05", "小时",
     "全项目工作量合计 120 小时（含调试与配音）"),
    ("pos06", "个·阈值边界 100",
     "全库 100 个检查器登记在册"),
]

# ── 阴性夹具：每条都⛔不该被报（合规但像命中的五种形态 ＋ 局部计数 ＋ 阈值下界）──
NEG_CASES = [
    ("neg01", "原作引用基线（大数字·无规模词）",
     "**外部件**：`脚本/原作/有翼之暗.md`（原作全文 8790 行 md）· 其余见说明手册"),
    ("neg02", "单篇行数（真形态·含全库/合计·变更表行）",
     "| 2026-10-15 | 批 4 收官·第十五章落盘 `script/nohu_ch15.rpy`（5,114 行）｜全库合计 5,685 行 |"),
    ("neg03", "工时估算（无规模词）",
     "- P4 手帐推理链：预计 35-40 小时（单独排期）"),
    ("neg04", "历史快照（无规模词）",
     "> 历史快照（2026-09-17 复核）：当时 11,568 行，另有 12,000 行未收口"),
    ("neg05", "单批统计（无规模词）",
     "单批统计：104 个 label ／ 28 个 menu ／ 5 处 `full_restart`"),
    ("neg06", "局部计数（低于阈值）",
     "本批 66 个文件纳入复核"),
    ("neg07", "阈值下界（四条都差一点）",
     "全库 4,999 行；总计 1,999 句；合计 99 个；全库 23 小时"),
]

RE_CAND = re.compile(r"^\s+(\S+?\.(?:md|rpy|py)):(\d+) \|", re.M)

# ── 射程夹具（v3 扩到 .rpy/.py）：脚本里的规模断言也必须被扫到 ──
EXT_CASES = [
    ("ext01", "脚本射程·py docstring", "code/claim.py",
     "# 全库 345 个 .rpy ⇒ 4 命中（2026-10 实测，历史读数）"),
    ("ext02", "脚本射程·rpy 注释", "code/claim.rpy",
     "# 本模块合计 6,300 行（旧读数，待复测）"),
]

# ── 白名单断言（v3 补 · 主人 m00625 第②条）：匹配 / 失效 / 不掩护 ──
ALLOW_OK = {"file": "allowme.md", "contains": "全库 512 个 .rpy", "form": "④", "why": "对照用"}
ALLOW_STALE = {"file": "gone.md", "contains": "这一行已经不存在了", "form": "④", "why": "对照用"}


def load_checker():
    """按路径 import 被验检查器（测 scan() 的白名单返回值，subprocess 拿不到）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_csc_under_test", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_lines(path, lines):
    """写夹具文本：UTF-8 无 BOM、LF（⛔ 用 io.open(newline="")）。"""
    d = io.open(path, "w", encoding="utf-8", newline="\n")
    d.write("\n".join(lines) + "\n")
    d.close()


def build_fixtures(base):
    """建 <base>/pos/*.md 与 <base>/neg/*.md，返回 (pos_dir, neg_dir)。"""
    pos_dir = os.path.join(base, "pos")
    neg_dir = os.path.join(base, "neg")
    for d in (pos_dir, neg_dir):
        if not os.path.isdir(d):
            os.makedirs(d)
    for name, _why, line in POS_CASES:
        write_lines(os.path.join(pos_dir, name + ".md"), ["# 阳性夹具 " + name, "", line])
    for name, _why, line in NEG_CASES:
        write_lines(os.path.join(neg_dir, name + ".md"), ["# 阴性夹具 " + name, "", line])
    return pos_dir, neg_dir


def run_checker(root):
    """跑检查器，返回 (rc, stdout)。子进程必须显式 UTF-8（判据 35hk）。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run([sys.executable, CHECKER, "--root", root],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    return proc.returncode, (proc.stdout or "")


def cand_files(out):
    """从候选行里取文件名集合（形如 `     pos/pos01.md:3 | 103 个 …`）。"""
    return {m.group(1) for m in RE_CAND.finditer(out)}


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0

    if not os.path.exists(CHECKER):
        print("❌ 被验检查器不存在：%s" % CHECKER)
        return 1

    base = tempfile.mkdtemp(prefix="ctrl_scale_claims_")
    bad = []
    try:
        pos_dir, neg_dir = build_fixtures(base)

        print(SEP)
        print("阳性对照：check_scale_claims.py（C 项筛查器）")
        print(SEP)
        print("夹具目录：%s（%d 阳性 ＋ %d 阴性，跑完即删）"
              % (base, len(POS_CASES), len(NEG_CASES)))

        # ── ① 全夹具：rc 必须 =1，候选必须恰好覆盖全部阳性、0 个阴性 ──
        rc, out = run_checker(base)
        got = cand_files(out)
        hit = []
        miss = []
        for name, why, _line in POS_CASES:
            rel = "pos/%s.md" % name
            (hit if rel in got else miss).append((name, why, rel))
        fakes = []
        for name, why, _line in NEG_CASES:
            rel = "neg/%s.md" % name
            if rel in got:
                fakes.append((name, why, rel))

        print("\n[① 全夹具] rc=%d（期望 1）｜候选落在 %d 个夹具上" % (rc, len(got)))
        for name, why, rel in hit:
            print("   ✅ %s 命中（%s）" % (name, why))
        for name, why, rel in miss:
            print("   ⛔ %s **漏报**（%s）⇒ 该量词档阈值/正则坏了" % (name, why))
        for name, why, rel in fakes:
            print("   ⛔ %s **假报**（%s）⇒ 排除面或规模词判据太宽" % (name, why))

        print("\n   读数：阳性 %d/%d 命中 ｜ 阴性 %d/%d 假报"
              % (len(hit), len(POS_CASES), len(fakes), len(NEG_CASES)))
        if rc != 1:
            print("   ⛔ 退出码错：全夹具应 rc=1（有候选），实测 rc=%d" % rc)
            bad.append("rc(全夹具)")
        if miss:
            bad.append("漏报 %d 条" % len(miss))
        if fakes:
            bad.append("假报 %d 条" % len(fakes))

        # ── ② 只放阴性夹具：必须 rc=0 且 0 候选（证明「不报」不是靠运气）──
        rc2, out2 = run_checker(neg_dir)
        got2 = cand_files(out2)
        print("\n[② 纯阴性目录] rc=%d（期望 0）｜候选 %d 条（期望 0）" % (rc2, len(got2)))
        if got2:
            for rel in sorted(got2):
                print("   ⛔ 假报：%s" % rel)
        if rc2 != 0 or got2:
            bad.append("纯阴性 rc=%d/候选 %d" % (rc2, len(got2)))

        # ── ③ 空目录：必须 rc=2（射程为空，⛔ 不算通过）──
        empty = os.path.join(base, "empty")
        os.makedirs(empty)
        rc3, out3 = run_checker(empty)
        print("\n[③ 空目录] rc=%d（期望 2 · 射程为空不算通过）" % rc3)
        if rc3 != 2:
            print("   ⛔ 退出码错：空目录应 rc=2，实测 rc=%d" % rc3)
            bad.append("rc(空目录)")

        # ── ④ 白名单：命中的候选必须移出候选、且条目不可失效 ──
        mod = load_checker()
        adir = os.path.join(base, "allow")
        os.makedirs(adir)
        write_lines(os.path.join(adir, "allowme.md"),
                    ["# 白名单对照", "", "扫描面：全库 512 个 .rpy（已人工判合规）"])
        c_ok, _n1, _s1, a_ok, st_ok = mod.scan(adir, [ALLOW_OK, ALLOW_STALE])
        print("\n[④ 白名单] 候选 %d（期望 0）｜放行 %d（期望 1）｜失效 %d（期望 1）"
              % (len(c_ok), len(a_ok), len(st_ok)))
        if len(c_ok) != 0 or len(a_ok) != 1 or len(st_ok) != 1:
            print("   ⛔ 白名单逻辑错：命中项没被放行，或失效条目没被抓出来"
                  "（⛔ 白名单烂掉＝恒绿风险）")
            bad.append("白名单匹配/失效")

        # ── ⑤ 射程：.py / .rpy 里的规模断言必须被扫到 ──
        cdir = os.path.join(base, "code")
        os.makedirs(cdir)
        for _name, _why, rel, line in EXT_CASES:
            write_lines(os.path.join(cdir, os.path.basename(rel)),
                        ["# -*- coding: utf-8 -*-", line])
        rc5, out5 = run_checker(cdir)
        got5 = cand_files(out5)
        want5 = {os.path.basename(c[2]) for c in EXT_CASES}
        miss5 = sorted(want5 - got5)
        print("\n[⑤ 射程 .py/.rpy] rc=%d（期望 1）｜命中 %d/%d"
              % (rc5, len(want5) - len(miss5), len(want5)))
        if miss5 or rc5 != 1:
            print("   ⛔ 射程漏：%s（扩射程没生效，或 --root 下按 .md 过滤了）" % (miss5 or "rc 非 1"))
            bad.append("射程 .py/.rpy")

        # ── ⑥ 自身排除：真仓扫描面里不能有检查器/对照/白名单自身 ──
        real_files, _rk = mod.collect_md(mod.ROOT)
        leaked = [f for f in real_files if f in mod.SELF_SKIP]
        print("\n[⑥ 自身排除] 真仓可扫 %d 个文件｜自身夹具泄漏 %d 个（期望 0）"
              % (len(real_files), len(leaked)))
        if leaked:
            print("   ⛔ 夹具文件进了射程：%s（会用自己写的假数字污染候选）" % leaked)
            bad.append("自身排除")

        # ── ⑦ 真仓白名单不许失效（否则等于白名单在掩护旧数字）──
        _c7, _n7, _s7, a7, st7 = mod.scan(mod.ROOT, mod.load_allow())
        print("\n[⑦ 真仓白名单] 放行 %d ｜失效 %d（期望 0）｜真候选 %d" % (len(a7), len(st7), len(_c7)))
        if st7:
            for e in st7[:6]:
                print("   ⛔ 失效条目：[%s] %s ← 「%s」" % (e.get("form", "?"), e["file"],
                                                           e["contains"][:40]))
            bad.append("真仓白名单失效 %d" % len(st7))

        # ── ⑧ 白名单老化：checked 过期/缺失必须被 allow_status 抓到（主人 m00732 第①②条）──
        at = os.path.join(base, "allowtest")
        os.makedirs(os.path.join(at, "tools"))
        os.makedirs(os.path.join(at, "docs"))
        write_lines(os.path.join(at, "docs", "x.md"),
                    ["# 老化对照", "", "扫描面：全库 512 个 .rpy（已判合规）",
                     "另一行：全库 640 个 .rpy（已判合规）"])
        _ap = os.path.join(at, "tools", "allow.json")
        io.open(_ap, "w", encoding="utf-8", newline="\n").write(json.dumps({
            "allow": [
                {"file": "docs/x.md", "contains": "全库 512 个 .rpy", "form": "④",
                 "why": "对照", "checked": "2020-01-01"},
                {"file": "docs/x.md", "contains": "全库 640 个 .rpy", "form": "④",
                 "why": "对照", "checked": __import__("datetime").date.today().isoformat()},
                {"file": "docs/gone.md", "contains": "不存在的片段", "form": "④",
                 "why": "对照（文件缺）"},
            ]}, ensure_ascii=False, indent=2) + "\n")
        tot8, st8, ag8, _o8 = mod.allow_status(_ap, 30)
        print("\n[⑧ 白名单老化] 条目 %d（期望 3）｜失效 %d（期望 1）｜超期 %d（期望 2）"
              % (tot8, len(st8), len(ag8)))
        if (tot8, len(st8), len(ag8)) != (3, 1, 2):
            print("   ⛔ 老化/失效判定错：过期(2020)与缺 checked 都必须算超期，文件缺/片段缺都算失效")
            bad.append("白名单老化")
        tot7r, st7r, _ag7r, _o7r = mod.allow_status(None, 30)
        print("[⑧b 真仓] 条目 %d ｜失效 %d（期望 0）" % (tot7r, len(st7r)))
        if st7r:
            print("   ⛔ 真仓白名单有失效条目：%s" % [e["file"] for e in st7r[:4]])
            bad.append("真仓白名单失效 file-level")

        print("\n" + SEP)
        if bad:
            print("⛔ 对照失败：%s" % "；".join(bad))
            return 1
        print("✅ 对照通过：阳性 %d/%d 命中 ｜ 阴性 0/%d 假报 ｜ 白名单 放行1·失效1·老化2 ｜ "
              "射程 .py/.rpy 命中 ｜ rc 契约 1/0/2 全部成立"
              % (len(hit), len(POS_CASES), len(NEG_CASES)))
        return 0
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(base, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(base))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
