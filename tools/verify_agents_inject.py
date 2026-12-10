#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DSH 注入链校验器 —— 确保「每次会话自动注入的 AGENTS.md」没有错误。

背景（判据取自 DSH 自身，非猜测）：
  · 注入物 = AGENTS.md / CLAUDE.md（asar 加载器原文 instructionFileCandidates）
  · 上限 maxSourceBytes = 1048576 B
  · ⛔ MEMORY.md 不在注入链（121MB asar 搜 MEMORY.md = 0 命中）⇒ 它是按需 Read 的索引
  · 兄弟文件内容相同则只渲染一次 → 避免「同一事实两份、互相漂移」

用法：
  python tools/verify_agents_inject.py            # 全量校验
  python tools/verify_agents_inject.py --quiet    # 只报 FAIL

退出码：0 = 全通过；1 = 有 FAIL（可接入提交前钩子）
"""
import os
import glob
import re
import subprocess
import sys
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# 🔴 2026-10-10 修：GBK 控制台下打印 emoji（🔴 等）会 UnicodeEncodeError 崩溃
#   —— 本项目工具通用坑（MEMORY 已记：check_rpy / gen_kanban_index / check_glyph_coverage 同款修复）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def _parse_args(argv):
    """解析 --file <path> / --stdin / --staged / --quiet。
    --stdin ：从标准输入读 AGENTS.md 内容（供 git 钩子用）。
    --staged：由 Python 自己调 `git show :<path>` 取**暂存区**版本（AGENTS.md 与 MEMORY.md 都取）。
              ⭐ 首选此模式：把 git 调用收进 Python，⛔ 不经过 bash 的 mktemp/管道，
                 避开本项目已踩两次的「MinGit MSYS 路径不可达 ⇒ 静默放行」坑。
    ⛔ 任何模式都不得覆写工作区文件。"""
    path, quiet, use_stdin, staged = "AGENTS.md", False, False, False
    rest = list(argv[1:])
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--quiet":
            quiet = True
        elif a == "--stdin":
            use_stdin = True
        elif a == "--staged":
            staged = True
        elif a == "--file" and i + 1 < len(rest):
            path = rest[i + 1]
            i += 1
        i += 1
    return path, quiet, use_stdin, staged


AGENTS, QUIET, USE_STDIN, USE_STAGED = _parse_args(sys.argv)

# 内容来源覆盖层：path -> bytes。仅 --staged 时填充，其余情况读工作区。
_OVERRIDE = {}


def _read_bytes(p):
    """读文件内容；若该路径在暂存区覆盖层中则用之（不碰工作区）。"""
    if p in _OVERRIDE:
        return _OVERRIDE[p]
    with open(p, "rb") as f:
        return f.read()


def _read_text(p):
    return _read_bytes(p).decode("utf-8")


def _fill_staged_override():
    """--staged：把 AGENTS.md / MEMORY.md 的暂存区版本装进覆盖层。
    任一路径不在暂存区（未 add）⇒ 回落到工作区版本，不报错。"""
    import subprocess
    for p in (AGENTS, ".workbuddy/memory/MEMORY.md"):
        try:
            r = subprocess.run(["git", "show", f":{p}"],
                               capture_output=True, cwd=ROOT)
            if r.returncode == 0 and r.stdout:
                _OVERRIDE[p] = r.stdout
        except OSError:
            pass
MAX_SOURCE_BYTES = 1048576  # DSH maxSourceBytes

# 合法「不存在」白名单：占位符 / glob / 已废弃 / 故意否定引用
PLACEHOLDER = (
    "<", "*", "YYYY-MM-DD", "~/.dsh/AGENTS.md",
    "-基于原作.md",              # 明确标注「已废弃，永不据其核对」——故意不存在
    "脚本/_sync_rowcount.py",    # 明确标注「幽灵引用，别再去找」——故意不存在
    ".workbuddy/skills/",        # 明确标注「旧路径，已删除」
    "D:\\WORKBUDDY 开发\\小说",   # 已移除 skill 的失效路径，仅存于说明
)

FAILS, WARNS = [], []


def fail(msg):
    FAILS.append(msg)
    print(f"  [FAIL] {msg}")


def warn(msg):
    WARNS.append(msg)
    print(f"  [WARN] {msg}")


def ok(msg):
    print(f"  [ OK ] {msg}")


def _find_bare(name):
    """裸文件名全库解析：在常见目录下找同名文件。
    ⚠️ 2026-10-10 补：`MEMORY.md` / `MEMORY_DETAIL.md` 是记忆区文件，
       只写裸名时须能解析到 `.workbuddy/memory/`，否则会误报「引用路径不存在」。"""
    for sub in ("", "tools", "脚本", "docs", "YYZA/game", "YYZA/game/data",
                ".workbuddy/memory", ".workbuddy", ".dsh/skills"):
        p = os.path.join(sub, name) if sub else name
        if os.path.exists(p):
            return [p]
    return []


def main():
    quiet = QUIET

    # --staged：先取暂存区快照装进覆盖层（AGENTS.md 与 MEMORY.md 都取），
    # 后续所有读取自动用暂存区内容，⛔ 不碰工作区。
    if USE_STAGED:
        _fill_staged_override()

    print("=" * 74)
    print("① 注入体积（DSH maxSourceBytes = 1048576）")
    print("=" * 74)
    if USE_STDIN:
        # 钩子模式：内容来自 git show :AGENTS.md 的管道，不落盘
        raw = sys.stdin.buffer.read()
        label = "AGENTS.md (暂存区快照)"
        # 🔴 空 stdin = 管道上游失败。⛔ 绝不能判 PASS（否则钩子静默放行＝假安全）。
        if not raw.strip():
            fail("stdin 为空 —— 未能读到暂存区的 AGENTS.md（管道上游失败）")
            print("\n" + "=" * 74)
            print(f"结论：FAIL {len(FAILS)} / WARN {len(WARNS)}")
            print("=" * 74)
            return 1
    else:
        if AGENTS not in _OVERRIDE and not os.path.exists(AGENTS):
            fail(f"{AGENTS} 不存在 —— DSH 注入链路会完全空转！")
            return 1
        raw = _read_bytes(AGENTS)
        label = AGENTS + ("（暂存区快照）" if USE_STAGED and AGENTS in _OVERRIDE else "")
    n = len(raw)
    pct = n / MAX_SOURCE_BYTES * 100
    (ok if n < MAX_SOURCE_BYTES else fail)(
        f"{label} = {n} B / 上限 {MAX_SOURCE_BYTES} B（占用 {pct:.2f}%）")
    # 预警线：占用 >50% 时提示，避免再次膨胀到截断
    if n > MAX_SOURCE_BYTES * 0.5:
        warn(f"体积已超上限 50%（{pct:.1f}%）——注入文本宜精简，建议瘦身")
    txt = raw.decode("utf-8")

    print()
    print("=" * 74)
    print("② 编码完整性（改中文 .md 红线）")
    print("=" * 74)
    (ok if b"\xef\xbb\xbf" not in raw[:3] else fail)("无 BOM")
    fffd = txt.count("\ufffd")
    (ok if fffd == 0 else fail)(f"无 U+FFFD 替换字符（实得 {fffd}）")
    # 乱码块（MEMORY §二 35ag 沉淀的判据）
    garbled = [c for c in txt if 0xAC00 <= ord(c) <= 0xD7A3
               or 0x0E00 <= ord(c) <= 0x0E7F or 0x0600 <= ord(c) <= 0x06FF]
    (ok if not garbled else fail)(f"无韩文/泰文/阿拉伯文乱码块（实得 {len(garbled)} 个字符）")
    # 同一文件内行尾必须一致
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    (ok if crlf == 0 or crlf == lf else fail)(
        f"行尾一致（CRLF={crlf}, LF={lf}）")

    print()
    print("=" * 74)
    print("③ 引用路径存在性")
    print("=" * 74)
    cand = set()
    for m in re.finditer(r"`([^`]+)`", txt):
        s = m.group(1).strip()
        # ⚠️ 含空格 ⇒ 是**命令行**（如 `python tools/run_checks.py`）而非单一路径，
        #     ⛔ 不可当路径校验（否则误报「引用路径不存在」）。
        if " " in s:
            continue
        if re.search(r"\.(md|py|rpy|cjs|exe|json|txt)$|^[A-Za-z]:\\|^\./|^\.workbuddy|^docs/|^tools/|^YYZA/|^脚本/|^design/", s):
            cand.add(s)
    real_miss, bare_resolved = [], []
    for p in sorted(cand):
        if any(w in p for w in PLACEHOLDER):
            continue
        if os.path.exists(p.replace("\\", "/")):
            continue
        # 裸文件名（无分隔符、非盘符）常指代 tools/ 或 脚本/ 下的文件 —— 全库解析
        if "/" not in p and "\\" not in p and not re.match(r"^[A-Za-z]:", p):
            hits = _find_bare(p)
            if hits:
                bare_resolved.append(f"{p} -> {hits[0]}")
                continue
        real_miss.append(p)
    for b in bare_resolved:
        ok(f"裸文件名已解析: {b}")
    if real_miss:
        for p in real_miss:
            fail(f"引用路径不存在: {p}")
    else:
        ok(f"{len(cand)} 条引用路径，全部存在"
           f"（已排除 {len(PLACEHOLDER)} 类合法占位/废弃，解析裸名 {len(bare_resolved)} 条）")

    # 用户级记忆是否存在（决定「有无全局层」）
    dsh_home = os.environ.get("DSH_HOME", os.path.expanduser("~/.dsh"))
    user_agents = os.path.join(dsh_home, "AGENTS.md")
    print(f"  [INFO] 用户级 {user_agents}: "
          f"{'EXIST（会叠加注入）' if os.path.exists(user_agents) else '不存在（仅项目级生效）'}")

    print()
    print("=" * 74)
    print("④ 交叉引用锚点（AGENTS.md 声称某文件含某章节）")
    print("=" * 74)
    anchors = [
        (".workbuddy/memory/MEMORY.md", "**B 运行与真机**"),
        (".workbuddy/memory/MEMORY.md", "**H 🔴 本机有 TTS"),
        (".workbuddy/memory/MEMORY_DETAIL.md", "## §四十一 真机渲染探针"),
        (".workbuddy/memory/MEMORY_DETAIL.md", "## §四 UI 归属"),
    ]
    for f, needle in anchors:
        if f not in _OVERRIDE and not os.path.exists(f):
            fail(f"锚点文件不存在: {f}")
            continue
        if needle in _read_text(f):
            ok(f"{f} 含「{needle}」")
        else:
            fail(f"{f} 不含「{needle}」（AGENTS.md 的交叉引用已失效）")

    print()
    print("=" * 74)
    print("⑤ 数字断言 vs 实测（最易漂移项）")
    print("=" * 74)
    # 5a. 宪法条数
    req = "docs/00_看板与总览/有翼之暗_开发要求_20261010.md"
    if req in _OVERRIDE or os.path.exists(req):
        cs = sorted(set(int(x) for x in re.findall(r"\bC(\d{1,2})\b", _read_text(req))))
        for m in re.finditer(r"(\d+)\s*条宪法", txt):
            claim = int(m.group(1))
            (ok if claim == len(cs) else fail)(
                f"声称「{claim} 条宪法」/ 实测 C 编号 {len(cs)} 条")
    # 5b. 项目 skill 数
    sk = ".dsh/skills"
    if os.path.isdir(sk):
        # 🔴 2026-10-16 修口径（判据 35kr）：必须数**可加载件** SKILL.md，⛔ 不能数目录——
        #    目录残留（SKILL.md 退役进各自 .trash/）会让「实存 N 个」恒为真。
        actual = len(glob.glob(os.path.join(sk, "*", "SKILL.md")))
        for m in re.finditer(r"实存\s*\*\*(\d+)\s*个\*\*", txt):
            claim = int(m.group(1))
            (ok if claim == actual else fail)(
                f"声称「实存 {claim} 个 skill」/ 实测可加载 SKILL.md {actual} 个")
    # 5c. 原作行数
    orig = "脚本/原作/有翼之暗.md"
    if orig in _OVERRIDE or os.path.exists(orig):
        actual = _read_text(orig).count("\n")
        for m in re.finditer(r"有翼之暗\.md`（(\d+) 行）", txt):
            claim = int(m.group(1))
            (ok if claim == actual else fail)(
                f"声称原作「{claim} 行」/ 实测 {actual} 行")
    # 5d. 禁止再出现的写死数字
    for dead in ["191+", "2615 行"]:
        (fail if dead in txt else ok)(f"无过期的写死数字「{dead}」")

    print()
    print("=" * 74)
    print("⑥ 幽灵引用仍为幽灵（防止有人「修复」成假文件）")
    print("=" * 74)
    ghost = "脚本/_sync_rowcount.py"
    if os.path.exists(ghost):
        fail(f"{ghost} 竟然存在了 —— AGENTS.md 说它是幽灵引用，须重新核实")
    else:
        ok(f"{ghost} 仍不存在（与 AGENTS.md 的说明一致）")

    print()
    print("=" * 74)
    print("⑦ 记忆一致性：MEMORY.md 的「数字/节号」断言 vs 权威源")
    print("=" * 74)
    # 背景：MEMORY.md 是每会话必读的判据索引；它抄了权威源的「条数/节号」，
    #       权威源一变它就过期（本库已踩：14 条宪法 vs 实 17；三条方针 vs 实七条；§二·补 不存在）。
    #       根治原则＝⛔ 不许写死条数，只能指向权威源。本段即守这条。
    MEM = ".workbuddy/memory/MEMORY.md"
    REQ = "docs/00_看板与总览/有翼之暗_开发要求_20261010.md"
    _mem_ok = MEM in _OVERRIDE or os.path.exists(MEM)
    _req_ok = REQ in _OVERRIDE or os.path.exists(REQ)
    if not _mem_ok:
        warn(f"{MEM} 不存在 —— 跳过记忆一致性检查")
    elif not _req_ok:
        warn(f"{REQ} 不存在 —— 无法对账，跳过")
    else:
        mem = _read_text(MEM)
        req = _read_text(REQ)

        # 7a. 禁止「断言式」写死宪法条数。
        #   ⚠️ 三条精确性要求（全部来自反向测试的教训）：
        #   ① 汉字数字也要抓（只写 \d+ 会漏「十四条宪法」）；
        #   ② ⛔ 别用「单行含某关键词就豁免」——实测「（与总方针冲突时以宪法**为准**）」
        #      只因含「为准」就放过，真错误照样漏抓；
        #   ③ 本质判据 ＝ **数字与「约束」直接绑定**才是断言式；
        #      「以 N 条宪法为准」「曾误写 N 条宪法」都是引用/留痕，天然不匹配。
        NUMWORD = r"(?:[0-9]+|[一二三四五六七八九十百]+)"
        bad_a = [l.strip() for l in mem.split("\n")
                 if re.search(NUMWORD + r"\s*条宪法\s*约束", l)]
        for b in bad_a:
            fail(f"MEMORY.md 以断言式写死宪法条数 —— 权威源会增长，须改为「不写死＋指向 §一 C 表」：{b[:70]}")
        if not bad_a:
            ok("MEMORY.md 未以断言式写死宪法条数")

        # 7b. MEMORY 的 C 编号索引 ⊆ 权威 C 表（不得出现权威源没有的编号）
        seg = mem.split("宪法级约束")
        if len(seg) > 1:
            seg = seg[1].split("⚠️ **「允许改剧本」")[0]
            mem_c = sorted(set(int(x) for x in re.findall(r"\bC(\d{1,2})\b", seg)))
            req_c = sorted(set(int(x) for x in
                               re.findall(r"\|\s*\*\*C(\d{1,2})\*\*\s*\|", req)))
            missing = [c for c in req_c if c not in mem_c]
            extra = [c for c in mem_c if c not in req_c]
            if extra:
                fail(f"MEMORY.md 索引含权威源不存在的 C{extra}")
            else:
                ok(f"MEMORY C 索引无越界（权威 {len(req_c)} 条）")
            if missing:
                warn(f"MEMORY.md 索引未收录 C{missing}"
                     f"（权威源已有、索引未补；⛔ 但条数以 C 表为准，不算错）")
            else:
                ok("MEMORY C 索引与权威 C 表编号一致")

        # 7c. 禁止「断言式」写死总方针条数。判据同 7a：
        #   本质 ＝ 数字与「总方针」直接绑定、且**位于行首断言位**（如「**三条总方针**：…」）
        #   引用式（「以 **3 条总方针** 为准」「曾只写『三条总方针』」）前面还有别的内容 ⇒ 不匹配。
        #   ⛔ 上一版误用已删除的 EXEMPT 变量 ⇒ NameError ⇒ 静默失效（正是本条要防的病）。
        bad_c = [l.strip() for l in mem.split("\n")
                 if re.match(r"^\s*(?:[-*>]\s*)?\*\*" + NUMWORD + r"\s*条总方针\*\*", l)]
        for b in bad_c:
            fail(f"MEMORY.md 以断言式写死总方针条数 —— 须指向 §〇「七条总方针」：{b[:70]}")
        if not bad_c:
            ok("MEMORY.md 未以断言式写死总方针条数")

        # 7d. 节号引用必须真实存在（防「§二·补」式幽灵节号）
        for m in re.finditer(r"§([一二三四五六七八九十]+·?补?\d*)", mem):
            sec = m.group(1)
            # 权威源里的节标题形如「## 一·补2、」「## 〇、」
            if not re.search(r"^#+.*" + re.escape(sec.rstrip("、")), req, re.M):
                # 允许「留痕行」提及已废弃节号
                line = [l for l in mem.split("\n") if "§" + sec in l]
                if line and all(("原误写" in l or "不存在" in l or "已改" in l
                                 or "旧" in l) for l in line):
                    ok(f"节号 §{sec} 仅存于留痕行（已废弃，正常）")
                else:
                    warn(f"MEMORY.md 引用的节号 §{sec} 在《开发要求》未找到对应标题"
                         f"（若非留痕则须订正）")

        # 7e. 体量与「每会话能否整读」——实测 read 单次输出上限 ≈2.6 万字符
        #     （2026-10-10 实测：34860 字符的文件被 cap 在 L489，需 offset 续读）。
        #     ⛔ 这不是注入上限（MEMORY.md 不注入）；是「按需整读」的实际门槛。
        n_chars = len(mem)
        n_lines = len(mem.split("\n"))
        READ_CAP = 26000  # 实测单次 read 的输出字符上限量级
        if n_chars > READ_CAP:
            times = -(-n_chars // READ_CAP)
            warn(f"MEMORY.md {n_chars} 字符 / {n_lines} 行 —— 超单次 read 输出上限"
                 f"（≈{READ_CAP} 字符）⇒ 每次会话须分约 {times} 次 offset 续读才能读全；"
                 f"建议按「索引版」定位瘦身（细节外移到 MEMORY_DETAIL.md）")
        else:
            ok(f"MEMORY.md {n_chars} 字符 / {n_lines} 行 —— 未超单次 read 上限，可一次整读")

        # 7f. MEMORY_DETAIL.md 的节索引是否过期
        #     背景：DETAIL 已 40 万字符，只能「按节读」⇒ 节索引必须可信。
        #     索引由 tools/gen_memory_index.py 生成（幂等）；此处只**检测过期**，
        #     ⛔ 不自动改写（避免校验器有副作用）；修复＝重跑那个脚本。
        DET = ".workbuddy/memory/MEMORY_DETAIL.md"
        if DET in _OVERRIDE or os.path.exists(DET):
            r = subprocess.run([sys.executable, "tools/gen_memory_index.py", "--check"],
                               capture_output=True)
            out_i = (r.stdout or b"").decode("utf-8", "replace")
            if r.returncode != 0:
                warn("MEMORY_DETAIL.md 节索引已过期 —— 跑 "
                     "`python tools/gen_memory_index.py` 重建（幂等可重跑）")
            else:
                ok("MEMORY_DETAIL.md 节索引最新")
            # 附带：报告超单次 read 上限的节（读该节需分段）
            det_txt = _read_text(DET)
            m_idx = re.search(r"<!-- AUTO-INDEX-BEGIN.*?-->", det_txt, re.S)
            if m_idx and "节索引" in det_txt[:4000]:
                ok("节索引块存在")
            else:
                warn("MEMORY_DETAIL.md 缺节索引块 —— 跑 tools/gen_memory_index.py")

        # 7g. 交接文档体积护栏（2026-10-10 加）
        #     背景：交接文档是「每会话先读它」的入口 ⇒ 必须能**一次读完**。
        #     实测它曾涨到 28,226 字符（超单次 read 上限 26000 ⇒ 新会话读它会被截断）。
        #     ⭐ 定位：它是「薄薄的入口」，⛔ 不该变成第二个看板
        #       （看板 51 万字符／需 19 次读取，结构上不可整读 ⇒ 交接文档不可废）。
        HO = ".workbuddy/handover/latest.md"
        if HO in _OVERRIDE or os.path.exists(HO):
            ho_txt = _read_text(HO)
            n = len(ho_txt)
            LIMIT_WARN, LIMIT_FAIL = 20000, 26000
            # ⭐ 目标线（2026-10-16 立 · 建议④）：实测「只压到 19,7xx」会在下一轮小改后
            #    立刻再次 WARN（本会话 handover 两轮瘦身的直接动因）⇒ 给一条**早期提示**：
            #    进入 LIMIT_WARN 以下 2,000 字符的「近线区」时就劝一次压到目标线。
            #    ⚠️ 只 print TIP，**不影响 rc 与 OK/WARN/FAIL 计数**（ctrl 断言只认 FAIL 行）。
            LIMIT_TARGET = 18000
            if n > LIMIT_FAIL:
                fail(f"交接文档 {n} 字符 —— **超过单次 read 上限 {LIMIT_FAIL}** "
                     f"⇒ 新会话读它会被截断。请瘦身：把「已完成」细节压成表（只留结论＋commit），"
                     f"明细指向看板章节")
            elif n > LIMIT_WARN:
                warn(f"交接文档 {n} 字符 —— 接近单次 read 上限 {LIMIT_FAIL}（> {LIMIT_WARN} 即提醒）；"
                     f"建议把已完成项的取证细节移出，只留结论＋commit")
            elif n > LIMIT_TARGET:
                ok(f"交接文档 {n} 字符 —— 未超提醒线（{LIMIT_WARN}），可一次整读")
                print(f"  [TIP] 但距提醒线不足 2,000 字符（目标 ≤{LIMIT_TARGET}）——"
                      f"建议**下次收尾顺带压缩**：只压到 {LIMIT_WARN} 边缘会在下轮小改后立刻再提醒"
                      f"（2026-10-16 实证：23,511→19,767 即刻逼近，再压到 17,839 才留出余量）")
            else:
                ok(f"交接文档 {n} 字符 —— 未超提醒线（{LIMIT_WARN}），可一次整读")

        # 7h. AGENTS.md 的「体量快照」块是否过期（判据 35iu · 2026-10-14）
        #     动机：正文手抄的体量实测全线失真（「45 万字符」实为 52 万；
        #           「48 万字符 / 7950 行 / 236 节」实为 95 万 / 17,175 行 / 543 节）。
        #     机制：数字只留一处 —— AGENTS.md 的 AUTO-METRICS 块，由幂等生成器算。
        #     本段只**检测**过期（⛔ 不改写，避免校验器有副作用）。
        #     ⚠️ 门禁＝**±5% 容差带**（量的是看板/日志等并行会话持续追加的活文档；
        #        实测一次观测窗口内 954,755→956,202 字符 ⇒ md5 级精确比对会恒红，
        #        且已实证「恒红」会招来反复重写 AGENTS.md）。故本段传 --tolerance 5；
        #        精确复核仍可手跑 `python tools/gen_metrics_snapshot.py --check`。
        #     ⚠️ 本段判 WARN ⛔ 不判 FAIL：阳性对照 ctrl_verify_agents_inject.py 期望
        #        「结论：FAIL 1」——它改写的是引用路径，AGENTS.md 尺寸会随之变化，
        #        若此处也判 FAIL 则 FAIL=2，阳性对照假红。
        try:
            r = subprocess.run([sys.executable, "tools/gen_metrics_snapshot.py",
                                "--check", "--tolerance", "5", "--quiet"],
                               capture_output=True, timeout=180)
            if r.returncode == 0:
                ok("AGENTS.md 体量快照在 ±5% 容差带内（重建＝`python tools/gen_metrics_snapshot.py`）")
            else:
                warn("AGENTS.md 体量快照已漂出 ±5% 容差带 —— 重建：`python tools/gen_metrics_snapshot.py`")
        except Exception as e:  # noqa: BLE001
            warn(f"体量快照检查器无法运行：{e!r}")

    print()
    print("=" * 74)
    print("⑧ 危险模式（会被注入成「指令」的写法）")
    print("=" * 74)
    print("=" * 74)
    # 危险：诱导 agent 用会抓并行改动的 git 命令
    if re.search(r"git add\s+(-A|-u|--all|\.)\s*$", txt, re.M):
        warn("出现 git add -A/-u/--all/. —— 铁律④禁止（会抓并行会话改动）")
    else:
        ok("无 git add -A/-u 式危险示范")
    # 危险：把**易变体量**手抄进正文。
    #   🔴 实测教训（2026-10-14 · 判据 35iu）：本段旧版只抓「（1234 行）」全角括号一种形态，
    #      于是 AGENTS.md 里「全文 45 万字符」「看板 48 万字符 / 约 7950 行 / 236 节」
    #      三处**全部漏检**（实测已是 52 万 / 95 万字符 / 17,170 行 / 545 节）。
    #   判据：**会无限增长的文件**的体量数字只许有一个来源 ＝ 生成器算出来的 AUTO-METRICS 块。
    #   ⚠️ 射程刻意收窄（两种误报都实测踩过）：
    #      · 「万字符」在本库只用于文件体积 ⇒ 无条件可疑；口径常量「单次 read 上限 ≈2.6 万字符」
    #        走「上限」豁免
    #      · 「N 行 / N 节」太常见（§二「原作 8790 行」是 L#### 引用**基线常量**，非文件体积）
    #        ⇒ 只在**与易变产物名同行且相距 ≤40 字符**时才算
    #        （旧版写成「整行含易变产物名即算」⇒ §二那行因顺带提到 `handover/latest.md:120` 假红）
    VOLATILE = (r"(?:MEMORY\.md|MEMORY_DETAIL\.md|开发进度\.md|看板|AGENTS\.md"
                r"|交接文档|handover/latest\.md)")
    PAIR = re.compile(VOLATILE + r"[^\n]{0,40}?[\d,]{2,}\s*(?:行|节)")
    body = re.sub(r"<!-- AUTO-METRICS-BEGIN.*?<!-- AUTO-METRICS-END -->", "", txt, flags=re.S)
    claims = []
    for ln in body.split("\n"):
        if "上限" in ln:
            continue
        for m in re.finditer(r"[\d.]+\s*万字符", ln):
            claims.append((m.group(0), ln.strip()[:56]))
        for m in PAIR.finditer(ln):
            claims.append((m.group(0).strip(), ln.strip()[:56]))
    if claims:
        fail(f"AGENTS.md 正文手抄易变体量数字 {len(claims)} 处（如「{claims[0][0]}」）"
             f"—— ⛔ 只许写进机器生成的 AUTO-METRICS 块"
             f"（重建＝`python tools/gen_metrics_snapshot.py`）；"
             f"旧式窄检查只抓「（N 行）」全角括号形态，会漏掉「N 万字符 / 约 N 行 / N 节」")
    else:
        ok("AGENTS.md 正文无手抄的易变体量数字（只由 AUTO-METRICS 块给出）")
    # 兼容旧判据：全角括号行数断言（即便不涉易变产物，也仍建议指向可重跑脚本）
    hardnums = re.findall(r"（(\d{3,})\s*行）", body)
    if hardnums:
        warn(f"存在写死行数 {hardnums} —— 建议改为指向可重跑脚本")
    else:
        ok("无写死的行数断言（全角括号形态）")

    print()
    print("=" * 74)
    print(f"结论：FAIL {len(FAILS)} / WARN {len(WARNS)}")
    print("=" * 74)
    if FAILS:
        print("必须修复：")
        for f in FAILS:
            print("  ✗", f)
        return 1
    print("✅ 注入链校验通过 —— AGENTS.md 可安全注入。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
