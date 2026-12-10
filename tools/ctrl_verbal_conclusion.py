# -*- coding: utf-8 -*-
"""check_verbal_conclusion.py 的阳性对照（判据 35vm：先证明器能红，再信它的「零」）。

用例：
  A 真实仓库：42 条豁免、候选 0 ⇒ rc=0，且必须打印 NOTE 计数行（供 run_checks 汇总，判据 35vs）
  B 沙箱：造 ≥MIN_FILES 个文件，其中 1 个写「已确认无害」且不在白名单 ⇒ rc=1 并点名该文件
  C 沙箱：同 B 但把 (文件, 措辞) 写进白名单 ⇒ rc=0（证明豁免是**精确匹配**、不是整目录放行）
  D 白名单缺失 ⇒ rc=2（判据 35pd：不知道也判红）
  E 白名单坏 JSON ⇒ rc=2
  F 射程退化（文件数 < MIN_FILES）⇒ rc=2（判据 35ny：0 候选 ≠ 扫了 0 个文件）
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

NL = chr(10)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")            # check_encoding_guard 核 B（判据 35ld）
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(HERE, "check_verbal_conclusion.py")
REAL_ALLOW = os.path.join(HERE, "verbal_conclusion_allowlist.json")

# 🔴 判据 35vl（自己先照做）：被测门禁读 `tools/verbal_conclusion_allowlist.json`（白名单＝唯一外部输入），
#   本对照也用它跑 A 用例 ⇒ 必须显式声明镜像，否则 `check_ctrl_mirror_census.py` 会报「缺镜像」。
MIRROR = ["tools/verbal_conclusion_allowlist.json"]

PASS, FAIL = [], []


def ck(ok, name, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + ((" ｜ " + str(detail)) if detail else ""))


def run(*args):
    p = subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def mkroot(tmp, n_files=120):
    """沙箱：docs/ 下 n 个 .md（够 MIN_FILES），其中一个含目标措辞。"""
    docs = os.path.join(tmp, "docs")
    os.makedirs(docs, exist_ok=True)
    for i in range(n_files - 1):
        with open(os.path.join(docs, "f%03d.md" % i), "w", encoding="utf-8", newline="\n") as f:
            f.write("# 无关文档 %d\n\n正文。\n" % i)
    target = os.path.join(docs, "zz_target.md")
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 目标\n\n这一项已确认无害，可以收尾。\n")
    return tmp


print("【A】真实仓库：42 条豁免、候选 0 ⇒ rc=0 ＋ NOTE 行")
rc, out = run("--root", ROOT, "--allow", REAL_ALLOW)
ck(rc == 0, "A1 真实仓库 rc=0", rc)
ck("NOTE: 口头结论普查" in out and "候选 0 处" in out, "A2 打印 NOTE 计数行",
   [l for l in out.splitlines() if l.startswith("NOTE:")])

tmp = tempfile.mkdtemp(prefix="probe_verbal_")
try:
    print("\n【B】沙箱有 1 处未豁免措辞 ⇒ rc=1 并点名")
    root_b = mkroot(os.path.join(tmp, "b"))
    allow_b = os.path.join(tmp, "allow_b.json")
    with open(allow_b, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"waive": []}, f, ensure_ascii=False)
    rc_b, out_b = run("--root", root_b, "--allow", allow_b)
    ck(rc_b == 1 and "zz_target.md" in out_b and "已确认无害" in out_b, "B1 未豁免措辞被抓",
       rc_b)

    print("\n【C】同 B，但把 (文件, 措辞) 写进白名单 ⇒ rc=0（精确匹配，⛔ 不是整目录放行）")
    allow_c = os.path.join(tmp, "allow_c.json")
    with open(allow_c, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"waive": [{"file": "docs/zz_target.md", "phrase": "已确认无害",
                              "why": "probe：政策声明"}]}, f, ensure_ascii=False)
    rc_c, out_c = run("--root", root_b, "--allow", allow_c)
    ck(rc_c == 0 and "已豁免 1 处" in out_c, "C1 精确匹配的豁免生效", rc_c)

    print("\n【C2】白名单里只写了别的文件 ⇒ 仍须报（证明豁免绑文件，不是绑措辞）")
    allow_c2 = os.path.join(tmp, "allow_c2.json")
    with open(allow_c2, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"waive": [{"file": "docs/other.md", "phrase": "已确认无害", "why": "probe"}]},
                  f, ensure_ascii=False)
    rc_c2, out_c2 = run("--root", root_b, "--allow", allow_c2)
    ck(rc_c2 == 1, "C2 只豁免同措辞的别的文件 ⇒ 仍报候选", rc_c2)

    print("\n【D】白名单缺失 ⇒ rc=2")
    rc_d, out_d = run("--root", root_b, "--allow", os.path.join(tmp, "__no_such__.json"))
    ck(rc_d == 2 and "白名单缺失" in out_d, "D1 白名单缺失 rc=2", rc_d)

    print("\n【E】白名单坏 JSON ⇒ rc=2")
    allow_e = os.path.join(tmp, "allow_e.json")
    with open(allow_e, "w", encoding="utf-8", newline="\n") as f:
        f.write("{ 坏掉的 json")
    rc_e, out_e = run("--root", root_b, "--allow", allow_e)
    ck(rc_e == 2, "E1 坏 JSON rc=2", rc_e)

    print("\n【F】射程退化（空 root）⇒ rc=2")
    empty = os.path.join(tmp, "f")
    os.makedirs(os.path.join(empty, "docs"), exist_ok=True)
    rc_f, out_f = run("--root", empty, "--allow", allow_b)
    ck(rc_f == 2 and "射程自检失败" in out_f, "F1 0 文件 ⇒ rc=2（0 候选 ≠ 扫了 0 个文件）", rc_f)

    print(NL + "【G】强档（判据 35vw）：本批次新增 md 命中 ⇒ rc=3")
    newlist = os.path.join(tmp, "new_md.txt")
    with io.open(newlist, "w", encoding="utf-8", newline=NL) as f:
        f.write("docs/zz_target.md" + NL)
    rc_g, out_g = run("--root", root_b, "--allow", allow_b, "--new-from", newlist)
    ck(rc_g == 3 and "强档" in out_g, "G1 新增 md 命中 ⇒ rc=3（强档红）", rc_g)
    rc_g2, out_g2 = run("--root", root_b, "--allow", allow_b, "--new-from", newlist,
                        "--no-strict-new")
    ck(rc_g2 == 1, "G2 --no-strict-new ⇒ 退回提示级 rc=1", rc_g2)
    other = os.path.join(tmp, "new_md_other.txt")
    with io.open(other, "w", encoding="utf-8", newline=NL) as f:
        f.write("docs/f000.md" + NL)
    rc_g3, out_g3 = run("--root", root_b, "--allow", allow_b, "--new-from", other)
    ck(rc_g3 == 1, "G3 清单里只有无关文件 ⇒ 仍提示级 rc=1（强档只认命中的那份）", rc_g3)
    rc_g4, out_g4 = run("--root", root_b, "--allow", allow_b)
    ck(rc_g4 == 1 and "强档降级" in out_g4,
       "G4 沙箱非 git 仓库 ⇒ 强档降级为提示级 rc=1 且明说（⛔ 不静默）", rc_g4)
    print(NL + "【H】政策声明／引用语境（判据 35vp·补 界线）：⛔ 不计候选，但真结论仍须抓")

    def mkroot_line(tag, line):
        r = os.path.join(tmp, tag)
        docs = os.path.join(r, "docs")
        os.makedirs(docs, exist_ok=True)
        for i in range(119):
            with open(os.path.join(docs, "f%03d.md" % i), "w", encoding="utf-8", newline="\n") as f:
                f.write("# 无关文档 %d\n\n正文。\n" % i)
        with open(os.path.join(docs, "zz_target.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("# 目标\n\n" + line + "\n")
        return r

    # H1 引用语境：措辞被引号包住 ⇒ 在「讲这条措辞」，不是下结论
    r_h1 = mkroot_line("h1", "⛔ 只写口头「已确认无害」（这是规则原文，⛔ 不是结论）")
    rc_h1, out_h1 = run("--root", r_h1, "--allow", allow_b)
    ck(rc_h1 == 0 and "政策/引用语境 1 处" in out_h1, "H1 引号包住的措辞 ⇒ 政策声明、rc=0", rc_h1)

    # H2 🔴 反向：没有任何否定／引用语境的**真结论**必须仍被抓住
    r_h2 = mkroot_line("h2", "这一项已确认无害，可以收尾。")
    rc_h2, out_h2 = run("--root", r_h2, "--allow", allow_b)
    ck(rc_h2 == 1 and "zz_target.md" in out_h2, "H2 裸结论（无否定/引用）⇒ 仍 rc=1", rc_h2)

    # H3 否定语境：禁的是这个说法本身
    r_h3 = mkroot_line("h3", "⛔ 不得写「已确认无需」这种话，必须落字段。")
    rc_h3, out_h3 = run("--root", r_h3, "--allow", allow_b)
    ck(rc_h3 == 0, "H3 否定／禁止语境 ⇒ 政策声明、rc=0", rc_h3)

    # H4 🔴 反向：否定词在窗口外（>24 字符）⇒ 不许当政策声明放走
    r_h4 = mkroot_line("h4", "⛔ 规则：这里先写很长很长的说明文字共四十个字符占位之后再下判语——这一项已确认无害。")
    rc_h4, out_h4 = run("--root", r_h4, "--allow", allow_b)
    ck(rc_h4 == 1, "H4 否定词在 24 字符窗口外 ⇒ 仍算结论（线上限不能被无限拉开）", rc_h4)

    print(NL + "【I】界线纯函数 `is_policy_use` 直接注入（⛔ 不靠端到端猜）")
    sys.path.insert(0, HERE)
    import check_verbal_conclusion as mvc
    ck(mvc.is_policy_use("⛔ 只写口头「已确认无害」", "已确认无害"), "I1 引号紧前 ⇒ 政策")
    ck(not mvc.is_policy_use("这一项已确认无害", "已确认无害"), "I2 裸句 ⇒ 不是政策（真结论）")
    ck(mvc.is_policy_use("⛔ 不得写 已确认无害 这种话", "已确认无害"), "I3 否定词在窗口内 ⇒ 政策")
    ck(not mvc.is_policy_use("⛔ " + "×" * 30 + " 这一项已确认无害", "已确认无害"),
       "I4 否定词在 24 字符外 ⇒ 不是政策")
    ck(mvc.is_policy_use("a「不代改」b", "不代改"), "I5 措辞自身含「不」时仍按引号判（⛔ 别把「不」当否定词）")
    # 窗口边界自洽：标记距措辞 18 个字符（总前缀 23 < 24）⇒ 仍算政策；H4 的 40 字符 ⇒ 不算
    ck(mvc.POLICY_WINDOW == 24 and mvc.is_policy_use("⛔ 规则：" + "x" * 18 + "已确认无害", "已确认无害"),
       "I6 窗口边界自洽（前缀 23 字符 < 24 ⇒ 仍算政策）")

    print(NL + "【I·补】标题行 ／ 制度词 两条补充口径（2026-10-28 主人 m01387 ⑤ 后补 · 实测 3 处假阳性）")
    # 实测来源：docs/00_看板与总览/交接_mem_sink幂等守卫_20261027.md:76/:78 与
    #          施工_mem_sink幂等守卫_20261028.md:103 在小节标题里写了「不代改」，被当候选。
    ck(mvc.is_policy_use("## 四、为什么本会话不代改", "不代改"),
       "I7 小节标题（`##` 开头）⇒ 政策/说明语境（在命名主题，不是下判语）")
    ck(mvc.is_policy_use("- 判据 35ms／多 agent 协作规范：**并行会话在途的文件不代改**。", "不代改"),
       "I8 短前缀内有制度词（判据/规范）⇒ 规则条目、不算结论")
    # 🔴 反向：制度词在前、但中间隔了 80+ 字符（长句里先引规则再下结论）⇒ 必须仍算候选
    long_line = "- 判据 35ms 说并行会话在途的文件不代改，" + "补充说明" * 20 + "这一项已确认无害。"
    ck(not mvc.is_policy_use(long_line, "已确认无害"),
       "I9 🔴反向：制度词前缀 > %d 字符 ⇒ 不算政策（防「先引规则后下结论」被吞）" % mvc.SYSTEM_PREFIX_MAX)
    # 🔴 反向：普通叙述行里既无制度词也不是标题 ⇒ 仍算候选
    ck(not mvc.is_policy_use("这一项已确认无害，可以收尾。", "已确认无害"),
       "I10 🔴反向：无制度词、非标题 ⇒ 仍是结论性表述")

finally:
    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
    if not rmtree_safe(tmp, tries=3):
        print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

print("\n" + "=" * 70)
print("阳性对照总结：PASS %d ｜ FAIL %d" % (len(PASS), len(FAIL)))
print("结论：%s" % ("✅ 全部成立" if not FAIL else "❌ 有失败项：" + ", ".join(FAIL)))
sys.exit(0 if not FAIL else 1)
