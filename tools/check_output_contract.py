#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_output_contract.py —— 探针「输出契约」门禁（2026-10-15 新增 · 主人「省 token」指令）

【为什么需要它】
本项目最贵的一次性开销**不是磁盘、不是 CPU，而是上下文**：
  · 本会话 357 次请求实测：输入 37.54M tokens（命中缓存 96.7%），**每次请求平均实付 ≈3.5K**。
  · 真正的单点浪费＝**整读探针日志**：`tools/_probe_hits.log` 曾达 670KB、`_mr_probe.log` 466KB
    ⇒ 466KB ≈ **12 万 tokens**，读一次就吃掉半个上下文（单次 read 上限 ≈26,000 字符）。
  · 根因是两类写法（可机器判）：
      R1 **把 Ren'Py run 的 stdout 用管道抓走**（`subprocess.run(..., capture_output=True)`）——
         整个 stdout 留在内存/驱动日志里，人一旦去读就是灾难；正解＝让它进**有上限的文件**
         或只写 ≤30 行**结论块**（`tools/probe_scaffold.py` 的 `read_result(max_lines=40)`）。
      R2 **日志产物无体量上限**——长到超过「两次 read 上限」⇒ 必然爆上下文。
        （预算阈值 `LOG_LIMIT` 取 5 万字节 ≈ 2×26,000 字符：超了就不可能一次读完。）

【判据（机器可判）】
  OC-1 `renpy run 被抓管道`：`tools/**/*.py`（剔除 `_archive*` 冷存档与 `__pycache__`）中同时提到
       SDK（`renpy.exe`／`renpy-8.5.3-sdk`）且**在启动 run 的那个调用点**用了
       `capture_output=True` / `stdout=PIPE` / `stderr=PIPE` ⇒ 候选。
       「启动 run 的调用点」＝下列任一（2026-10-15 体检补全，⛔ 初版只认第一种）：
         ① 调用点内出现 `"run"` 字面量：`subprocess.run([SDK, copy, "run"], capture_output=True)`
         ② **命令由变量拼出**：同文件里有 `cmd = [SDK, proj, "run"]`（或 `args = ["run"]`、
            `cmd.append("run")`），调用点写成 `subprocess.run(cmd, capture_output=True)`
         ③ **裸名调用**：`from subprocess import run` 后写 `run([...], capture_output=True)`
       ⚠️ 只认「启动 run」的调用点——`lint` 的 capture 是**允许**的（lint 输出小、且必须解析
       report 行），故不会误报 `check_lint.py`／`probe_scaffold.py`。
  OC-2 `产物超预算`：`tools/**`（同样剔除 `_archive*`）下 `.log`／`.txt`／`.out` 体量 >
       `LOG_LIMIT`（默认 50,000 B）⇒ 候选（附体量与「整读约等于多少 tokens」的换算）。
       ⚠️ 初版只扫**顶层** `tools/*.log` ⇒ 子目录里的探针日志全在射程外（实测 2026-10-15：
       全部 32 个超预算产物都在 `tools/_archive_products_20261013/`，最大的 670,461 B ⇒
       「候选 0」是**冷存档没被扫**换来的，不是真的没人超预算）。
   OC-3 `豁免失效`：豁免表里登记过、但**本次已不再违规**（或文件已不存在）⇒ 报「豁免失效」
        并 rc=1（⛔ 不允许登记后永不复查）。
   OC-4 `探针日志无截断`：`YYZA/game/_*_probe.rpy` 中含 append 模式 `open(..., "a", ...)`
        且正文引用 `.log` 路径 ⇒ 必须含 `_trim_log`，缺即候选（判据 35lm 的机器可验形态）。
        ⚠️ 只判 `.log`（OC-2 预算覆盖 `.log/.txt/.out`，但探针日志的主流形态是 `.log`；
        `.txt` 形态如有需要可后续扩展）。

【用法】
    python tools/check_output_contract.py                # 默认全量
    python tools/check_output_contract.py --all          # 列出全部候选（默认每条最多 40）
    python tools/check_output_contract.py --root X       # 换根（阳性对照用）
    python tools/check_output_contract.py --allowlist F  # 换豁免表（阳性对照用）
    python tools/check_output_contract.py --selftest     # %TEMP% 迷你树自证（⛔ 不碰项目、不跑游戏）
退出码：0 = 无未登记候选且豁免表自证通过；1 = 有新候选或豁免失效；2 = 射程为空（一个驱动都没有）

【登记制豁免】`tools/output_contract_allowlist.json`＝{键: {why, ref, date}}；
    键＝**相对 `tools/` 的路径**（顶层文件就是裸文件名，子目录用 `子目录/文件`，正斜杠）；
    键以 `_` 开头**且不含 `.`** 者视为说明段（跳过）。豁免只对**老的一次性脚本**用，
    ⛔ 新驱动一律照契约写。
"""
import io
import json
import os
import re
import shutil
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALLOWLIST = os.path.join(HERE, "output_contract_allowlist.json")
sys.path.insert(0, HERE)
import wb_io  # noqa: E402  （自检/对照写 fixture 一律走它 ⇒ 写后强制校验）

#: 日志预算（字节）。取 50,000 ≈ 2 × 单次 read 上限 26,000 字符：
#:  超了**不可能一次读完**，而读一半就下结论＝判据 35t／35af「形态不全＝结论必错」。
LOG_LIMIT = 50000
#: 驱动识别：正文里提到 SDK 才算「会启动 Ren'Py 的脚本」
RE_DRIVER = re.compile(r"renpy\.exe|renpy-8\.5\.3-sdk")
#: 调用点：subprocess.run／Popen／os.system，外加**裸名** run/check_output（`from subprocess import run`）
RE_CALL = re.compile(r"\b(?:subprocess\.(?:run|Popen|call|check_output|check_call)"
                     r"|os\.system"
                     r"|Popen|run|check_output|check_call)\s*\(")
RE_CAP = re.compile(r"capture_output\s*=\s*True"
                    r"|stdout\s*=\s*(?:subprocess\.)?PIPE\b"
                    r"|stderr\s*=\s*(?:subprocess\.)?PIPE\b")
RE_RUNLIT = re.compile(r"[\"']run[\"']")
#: 「命令由变量拼出」：`cmd = [SDK, proj, "run"]` ／ `args = ["run"]` ／ `cmd.append("run")`
#: ⚠️ 右值**必须以 `[`／`(` 开头**：否则 `p = subprocess.Popen([SDK, ..., "run"])`
#:    这种**进程句柄**赋值也会被当成命令变量（2026-10-15 体检实测假阳性，见 `_is_run_site`）。
RE_VAR_LIST = re.compile(r"^[ \t]*([A-Za-z_]\w*)\s*=\s*[\[(][^\n]*?[\"']run[\"']", re.M)
RE_VAR_APPEND = re.compile(r"^[ \t]*([A-Za-z_]\w*)\.append\s*\([^\n]*?[\"']run[\"']", re.M)
#: 绑定 SDK 路径的变量（`RENPY = r"...\renpy.exe"`）——「启动证据」的一半
RE_SDKVAR = re.compile(r"^[ \t]*([A-Za-z_]\w*)\s*=[^\n]*(?:renpy\.exe|renpy-8\.5\.3-sdk)", re.M)
#: 冷存档 / 缓存目录（⛔ 不进射程：归档产物是「有意留档」，不是「当前会被人读」）
ARCHIVE_PREFIX = "_archive"
SKIP_DIRS = ("__pycache__", ".git", ".trash")
#: OC-2 纳入的产物扩展名
PRODUCT_EXTS = (".log", ".txt", ".out")
#: OC-4：日志类产物字面引用（带点，区别于 _LOG 大写变量名）
#: 🔴 2026-10-16 B 项扩：`.txt` 与 `.log` **同在 OC-2 预算射程**（PRODUCT_EXTS 已含 `.txt`）
#:    ⇒ 护栏判据不得窄于预算判据，否则出现「有预算、无护栏」的不对称。
RE_DOTLOG = re.compile(r"\.(?:log|txt)\b")
#: OC-4：截断护栏（_trim_log 定义或 getsize 调用）
RE_TRIM = re.compile(r"_trim_log|getsize")
#: OC-4：探针文件 glob（相对 YYZA/game/）
PROBE_SUFFIX = "_probe.rpy"
#: OC-4：open 调用名（`open` ／ `io.open`，⛔ 不含 `codecs.open` 等）
RE_OPEN_NAME = re.compile(r"(?<![\w.])((?:io\.)?open)\s*\(")


def _open_modes(text):
    """返回 text 里所有 open(...) 调用的 **mode 实参**（第 2 个顶层实参）集合。

    🔴 为什么不用正则（2026-10-16 A 项实证）：
       `open(os.path.join(_graph_probe_tools_dir(), "_graph_probe.log"), "a", …)`
       的第 1 实参**含嵌套括号与顶层逗号**，用「非括号非逗号」通配的正则会在内层 `)` 处
       提前截断 ⇒ `_graph_probe.rpy`（`YYZA/game/_graph_probe.rpy:27/:37`）两处 append
       **全不命中** ⇒ 断断言形同虚设。括号深度正则无法计数，
       ⛔ 用「深度 N 的展开」堆补丁只会漏下一层 ⇒ 改为**平衡括号扫描**（确定性、可测）。

    返回小写字符串集合（含 ""，表示解析不出 mode／单参数调用）。
    """
    modes = set()
    for m in RE_OPEN_NAME.finditer(text):
        i = m.end() - 1          # 指向 "("
        depth = 0
        args = []
        cur = []
        instr = None
        while i < len(text):
            ch = text[i]
            if instr:
                if ch == "\\" and i + 1 < len(text):
                    cur.append(text[i:i + 2])
                    i += 2
                    continue
                if ch == instr:
                    instr = None
                cur.append(ch)
            elif ch in ("\"", "'"):
                instr = ch
                cur.append(ch)
            elif ch in "([{":
                depth += 1
                cur.append(ch)
            elif ch in ")]}":
                depth -= 1
                if depth == 0:
                    args.append("".join(cur).strip())
                    break
                cur.append(ch)
            elif ch == "," and depth == 1:
                args.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
            i += 1
        if len(args) >= 2:
            mv = args[1].strip()
            if len(mv) >= 2 and mv[0] == mv[-1] and mv[0] in ("\"", "'"):
                modes.add(mv[1:-1].lower())
            else:
                modes.add("")
        else:
            modes.add("")
    return modes


def _iter_tools(root, exts):
    """递归列 `root/tools` 下的文件（剔除 `_archive*`／缓存目录）。

    返回 [(相对 tools 的正斜杠路径, 绝对路径)]。路径口径与豁免表键一致：
      顶层 `_x.log` ⇒ `_x.log`；子目录 ⇒ `sub/_x.log`（显示时另加 `tools/` 前缀）。
    """
    out = []
    tools = os.path.join(root, "tools")
    if not os.path.isdir(tools):
        return out
    for dp, dn, fn in os.walk(tools):
        dn[:] = [d for d in dn if not (d.startswith(ARCHIVE_PREFIX) or d in SKIP_DIRS)]
        for f in sorted(fn):
            if not f.lower().endswith(exts):
                continue
            ap = os.path.join(dp, f)
            rel = os.path.relpath(ap, tools).replace(os.sep, "/")
            out.append((rel, ap))
    return sorted(out)


def _analyze(src):
    """返回 (masked, raw)：两者**等长**、都已删注释。

    · raw 保留字符串内容 —— 供「调用点里有没有 `"run"` 字面量」判断；
    · masked 把**字符串内容连同引号**涂成空格 —— 找调用点时在 masked 上做，
      ⇒ ⛔ 不会把「写在字符串里的示例代码」当成真调用点。

    ⚠️ 两条本轮实测踩到的坑（都写在代码里，⛔ 别再踩）：
      ① **自指假阳性**：本器 selftest 的 fixture 文本里含
         `subprocess.run([SDK, copy, 'run'], capture_output=True)`；第一版在保留字符串的文本上
         找调用点 ⇒ 把**本器自己**报成 OC-1（实测 12 个候选里的第 12 个）。
      ② **三引号必须整段吞掉**：只按「引号成对翻转」扫，`\"\"\"` 会被当成 开/闭/开 ⇒
         docstring 正文里引号数为**奇数**时状态永久停在字符串里 ⇒ 该文件**全文被涂空**、
         真的违规调用点**一个都看不见**（实测 `tools/_run_act14amb_probe_20261014.py`、
         `tools/_run_p15music_probe_20261013.py` 两条 OC-1 被静默漏掉＝**假绿**）。
         ⇒ 这正是「豁免失效」自证**当场救回来的**：门禁报「登记项已不再违规」才发现漏扫。
    """
    n = len(src)
    raw = []
    masked = []
    i = 0
    while i < n:
        ch = src[i]
        if ch == "#":                                  # 行注释：整段涂空（保留换行）
            while i < n and src[i] != "\n":
                raw.append(" ")
                masked.append(" ")
                i += 1
            continue
        if src.startswith('"""', i) or src.startswith("'''", i):
            q3 = src[i:i + 3]
            raw.append(q3)
            masked.append("   ")
            i += 3
            while i < n:
                if src[i] == "\\":                     # 转义（含 \" ⇒ 不当引号看）
                    raw.append(src[i])
                    masked.append(" ")
                    i += 1
                    if i < n:
                        raw.append(src[i])
                        masked.append(src[i] if src[i] == "\n" else " ")
                        i += 1
                    continue
                if src.startswith(q3, i):
                    raw.append(q3)
                    masked.append("   ")
                    i += 3
                    break
                c = src[i]
                raw.append(c)
                masked.append(c if c == "\n" else " ")
                i += 1
            continue
        if ch in "\"'":                                # 单行字符串
            q = ch
            raw.append(ch)
            masked.append(" ")
            i += 1
            while i < n:
                c = src[i]
                if c == "\\":
                    raw.append(c)
                    masked.append(" ")
                    i += 1
                    if i < n:
                        raw.append(src[i])
                        masked.append(src[i] if src[i] == "\n" else " ")
                        i += 1
                    continue
                if c == q:
                    raw.append(c)
                    masked.append(" ")
                    i += 1
                    break
                raw.append(c)
                masked.append(c if c == "\n" else " ")   # 换行原样保留 ⇒ 行号不偏
                i += 1
            continue
        raw.append(ch)
        masked.append(ch)
        i += 1
    return "".join(masked), "".join(raw)


def _var_in(name, txt):
    """变量名是否作为**独立标识符**出现在 txt 里。

    ⛔ 边界必须写 `(?<![\\w.])NAME(?![\\w.])`：体检实测 `\\bp\\b` 会在 `p.pid` 里成立
    （`.` 是非 word 字符）⇒ `_lead_step8f_manual_probe_check_20261007.py:39` 的 taskkill
    清理调用被误判成「启动 run」。
    """
    return bool(re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(name), txt))


def _sdk_vars(raw):
    """收集「被赋过 SDK 路径的变量名」——启动证据的一半（另一半＝调用点里的 SDK 字面量）。"""
    return set(RE_SDKVAR.findall(raw))


def _cmd_vars(raw, sdkvars):
    """命令变量 → 它的**定义行**里是否提到 SDK（决定「变量拼命令」算不算启动证据）。"""
    out = {}
    for m in RE_VAR_LIST.finditer(raw):
        line = m.group(0)
        out[m.group(1)] = bool(RE_DRIVER.search(line) or any(_var_in(v, line) for v in sdkvars))
    for m in RE_VAR_APPEND.finditer(raw):
        out.setdefault(m.group(1), False)
    return out


def _uses(txt, names):
    """txt 里用到了 names 中的哪些变量（严格边界）。"""
    return [v for v in names if _var_in(v, txt)]


def _launch_evidence(txt, cmdvars, sdkvars):
    """调用点是否**带着 SDK 去启动**：提到 SDK 路径／SDK 变量，
    或用的是「定义行里就写了 SDK」的命令变量。"""
    if RE_DRIVER.search(txt) or _uses(txt, sdkvars):
        return True
    return any(cmdvars[v] for v in _uses(txt, cmdvars))


def _is_run_site(txt, cmdvars, sdkvars):
    """调用点是否「在启动 Ren'Py 的 run」＝ ① 运行证据 ＋ ② 启动证据（缺一不可）。

    ① 运行证据＝调用点文本含 `"run"` 字面量，或提到命令变量；
    ② 启动证据＝见 `_launch_evidence`。

    ⚠️ 2026-10-15 体检修正（实测假阳性，已进 selftest ⑫／ctrl ②c）：初版**只看 ①**
       ⇒ 把清理调用也报成 OC-1：`_lead_step8f_manual_probe_check_20261007.py:39`
       `subprocess.run(["taskkill", ..., str(p.pid)], capture_output=True)`——同文件 `:18`
       `p = subprocess.Popen([RENPY, "YYZA", "run", ...])` 的赋值行含 `"run"`，`p` 于是进了
       「命令变量」集合，而 `\\bp\\b` 在 `p.pid` 里照样命中。
       ⇒ 两条修法：命令变量只认「赋值右值以 `[`／`(` 开头」（进程句柄不再算）＋ `_var_in` 严格边界。
    """
    if not (RE_RUNLIT.search(txt) or _uses(txt, cmdvars)):
        return False
    return _launch_evidence(txt, cmdvars, sdkvars)


def _call_texts(masked, raw):
    """返回 [(行号, 调用点文本)]：调用点位置取自 masked（字符串/注释已涂空 ⇒ 括号配平天然正确），
    文本切片取 raw（保留字符串内容，供 `"run"` 字面量与 capture 特征判断）。

    ⚠️ 同一 `(` 可能被多条正则同时命中（`subprocess.run(` 也会被裸名 `run(` 命中）
    ⇒ 按**左括号下标**去重，否则同一处会报两条候选。
    """
    sites = []
    seen = set()
    for m in RE_CALL.finditer(masked):
        i = m.end() - 1
        if i in seen:
            continue
        seen.add(i)
        depth = 0
        while i < len(masked):
            if masked[i] == "(":
                depth += 1
            elif masked[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        sites.append((masked.count("\n", 0, m.start()) + 1, raw[m.start():i + 1]))
    return sites


def scan_oc1(root):
    """OC-1：renpy run 的 stdout/stderr 被管道抓走。返回 [(rel, line, 摘要)]。"""
    hits = []
    for rel, ap in _iter_tools(root, (".py",)):
        try:
            src = io.open(ap, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if not RE_DRIVER.search(src):
            continue                      # 不启动 Ren'Py ⇒ 不在射程
        code = _analyze(src)
        sdkvars = _sdk_vars(code[1])
        cmdvars = _cmd_vars(code[1], sdkvars)
        for ln, txt in _call_texts(code[0], code[1]):
            if not _is_run_site(txt, cmdvars, sdkvars):
                continue                  # 只认「启动 run」的调用点（lint 的 capture 允许）
            cap = RE_CAP.search(txt)
            if cap:
                hits.append((rel, ln, cap.group(0)))
    return hits


def scan_oc2(root):
    """OC-2：`tools/**`（除 `_archive*`）下产物超预算。返回 [(rel, size, 估算 tokens)]。"""
    out = []
    for rel, ap in _iter_tools(root, PRODUCT_EXTS):
        try:
            sz = os.path.getsize(ap)
        except OSError:
            continue
        if sz > LOG_LIMIT:
            # 粗换算：本项目实测 466,571 B ≈ 12 万 tokens ⇒ 约 3.9 B/token
            out.append((rel, sz, int(sz / 3.9)))
    return out


def scan_oc4(root):
    """OC-4：探针 .rpy 含 append 模式 open 且引用 .log/.txt ⇒ 必须含 _trim_log。

    返回 [(probe_filename, reason)]。
    ⛔ 单条判据只用 **`"a" in _open_modes(src)`**：同文件里常有多个 open（既有 append
    又有 `"w"` 清空），只问「有没有一次 append」⇒ 不把清空写误判成无界增长。
    """
    out = []
    game_dir = os.path.join(root, "YYZA", "game")
    if not os.path.isdir(game_dir):
        return out
    for name in sorted(os.listdir(game_dir)):
        if not (name.startswith("_") and name.endswith(PROBE_SUFFIX)):
            continue
        ap = os.path.join(game_dir, name)
        try:
            src = io.open(ap, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "a" not in _open_modes(src):
            continue
        if not RE_DOTLOG.search(src):
            continue
        if RE_TRIM.search(src):
            continue
        out.append((name, "append 模式写 .log/.txt 但无 _trim_log ⇒ 产物无上限"
                          "（OC-2 预算治理 · 判据 35lm）"))
    return out


def load_allowlist(path):
    if not os.path.exists(path):
        return {}
    try:
        d = json.load(io.open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    # ⚠️ 说明段的判据＝「以 `_` 开头**且不含 `.`**」——⛔ 不能只判 `_` 前缀：
    #    本项目的历史一次性脚本命名法正是 `_lead_*.py`／`_run_*_2026xxxx.py`，
    #    只判前缀会把**整张豁免表**当说明段吃掉（本轮实测：登记后 9 条候选一条没减）。
    return {k: v for k, v in d.items() if not (k.startswith("_") and "." not in k)}


def _write_fixture(path, obj):
    """写自检/对照 fixture（⛔ 只写 %TEMP%）——走 wb_io ⇒ 满足 check_write_guard 的硬要求。"""
    wb_io.write_checked(path, json.dumps(obj, ensure_ascii=False, indent=2), "\n")


def count_drivers(root):
    """返回 (候选驱动数, 疑似真启动 run 的驱动数)。

    · 候选驱动＝正文提到 SDK 的 `.py`（含**只在 docstring 里提到**的：本器自己、
      阳性对照、说明文档都会被算进来 ⇒ 这个数只用来回答「射程是不是空的」）；
    · 疑似真启动＝至少有一个调用点满足 `_is_run_site`（运行证据＋启动证据）。
      ⚠️ 它仍是**下界**（跨文件拼命令／动态拼路径都计不到）⇒ 射程判定用候选驱动数，
      这个数只作读数参考（⛔ 别拿它判 rc=2）。
    """
    n_cand = 0
    n_launch = 0
    for _rel, ap in _iter_tools(root, (".py",)):
        try:
            src = io.open(ap, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if not RE_DRIVER.search(src):
            continue
        n_cand += 1
        code = _analyze(src)
        sdkvars = _sdk_vars(code[1])
        cmdvars = _cmd_vars(code[1], sdkvars)
        for _ln, txt in _call_texts(code[0], code[1]):
            if _is_run_site(txt, cmdvars, sdkvars):
                n_launch += 1
                break
    return n_cand, n_launch


def check(root, allowlist_path):
    """返回 (new_candidates, stale, n_drivers, n_launchers)。"""
    allow = load_allowlist(allowlist_path)
    n_drivers, n_launchers = count_drivers(root)
    oc1 = scan_oc1(root)
    oc2 = scan_oc2(root)
    oc4 = scan_oc4(root)
    seen = set()
    new = []
    for name, ln, cap in oc1:
        seen.add(name)
        if name in allow:
            continue
        new.append("OC-1 %s:%d  启动 run 时用 %s ⇒ stdout 全留在内存/日志里（正解："
                   "流式落盘或只写结论块，见 tools/probe_scaffold.py）" % (name, ln, cap))
    for name, sz, tk in oc2:
        seen.add(name)
        if name in allow:
            continue
        new.append("OC-2 tools/%s  %d B（≈%s tokens）> 预算 %d B ⇒ 整读必爆上下文；"
                   "应改探针只写 ≤30 行结论块" % (name, sz, format(tk, ","), LOG_LIMIT))
    for name, reason in oc4:
        new.append("OC-4 YYZA/game/%s  %s" % (name, reason))
    stale = [k for k in allow if k not in seen]
    return new, stale, n_drivers, n_launchers


def selftest():
    """%TEMP% 迷你树自证（⛔ 不碰项目、⛔ 不启动游戏）。"""
    ok = []
    tmp = tempfile.mkdtemp(prefix="oc_selftest_")
    none_al = os.path.join(tmp, "none.json")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        # ① 干净驱动（提到 SDK，但只 capture lint）⇒ 不报
        wb_io.write_checked(os.path.join(tools, "clean_driver.py"),
                            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
                            "r = subprocess.run([SDK, proj, 'lint'], capture_output=True)\n", "\n")
        new, stale, nd, nl = check(tmp, none_al)
        ok.append(("①干净驱动（只 capture lint）不报", new == [] and nd == 1, str(new)))

        # ② run 被抓管道 ⇒ 报 OC-1
        wb_io.write_checked(
            os.path.join(tools, "bad_driver.py"),
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "r = subprocess.run([SDK, copy, 'run'], capture_output=True, timeout=420)\n", "\n")
        new, _s, _n, _l = check(tmp, none_al)
        ok.append(("②run+capture_output ⇒ 命中 OC-1", any("OC-1 bad_driver.py" in x for x in new),
                   str(new)[:120]))

        # ③ 超预算日志 ⇒ 报 OC-2（顶层）
        wb_io.write_checked(os.path.join(tools, "_big_probe.log"), "x" * (LOG_LIMIT + 1000), "\n")
        new, _s, _n, _l = check(tmp, none_al)
        ok.append(("③日志超预算 ⇒ 命中 OC-2", any("OC-2 tools/_big_probe.log" in x for x in new),
                   str(new)[:120]))

        # ④ 豁免登记后 ⇒ 不再报，且**不**算失效（仍在违规）
        al = os.path.join(tmp, "al.json")
        _write_fixture(al, {"bad_driver.py": {"why": "自检", "ref": "-", "date": "2026-10-15"}})
        new, stale, _n, _l = check(tmp, al)
        ok.append(("④豁免登记 ⇒ 该条不再报且不失效",
                   all("bad_driver.py" not in x for x in new) and stale == [], str(stale)))

        # ⑤ 豁免失效：登记项已不违规 ⇒ 报失效（防橡皮图章）
        wb_io.write_checked(
            os.path.join(tools, "bad_driver.py"),
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "r = subprocess.run([SDK, copy, 'run'], timeout=420)\n", "\n")
        _new, stale, _n, _l = check(tmp, al)
        ok.append(("⑤登记项已不违规 ⇒ 报豁免失效", stale == ["bad_driver.py"], str(stale)))

        # ⑥ docstring 引号数为**奇数**时，三引号必须整段吞掉 —— 否则该文件全文被涂空、
        #    真违规调用点一个都看不见（实测漏掉 `_run_act14amb...`／`_run_p15music...` 两条 OC-1）
        f6 = ('"""doc：正文里有 "run" 且落单一个 " 引号\n'
              'line2\n'
              '"""\n'
              "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
              "r = subprocess.run([SDK, copy, 'run'], capture_output=True)\n")
        wb_io.write_checked(os.path.join(tools, "odd_quote_driver.py"), f6, "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        hit6 = [x for x in _new if "OC-1 odd_quote_driver.py" in x]
        ok.append(("⑥奇数引号 docstring 之后仍能发现调用点（且行号＝5）",
                   bool(hit6) and ":5 " in hit6[0], str(_new)[:160]))

        # ⑦ 射程为空（没有驱动）⇒ 由 main 判 rc=2
        empty = tempfile.mkdtemp(prefix="oc_empty_")
        try:
            os.makedirs(os.path.join(empty, "tools"))
            _n5, _s5, nd0, _l5 = check(empty, os.path.join(empty, "none.json"))
            ok.append(("⑦无驱动 ⇒ 射程为空（nd=0）", nd0 == 0, "nd=%d" % nd0))
        finally:
            shutil.rmtree(empty, ignore_errors=True)

        # ⑧⑨⑩ 2026-10-15 体检补出的三种漏网形态（初版只认「调用点内 `"run"` 字面量」）
        wb_io.write_checked(
            os.path.join(tools, "var_cmd_driver.py"),
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "cmd = [SDK, proj, 'run']\n"
            "r = subprocess.run(cmd, capture_output=True, timeout=420)\n", "\n")
        wb_io.write_checked(
            os.path.join(tools, "bare_name_driver.py"),
            "from subprocess import run\n"
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "r = run([SDK, proj, 'run'], capture_output=True)\n", "\n")
        wb_io.write_checked(
            os.path.join(tools, "stderr_only_driver.py"),
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "r = subprocess.run([SDK, proj, 'run'], stderr=subprocess.PIPE)\n", "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        for label, fname in (("⑧命令由变量拼出 ⇒ 命中", "var_cmd_driver.py"),
                             ("⑨`from subprocess import run` 裸名 ⇒ 命中", "bare_name_driver.py"),
                             ("⑩只抓 stderr 的管道 ⇒ 命中", "stderr_only_driver.py")):
            ok.append((label, any(("OC-1 %s" % fname) in x for x in _new), str(_new)[:100]))

        # ⑪ 子目录产物进射程、`_archive*` 冷存档不进射程
        deep = os.path.join(tools, "probe_evidence")
        arch = os.path.join(tools, "_archive_products_20200101")
        os.makedirs(deep)
        os.makedirs(arch)
        wb_io.write_checked(os.path.join(deep, "_deep.log"), "x" * (LOG_LIMIT + 10), "\n")
        wb_io.write_checked(os.path.join(arch, "_archived.log"), "x" * (LOG_LIMIT + 10), "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        ok.append(("⑪子目录产物命中、`_archive*` 不命中",
                   any("OC-2 tools/probe_evidence/_deep.log" in x for x in _new)
                   and not any("_archived.log" in x for x in _new), str(_new)[-120:]))

        # ⑫ 2026-10-15 体检修正的**假阳性回归**：清理类调用（taskkill ＋ capture）在
        #    「真启动用 DEVNULL」的脚本里 ⛔ 不得上报（实测初版把 `p.pid` 当启动点）
        wb_io.write_checked(
            os.path.join(tools, "cleanup_only_driver.py"),
            "SDK = r'C:\\Renpy\\renpy-8.5.3-sdk\\renpy.exe'\n"
            "p = subprocess.Popen([SDK, proj, 'run'], stdout=subprocess.DEVNULL, "
            "stderr=subprocess.DEVNULL)\n"
            "subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], "
            "capture_output=True, timeout=25)\n", "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        ok.append(("⑫清理类调用（taskkill＋capture，真启动用 DEVNULL）不报",
                   not any("cleanup_only_driver.py" in x for x in _new), str(_new)[:140]))
        # ⑬ OC-4：探针 append 模式写 .log 无 _trim_log ⇒ 报候选
        oc4_dir = os.path.join(tmp, "YYZA", "game")
        os.makedirs(oc4_dir)
        wb_io.write_checked(os.path.join(oc4_dir, "_bad_probe.rpy"),
                            'init python:\n'
                            '    def _log(msg):\n'
                            '        with open("tools/_bad_probe.log", "a") as f:\n'
                            '            f.write(msg)\n', "\n")
        wb_io.write_checked(os.path.join(oc4_dir, "_good_probe.rpy"),
                            'init python:\n'
                            '    def _trim_log(path, keep=25000):\n'
                            '        pass\n'
                            '    def _log(msg):\n'
                            '        with open("tools/_good_probe.log", "a") as f:\n'
                            '            f.write(msg)\n', "\n")
        wb_io.write_checked(os.path.join(oc4_dir, "_wmode_probe.rpy"),
                            'init python:\n'
                            '    def _log(msg):\n'
                            '        with open("tools/_wmode_probe.log", "w") as f:\n'
                            '            f.write(msg)\n', "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        ok.append(("⑬OC-4 append写.log无_trim_log⇒命中; w模式不报",
                   any("_bad_probe.rpy" in x for x in _new)
                   and not any("_good_probe.rpy" in x for x in _new)
                   and not any("_wmode_probe.rpy" in x for x in _new),
                   str(_new)[-160:]))
        # ⑭ A 项：第 1 实参含**嵌套括号 + 顶层逗号**（os.path.join(f(), "x.log")）也须命中；
        #     B 项：append 写 **.txt** 无 _trim_log 同样命中；两者带 _trim_log 则不报。
        wb_io.write_checked(os.path.join(oc4_dir, "_join_probe.rpy"),
                            'init python:\n'
                            '    def _dir():\n'
                            '        return "/tmp"\n'
                            '    def _log(msg):\n'
                            '        with open(os.path.join(_dir(), "_join_probe.log"),\n'
                            '                  "a", encoding="utf-8") as f:\n'
                            '            f.write(msg)\n', "\n")
        wb_io.write_checked(os.path.join(oc4_dir, "_txt_probe.rpy"),
                            'init python:\n'
                            '    def _w(text):\n'
                            '        with open("tools/_txt_probe.txt", "a") as f:\n'
                            '            f.write(text)\n', "\n")
        wb_io.write_checked(os.path.join(oc4_dir, "_join_ok_probe.rpy"),
                            'init python:\n'
                            '    def _trim_log(path, keep=25000):\n'
                            '        pass\n'
                            '    def _log(msg):\n'
                            '        with open(os.path.join("d", "_join_ok.log"),\n'
                            '                  "a") as f:\n'
                            '            f.write(msg)\n', "\n")
        _new, _s, _n, _l = check(tmp, none_al)
        ok.append(("⑭OC-4 嵌套括号open(os.path.join)与.txt均命中; 带_trim_log不报",
                   any("_join_probe.rpy" in x for x in _new)
                   and any("_txt_probe.rpy" in x for x in _new)
                   and not any("_join_ok_probe.rpy" in x for x in _new),
                   str(_new)[-200:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 96)
    print("selftest：%d/%d 通过" % (sum(1 for _t, o, _d in ok if o), len(ok)))
    print("=" * 96)
    for t, o, d in ok:
        print("%s %s%s" % ("✅" if o else "🔴", t, ("  | " + d) if not o else ""))
    return 0 if all(o for _t, o, _d in ok) else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    root = ROOT
    al = ALLOWLIST
    if "--root" in args:
        root = args[args.index("--root") + 1]
    if "--allowlist" in args:
        al = args[args.index("--allowlist") + 1]

    new, stale, n_drivers, n_launchers = check(root, al)
    print("=" * 96)
    print("探针输出契约（OC-1 run 被抓管道 ／ OC-2 产物超预算 ／ OC-4 探针日志无截断）｜ 射程 %d 个候选驱动"
          "（其中 %d 个有「启动 run」调用点＝疑似真启动）｜ 预算 %d B"
          % (n_drivers, n_launchers, LOG_LIMIT))
    print("=" * 96)

    if n_drivers == 0:
        print("🔴 射程为空：一个启动 Ren'Py 的驱动都没扫到 ⇒ 本器无法判定（rc=2）")
        return 2

    limit = len(new) if "--all" in args else 40
    if new:
        print("⛔ 未登记候选 %d 个（显示前 %d）：" % (len(new), min(limit, len(new))))
        for x in new[:limit]:
            print("   - %s" % x)
    if stale:
        print("⛔ 豁免失效 %d 个（登记项已不再违规／文件已删）⇒ 请从豁免表删除：" % len(stale))
        for x in stale:
            print("   - %s" % x)
    if not new and not stale:
        print("✅ 全部驱动遵守输出契约（run 不抓管道、产物未超预算）")

    print()
    print("结论：未登记候选 %d ／ 豁免失效 %d ⇒ rc=%d" % (len(new), len(stale),
                                                          1 if (new or stale) else 0))
    print("   豁免表 tools/output_contract_allowlist.json（键＝相对 tools/ 的路径；登记制："
          "老的一次性脚本可登记，⛔ 新驱动一律照契约写）")
    return 1 if (new or stale) else 0


if __name__ == "__main__":
    sys.exit(main())
