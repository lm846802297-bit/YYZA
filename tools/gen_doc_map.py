# -*- coding: utf-8 -*-
"""生成《文档地图》总索引：扫描 docs/ design/ 脚本/ production/ + 根目录 md。
AI 友好格式：每文档一行（相对路径 | 日期 | 角色 | 说明），路径唯一可直接 open()。
角色标注字典 = tools/docmap_roles.json（集中维护，新文档只需补 JSON 或依赖默认角色）。
用法: python tools/gen_doc_map.py   → 输出 docs/00_看板与总览/文档地图_20260918.md
"""
import json, os, re, glob, subprocess, sys
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

# 🔴 2026-10-29（判据 35nq · check_argv_help_guard）：本器现在有只读开关 `--check`，
#    ⇒ 必须先有 `--help`/`-h` 只读出口，否则 `--help` 会静默落到写盘。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "00_看板与总览", "文档地图_20260918.md")
ANNOT_PATH = os.path.join(ROOT, "tools", "docmap_roles.json")
# 🔴 2026-10-27（判据 35ut 落地）：本机未入库文档的落点。⛔ 入库产物只收 git 已跟踪文件。
EXTRA_OUT = os.path.join(ROOT, "docs", "00_看板与总览", "文档地图_本机额外.md")
EXTRA_NAME = os.path.basename(EXTRA_OUT)

# 扫描范围：一级目录 -> 节标题
SECTIONS = [
    ("docs/00_看板与总览", "看板与总览"),
    ("docs/01_剧本与改编", "剧本与改编"),
    ("docs/02_系统设计", "系统设计"),
    ("docs/03_质检与审计", "质检与审计"),
    ("docs/04_CG与美术", "CG 与美术"),
    ("docs/05_音频", "音频"),
    ("docs/architecture", "技术架构"),
    ("脚本/真相圣经", "真相圣经"),
    ("脚本/剧本", "剧本与段落清单"),
    ("脚本/角色设定", "角色设定"),
    ("脚本/世界观", "世界观"),
    ("脚本/主线大纲", "主线大纲"),
    ("脚本/伏笔", "伏笔"),
    ("脚本/信息投放表", "信息投放表"),
    ("脚本/分支图", "分支图"),
    ("脚本/结局矩阵", "结局矩阵"),
    ("脚本/原作", "原作与参考"),
    ("design", "设计文档（art-bible/gdd/script/ux）"),
    ("production", "生产与发布"),
    ("outputs", "产出文档（调研报告/改进方案/审校文件等）"),
    ("docs/06_美术需求", "美术需求文档"),
    ("artifacts", "调研/产出归档"),
    ("美术", "美术交付与资产文档"),
    ("脚本/交互系统设计", "交互系统设计（玩法/机制核心）"),
    ("脚本/嫌疑人矩阵", "嫌疑人矩阵（玩法/机制）"),
    ("docs/03_验证记录", "验证记录（交互手感/机制回归）"),
    ("tests", "测试用例（机制验证）"),
    ("参考资料", "参考资料（推理游戏设计）"),
]

# 不在上述子目录树内、但需入索引的零散文件（glob，相对 ROOT）
EXTRA_GLOB_SECTIONS = [
    ("docs/字形覆盖扫描报告_*.md", "字形覆盖扫描报告"),
    ("docs/Playtest_*.md", "Playtest 跃迁验证报告"),
    ("docs/README_目录索引.md", "docs/ 目录索引"),
    ("docs/新旧账迁移对照报告_*.md", "新旧账迁移对照"),
    ("docs/角色图鉴埋点审计_*.md", "角色图鉴埋点审计"),
    ("脚本/同步日志_D轮_*.md", "脚本目录同步日志"),
    ("tools/attribution_warn_investigation_*.md", "证据 WARN 调查报告"),
    ("YYZA/game/movie/i2v/*.md", "视频过场生成进度"),
]

DEFAULT_ROLE = {  # 按目录的默认角色
    "docs/00_看板与总览": "看板/指引",
    "docs/03_质检与审计": "审计报告",
    "docs/04_CG与美术": "CG 账本",
    "docs/06_美术需求": "美术需求",
    "docs/architecture": "架构文档",
    "脚本/真相圣经": "真相圣经系",
    "脚本/剧本": "剧本/段落",
    "design": "设计文档",
    "production": "生产计划",
    "artifacts": "调研归档",
    "美术": "美术交付",
    "脚本/交互系统设计": "交互系统",
    "脚本/嫌疑人矩阵": "嫌疑人矩阵",
    "docs/03_验证记录": "验证记录",
    "tests": "测试用例",
    "参考资料": "参考资料",
}


def date_of(fname):
    m = re.search(r"(20\d{2}[-_]?\d{2}[-_]?\d{2})", fname)
    return m.group(1).replace("-", "").replace("_", "") if m else "—"


def git_tracked():
    """git 已跟踪文件的相对路径集合（`/` 分隔）；不可用时返回 None（退化＝收录全机文件）。

    🔴 2026-10-27 立（判据 35ut 的落地）：**文档地图只描述版本库里的东西**。
    取证：主仓本表 748 份、`git worktree add --detach HEAD` 新克隆重新生成 623 份，
    差的 125 份全是未跟踪/被 `.gitignore` 忽略的，其中 238 MB 是刻意不入库的
    base64 外发包（`design/视频过场需求包_修复版_*.md` 70 MB 等）。
    ⇒ 只要地图收录本机未入库文件，**克隆里重新生成必然与提交态不一致**，
      `check_gen_drift.py` 就永远红。正解不是「把 238 MB 塞进 git」，而是让产物只依赖已跟踪内容。
    """
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT,
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"⚠ 取不到 git 跟踪列表（{e}）⇒ 退化为『收录全部本机文件』（克隆里会漂移）",
              file=sys.stderr)
        return None
    return {p.replace("\\", "/") for p in out.decode("utf-8").split("\0") if p}


def walk_md(rel_dir):
    base = os.path.join(ROOT, rel_dir)
    out = []
    if not os.path.isdir(base):
        return out
    for dp, _, fns in os.walk(base):
        for fn in sorted(fns):
            if not fn.endswith(".md") or ".bak" in fn or fn == EXTRA_NAME:
                continue
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            out.append(rel)
    return sorted(out)


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    # 🔴 只读出口必须排在**任何写盘动作之前**（判据 35nq；`--help` 静默写盘＝事故）。
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        print(__doc__ or "用法: python tools/gen_doc_map.py [--check]")
        print("选项：")
        print("  （无参数）   重新生成文档地图并写盘")
        print("  --check      只读自检：0=产物已最新／1=有漂移／2=产物不存在（⛔ 不写盘）")
        print("  --help, -h   显示本帮助（只读）")
        sys.exit(0)
    with open(ANNOT_PATH, encoding="utf-8") as f:
        annot = json.load(f)  # {path: [role, desc]}

    tracked = git_tracked()
    skipped = []  # 本机未入库（未跟踪/被忽略）⇒ 不进版本库产物，只进「本机额外」附录

    def keep(rel):
        if tracked is None or rel in tracked:
            return True
        skipped.append(rel)
        return False

    # 🔴 2026-10-18：「开场只读分类索引段」改造（主人批准 A 项）。
    #   原因：整读本文件 ≈ 56,000 字符 ≈ 2 万 token/会话，与 DSH 全部固定注入（25.5K）同量级。
    #   做法：正文前插一段机器生成的「📑 分类索引」（每条＝L 行号 · 类别 · 条目数），
    #   开场只读该段（约 40 行）⇒ 按 L 行号 offset 进具体类别。⛔ 行号由本脚本算，别手写。
    head = [
        "# 《有翼之暗》项目文档地图（总索引 · 2026-10-12 刷新）",
        "",
        "> 生成：`tools/gen_doc_map.py`（可重跑，新文档自动入图）。作用＝全项目文档导航中心，供主人与 AI 快速定位。",
        "> **AI 阅读协议**：①路径列＝项目内相对路径，`open()` 时以项目根拼接；②角色列＝该文档地位（🔴 权威源／🟢 活报告／📋 执行单／📐 设计方案／🏛 历史归档／⛔ 已废弃／常规）；③**开场只读下方「📑 分类索引」段**（⛔ **别整读全文**）⇒ 按 `L` 行号 `read offset=` 进具体类别节；④看板 § 章节号、待办清单条目与本文档为三处互相引用。",
        "> ⚠ 当前查看器不支持文档内跳转链接（09-18 实测），跨文档跳转＝左侧文件树 / 对话侧文件卡片 / 资源管理器。",
        "> 🔴 **本表只收 git 已跟踪文件**（判据 35ut）：本机未入库/被忽略的文档不计入（否则新克隆重跑必然对不上，`check_gen_drift` 恒红）。",
        f"> 　　本机未入库的那批另见同目录 `{EXTRA_NAME}`（本机生成，⛔ 不入库；新克隆里不存在＝正常）。",
        "",
        "---",
        "",
    ]

    total = 0
    secs = []  # [(title, [整段行])]；段内含 "## title" 行

    def add_section(title, head_lines, rows):
        secs.append((title, ["## " + title, ""] + list(head_lines) + list(rows) + [""]))

    tbl = ["| 文件（相对项目根） | 日期 | 角色 | 说明 |", "|---|---|---|---|"]

    for rel_dir, title in SECTIONS:
        files = [r for r in walk_md(rel_dir) if keep(r)]
        if not files:
            continue
        rows = []
        for rel in files:
            total += 1
            role, desc = annot.get(rel, [DEFAULT_ROLE.get(rel_dir, "常规文档"), "（详见文件内）"])
            rows.append(f"| `{rel}` | {date_of(os.path.basename(rel))} | {role} | {desc} |")
        add_section(title, tbl, rows)

    # 零散 glob 区段（不在上述子目录树内、但需入索引）
    for pat, title in EXTRA_GLOB_SECTIONS:
        hits = [fp.replace("\\", "/") for fp in sorted(glob.glob(pat, root_dir=ROOT))]
        hits = [fp for fp in hits if keep(fp)]
        if not hits:
            continue
        rows = []
        for rel in hits:
            total += 1
            role, desc = annot.get(rel, [DEFAULT_ROLE.get(os.path.dirname(rel), "常规文档"), "（详见文件内）"])
            rows.append(f"| `{rel}` | {date_of(os.path.basename(rel))} | {role} | {desc} |")
        add_section(title, tbl, rows)

    # 根目录 md
    # 🔴 2026-10-11 修：根目录是**并行会话临时文件的落点**（`_tmp_*.md` 等）。
    #   原实现只按 `.md` 后缀收 ⇒ 临时文件被收进文档地图（实测 508 → 510 docs），
    #   且 `check_gen_drift.py` 会因此报「生成物漂移」**假红**（源文件本身没改）。
    #   ✅ 正解：跳过根目录下以 `_` / `~` / `.` 开头的文件（临时态、⛔ 非项目文档）。
    #   ⚠️ 射程**仅根目录**——`docs/03_质检与审计/_audio_audit_latest.md` 等子目录下
    #       的 `_` 前缀文件是**正式内容**，⛔ 不得连带排除。
    root_mds = [f for f in sorted(os.listdir(ROOT))
                if f.endswith(".md") and not f.startswith(("_", "~", "."))]
    root_mds = [f for f in root_mds if keep(f)]
    if root_mds:
        rows = []
        for fn in root_mds:
            total += 1
            role, desc = annot.get(fn, ["常规", "（详见文件内）"])
            rows.append(f"| `{fn}` | {date_of(fn)} | {role} | {desc} |")
        add_section("项目根目录", ["| 文件 | 日期 | 角色 | 说明 |", "|---|---|---|---|"], rows)

    # tools 核心维护脚本（手工表）
    tools_rows = [
        "| `tools/_verify_progress_doc.py` | 看板对数（改任何看板/文档前后必跑） |",
        "| `tools/_append_doc_section.py` | 看板追加章节（保 CRLF＋号段自检＋`--auto-number`） |",
        "| `tools/gen_kanban_index.py` | 看板/待办清单/归档文档章节编号体检（撞号/缺编号，退出码＝问题数）＋双索引生成（`--write` 幂等） |",
        "| `tools/check_kanban_index.py` | 校验上述索引的行号是否仍指向正确章节（`--idempotent` 额外验幂等） |",
        "| `tools/check_rpy.py` | 剧本脚本静态检查（FATAL/WARN/INFO） |",
        "| `tools/check_hypothesis_cards.py` | 假设卡四段式质检（扫描伪解答库卡片：四段齐全/反证编号化/回指校验，退出码＝违规数） |",
        "| `tools/progress_report.py` | 看板 §二 资产明细自动刷新 |",
        "| `tools/gen_doc_map.py`＋`tools/docmap_roles.json` | 本文档地图生成/角色标注 |",
        "| `tools/gen_clue_days.py` | 线索按日派生表刷新（`--check` 无漂移） |",
        "| `tools/bake_spr_outline.py` | 立绘剪影焙焙 |",
    ]
    add_section("tools/ 核心维护脚本（AI 常用）", ["| 脚本 | 用途 |", "|---|---|"], tools_rows)

    tail = ["---", "",
            f"*共收录 {total} 份文档。生成：2026-10-12 刷新 · EVA（脚本可重跑）。备份：`.bak` 见同目录。*",
            ""]

    # 📑 分类索引（行号由本脚本算；长度只取决于类数，故可单趟算出 nlines）
    idx_len = 9 + len(secs)
    nlines = len(head) + idx_len + sum(len(b) for _, b in secs) + len(tail)
    pos = len(head) + idx_len
    entries = []
    for title, blk in secs:
        entries.append((title, pos + 1, len(blk) - 5))
        pos += len(blk)

    index = ["## 📑 分类索引（⭐ 开场只读本段；⛔ 别整读全文）", "",
             "> 用法：`read offset=<L 行号>` 进对应类别节；行号由 `tools/gen_doc_map.py` 自动算，⛔ 别手抄。",
             ""]
    index += [f"- L{s} · {t} · {c} 条" for t, s, c in entries]
    index += ["", f"**合计 {len(entries)} 类 ／ {total} 份文档 · 全文 {nlines} 行。**", "", "---", ""]
    assert len(index) == idx_len, (len(index), idx_len)

    lines = list(head) + index
    for _, blk in secs:
        lines += blk
    lines += tail
    assert len(lines) == nlines, (len(lines), nlines)

    # 🔴 2026-10-10 修：原硬编码 `newline="\r\n"` ⇒ 把**纯 LF** 的目标文档写成 CRLF，
    #   违反项目红线（改中文 .md 须 `newline=""` ＋ **按原行尾回写**）。
    #   实测：HEAD 是 CRLF=0（纯 LF），重跑生成器后变成 CRLF=623 ⇒ 整个文件行尾被改。
    #   ✅ 正解：**探测原文件行尾**并沿用；文件不存在时默认 LF。
    eol = "\n"
    if os.path.exists(OUT):
        with open(OUT, "rb") as fb:
            raw = fb.read()
        # 纯 CRLF 才用 CRLF；其余（含 LF、混合）一律 LF
        n_crlf = raw.count(b"\r\n")
        n_lf = raw.count(b"\n")
        if n_lf > 0 and n_crlf == n_lf:
            eol = "\r\n"
    # 🔴 2026-10-29（主人 m02916 第②条）：新增 `--check` ＝ **真只读** dry-run。
    #   为什么需要：`tools/check_gen_drift.py` 过去只能靠「裸 argv 重跑 + md5 前后比对」探测漂移，
    #   那是**写盘式探测** —— 谁跑谁改工作区。本条建议由一次真事故催出：有人把
    #   `python tools/gen_doc_map.py --check` 当只读跑（该器原本**没有**这个开关，未知参数被忽略），
    #   结果真写盘，把刚订正的行数口径冲回旧值。
    #   语义（⛔ 与「裸 argv 写盘」并存，默认行为不变）：
    #     0 = 产物已是最新；1 = 有漂移（点出首个差异行）；2 = 产物不存在、无法比对。
    #   ⛔ 别把裸 argv 也改成只读 —— 那会让漂移门禁恒绿（同族判据 35jm「恒绿不可信」）。
    if "--check" in sys.argv[1:]:
        want = eol.join(lines)
        if not os.path.exists(OUT):
            print(f"CHECK-RC2: 产物不存在 {OUT} ⇒ 无可比对（先跑一次生成器）")
            sys.exit(2)
        with open(OUT, "rb") as fb:
            have = fb.read().decode("utf-8", "replace")
        if have == want:
            print(f"CHECK-OK: {OUT} ({total} docs) 与源一致")
            sys.exit(0)
        hw, ww = have.splitlines(), want.splitlines()
        ln = min(len(hw), len(ww)) + 1
        for _i in range(min(len(hw), len(ww))):
            if hw[_i] != ww[_i]:
                ln = _i + 1
                break
        print(f"CHECK-DRIFT: {OUT} 与源不一致（{total} docs；磁盘 {len(hw)} 行／应生成 {len(ww)} 行；"
              f"首个差异在第 {ln} 行）")
        sys.exit(1)

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))
    print(f"OK: {OUT} ({total} docs)  eol={'CRLF' if eol == chr(13)+chr(10) else 'LF'}")
    if skipped:
        write_local_extra(sorted(skipped), annot, eol)
        print(f"   本机未入库未计入（另见 {EXTRA_NAME}）：{len(skipped)} 份")
    else:
        # 新克隆里 skipped 恒为 0 ⇒ 走这里；⛔ 不要在「无未入库文件」时产出附录（产物必须与克隆一致）
        if os.path.exists(EXTRA_OUT):
            print(f"   ℹ 本机未入库 0 份，既有的 {EXTRA_NAME} 保留未动（⛔ 不入库）")


def write_local_extra(skipped, annot, eol):
    """把「本机未入库」的那批另写一份附录（⛔ 不入库，判据 35ut）。

    存在的理由：它们仍然是你本机的文档，需要能查到；但**不能进版本库产物**，
    否则新克隆重跑生成器必然与本表不一致（238 MB base64 外发包不可能入库）。
    """
    lines = [
        "# 文档地图 · 本机未入库附录（⛔ 不入库 · 自动生成）",
        "",
        "> 生成：`tools/gen_doc_map.py`（与主表同趟）。这些文件**不在 git 里**（未跟踪或被 `.gitignore` 忽略）——"
        "主表只收已跟踪文件，故它们在此单列。⛔ 本文件本身也被 `.gitignore` 排除。",
        "",
        f"共 **{len(skipped)}** 份（按路径排序）。",
        "",
        "| 文件（相对项目根） | 日期 | 角色 | 说明 |",
        "|---|---|---|---|",
    ]
    for rel in skipped:
        role, desc = annot.get(rel, ["本机未入库", "（本机文件，未进版本库）"])
        lines.append(f"| `{rel}` | {date_of(os.path.basename(rel))} | {role} | {desc} |")
    lines.append("")
    with open(EXTRA_OUT, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
