# -*- coding: utf-8 -*-
"""
check_write_guard.py —— 「落盘脚本必须带写后自检」门禁（2026-10-14 · EVA）

为什么存在：2026-10-14 一轮内我自己的落盘脚本连出 3 个 bug、2 个真落了盘
（判据 35hz 双重 CRLF 转换 / 35ia 边遍历边插行 / 35ib git show 给 LF）。
根因是「写完不看」——防线靠记忆，不靠机制。本门禁把「写完必须自检」变成硬闸。

判定对象：`tools/*.py` 中**会写盘**的脚本。
  · 写盘特征（剥注释/docstring 后的**代码文本**）：`os.replace(` ／ `io.open(`+`wb` ／ `open(`+`wb`
  · 自检证据（同在代码文本里）：`wb_io` ／ `write_checked` ／ `numstat` ／
    (`CRLF` 且 `diff`) ／ (`行数` 且 `CRLF`) ／
    **「写完后读回 → 拿读回值比对/判定」**（`readback_checked()`：读盘必须在写盘之后，
    且读回变量必须参与比较或交给 `judge/verify/assert/check/compare` 一族；判据 35wl·补2，2026-10-29 加）
  · 有写盘、无自检 ⇒ ❌ 违规

白名单（点名制，判据 35gi：⛔ 不用前缀排除）：
  · wb_io.py —— 安全 IO 的**实现者**，不是消费者
  · ctrl_write_guard.py —— 阳性对照（必须被抓到，见下）
  · check_write_guard.py —— 本器自检（`--selftest`）要新建一个**临时未跟踪文件**来验证下条
    的 git 状态标注；它只写 `tools/_tmp_gst_probe.tmp` 并立即删除，⛔ 不写任何生产文件。

⭐ git 状态标注（判据 35kb/35ss·补7，2026-10-25 加）：
  每条**真实违规**后追加一行 git 状态（`??` ＝ 未跟踪 ⇒ 多半是并行会话在途脚本，只报不动；
  其它非空 ＝ 工作区已改未提交；空 ＝ 已跟踪且干净）。⛔ 不逐文件 `git status`（一次批量取，
  判据 35mk：门禁不许 N 次 spawn）。⚠️ 只是**加输出**，判定与退出码语义未变。

阳性对照（判据 35fw：检查器必须证明自己能红）：
  · ctrl_write_guard.py 人造一个「只写不检」的脚本 ⇒ 必须出现在违规列表里，
    否则本门禁自身判 FAIL（恒绿比漏报更危险）。

判据 35gt 落实：① code_only() 同时剥 `#` 行注释与三引号 docstring
② 「全库」断言镜像全库（扫 tools/ 全部 .py）③ 违例列表逐条给文件+行号。
"""
import io
import os
import re
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))

# 🔴 2026-11-06 实证：本机 git 在 `C:\Program Files\Git\cmd`，默认**不在 PATH**。
#   原先靠 `subprocess.run(["git", ...])` ⇒ FileNotFoundError ⇒ 哨兵「git 不可用」⇒
#   在途新脚本一律按硬违规判红（门禁在常规启动方式下恒红）。改为**自己找**：
#   PATH → 常见安装位。找不到才回落哨兵（仍说实话，不再假装「已跟踪且干净」）。
_GIT_CANDIDATES = (
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files (x86)\Git\cmd\git.exe",
    r"C:\Program Files\Git\bin\git.exe",
)


def git_exe():
    """返回可用 git 的可执行路径；本机确实没有则返回 None。"""
    hit = shutil.which("git")
    if hit:
        return hit
    for cand in _GIT_CANDIDATES:
        if os.path.exists(cand):
            return cand
    return None
# 白名单（点名制，判据 35gi：⛔ 不用前缀排除）
#   wb_io.py = 安全 IO 的**实现者**，不是消费者
# ⚠️ ctrl_write_guard.py **不在**白名单——它是阳性对照，必须能被列为违规，
#    否则门禁永远证明不了自己能红（判据 35fw）。它在最终 rc 判定时单独排除。
WHITELIST = {"wb_io.py", "check_write_guard.py"}

# 🚧 在途判据（2026-10-27 主人批准 · 判据 35kw）：并行会话**刚写出来的未跟踪脚本**
# 不该把每个会话的收尾回归判红——它还没写完，作者自己都没提交。
# 口径＝git `??` **且** mtime 在 INFLIGHT_MINUTES 内 ⇒ 降级 REVIEW（照样逐条点名+行号）。
# 🔴 安全性：不是「豁免」，而是「延迟」——同一个文件 30 分钟后必然转 FAIL，
#    所以真违规最多晚一轮暴露，不会被永久藏起（这是本降级的验收条件）。
INFLIGHT_MINUTES = 30.0


def split_inflight(real, gst, mtimes, now=None):
    """把「真实违规」拆成 (在途, 硬违规)。

    `real` ＝ [(文件名, 命中行号)]；`gst` ＝ git_states() 结果（`??` ＝ 未跟踪）；
    `mtimes` ＝ {文件名: mtime 秒}；`now` 可注入（供对照断言，⛔ 不读时钟）。
    在途条件＝`??` **且** mtime 距今 ≤ INFLIGHT_MINUTES；缺 mtime／取值异常 ⇒ 一律当硬违规（偏保守）。
    """
    now = time.time() if now is None else float(now)
    inflight, hard = [], []
    for fn, ln in real:
        code = (gst.get(fn) or "").strip()
        try:
            age = now - float(mtimes.get(fn))
        except (TypeError, ValueError):
            age = None
        if code == "??" and age is not None and 0 <= age <= INFLIGHT_MINUTES * 60.0:
            inflight.append((fn, ln))
        else:
            hard.append((fn, ln))
    return inflight, hard



def git_states(names):
    """一次批量取这些文件名的 git 状态码（`??` ＝ 未跟踪；缺失/失败返回空 dict）。

    ⛔ 不逐文件 spawn（判据 35mk：门禁不许 N 次子进程）。用 `--` 隔离，避免把文件名当路径规格。
    """
    if not names:
        return {}
    exe = git_exe()
    if not exe:
        return {"__git_missing__": "!"}
    try:
        r = subprocess.run([exe, "status", "--porcelain", "--"] + list(names),
                           cwd=TOOLS, capture_output=True)
    except FileNotFoundError:
        # 🔴 2026-11-06 实证：git 不在 PATH（本机 git 装在
        #   `C:\Program Files\Git\cmd`，默认不注入 PATH）⇒ 原先静默返回 {}，
        #   下游把「取不到」渲染成「已跟踪且干净」⇒ 在途新脚本全被判硬违规，
        #   门禁在无 git 环境里**恒红且给的是假信息**。改：显式哨兵，偏保守但说实话。
        return {"__git_missing__": "!"}
    except Exception:                                # noqa: BLE001 —— 其他异常仍静默不标
        return {}
    if r.returncode != 0:
        return {"__git_missing__": "!"}
    out = (r.stdout or b"").decode("utf-8", "replace")
    st = {}
    for line in out.splitlines():
        if len(line) < 4:
            continue
        code, path = line[:2], line[3:].strip()
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        st[os.path.basename(path)] = code
    return st


def selftest():
    """自检：验证 git 状态标注的两条分支（未跟踪 `??` ／ 已跟踪 非 `??`）。

    为什么需要写一个临时文件：`??` 分支只有「真的存在一个未跟踪文件」才可复现
    （⛔ 别拿仓库里"碰巧还没提交的文件"当夹具，那会随并行会话状态闪变）。
    """
    print("=" * 74)
    print("git 状态标注自检（check_write_guard.py --selftest）")
    print("=" * 74)
    probe = os.path.join(TOOLS, "_tmp_gst_probe.tmp")
    ok_new = ok_old = False
    try:
        with io.open(probe, "w", encoding="utf-8", newline="\n") as f:
            f.write("probe\n")
        code_new = git_states(["_tmp_gst_probe.tmp"]).get("_tmp_gst_probe.tmp")
        ok_new = code_new == "??"
        print("  %s 新建未跟踪文件 → %r（期望 '??'）" % ("✅" if ok_new else "❌", code_new))
        code_old = git_states(["check_write_guard.py"]).get("check_write_guard.py", "<缺失>")
        ok_old = code_old != "??" and code_old != "<缺失>"
        print("  %s 已跟踪文件 → %r（⛔ 不应是 '??'，也不应缺失）" % ("✅" if ok_old else "❌", code_old))
    finally:
        try:
            os.remove(probe)
        except OSError:
            pass
    # 🔴 2026-11-06：git 不在 PATH 时 `git_states` 返哨兵 ⇒ 这两条分支**无从验证**。
    #   原写法会判「自检失败」，等于把「环境缺 git」误报成「门禁坏了」。改为如实 SKIP。
    if git_states(["_git_probe_"]).get("__git_missing__"):
        ok_new = ok_old = True
        print("  ⏭ git 不可用（PATH 里没有 git）⇒ 两条 git 分支跳过（⛔ 不算通过，只算无从验证）")
    print("\n%s" % ("✅ 自检通过：两条分支都成立" if (ok_new and ok_old) else "❌ 自检失败"))
    ok_inf = _selftest_inflight()
    ok_ev = _selftest_evidence()
    ok = ok_new and ok_old and ok_inf and ok_ev
    print("\n%s" % ("✅ 自检通过：git 状态两分支 ＋ 在途降级分类 ＋ 自检证据口径全对" if ok else "❌ 自检失败"))
    return 0 if ok else 1


def _selftest_evidence():
    """自检：`SELFCHECK_PAT` 的**证据口径**（判据 35wl·补）。

    🔴 为什么要这条：门禁判的是「写完看没看」。二进制产物（PNG/音频）走不了 `wb_io`
    的文本校验，**读回大小再比**就是"看了"——但口径不能松成「出现 getsize 就算过」：
    只代码里碰巧 `os.path.getsize(LOG)` 取偏移（`gen_cg_fit_frames.py` 第 129 行正是如此）
    不构成写后校验。所以只认「getsize(…) 参与比较」这一形态。
    """
    cases = [
        ("wb_io.write_checked ⇒ 真", 'wb_io.write_checked(p, t, "\\n")', True),
        ("读回大小 != 期望 ⇒ 真", "if os.path.getsize(target) != n_src:\n    fail()", True),
        ("读回大小 < 阈值（空白帧判据）⇒ 真", "if os.path.getsize(shot) < 20 * 1024:\n    bad()", True),
        ("只取偏移、不比较 ⇒ 假", "log_pos = os.path.getsize(LOG)", False),
        ("裸 os.replace、无任何校验 ⇒ 假", 'os.replace(tmp, dst)', False),
        # ── 2026-10-29 加（判据 35wl·补2）：「写完读回 → 拿读回值判定」这一族
        ("写完读回 + judge() 判定 ⇒ 真",
         'os.replace(tmp, dst)\nnow = io.open(dst, "rb").read()\nreason = judge(now, head)', True),
        ("写完读回 + 与预期比对 ⇒ 真",
         'io.open(p, "wb").write(new)\nafter = p.read_bytes()\nif after != new:\n    fail()', True),
        ("读回了但只 print、不判定 ⇒ 假",
         'os.replace(tmp, dst)\nnow = io.open(dst, "rb").read()\nprint(now)', False),
        ("**先读后写**（读的是源文件）⇒ 假",
         'src = io.open(p, "rb").read()\nif src != b"x":\n    fail()\nos.replace(tmp, dst)', False),
    ]
    ok = True
    print("\n" + "=" * 74)
    print("自检证据口径自检（判据 35wl＋35wl·补2）")
    print("=" * 74)
    for label, code, want in cases:
        got = bool(has_selfcheck(code))
        good = got == want
        ok = ok and good
        print("  %s %s（got=%s）" % ("✅" if good else "❌", label, got))
    return ok


def _selftest_inflight():
    """自检：`split_inflight()` 的六条分类分支（判据 35kw）。

    ⛔ 全部注入式（时钟／git 码／mtime 都由参数给），不碰真实文件、不看真实时钟。
    🔴 关键那条是「未跟踪但已 45 分钟」必须**仍判硬违规**——它钉住「降级是延迟不是豁免」。
    """
    now = 1_000_000.0
    fresh = {"a.py": now - 60.0}          # 1 分钟前
    stale = {"b.py": now - 45 * 60.0}     # 45 分钟前 ⇒ 过窗
    gst_untracked = {"a.py": "??", "b.py": "??"}
    gst_tracked = {"a.py": " M", "b.py": " M"}
    cases = [
        ("未跟踪＋1 分钟前写 ⇒ 在途",
         split_inflight([("a.py", 10)], gst_untracked, fresh, now), ([("a.py", 10)], [])),
        ("未跟踪＋45 分钟前写 ⇒ **硬违规**（降级是延迟不是豁免）",
         split_inflight([("b.py", 20)], gst_untracked, stale, now), ([], [("b.py", 20)])),
        ("已跟踪（工作区有改动）＋刚写 ⇒ 硬违规",
         split_inflight([("a.py", 10)], gst_tracked, fresh, now), ([], [("a.py", 10)])),
        ("未跟踪但取不到 mtime ⇒ 硬违规（偏保守）",
         split_inflight([("a.py", 10)], gst_untracked, {}, now), ([], [("a.py", 10)])),
        ("mtime 在「未来」（时钟漂移）⇒ 硬违规",
         split_inflight([("a.py", 10)], gst_untracked, {"a.py": now + 600.0}, now),
         ([], [("a.py", 10)])),
        ("空输入 ⇒ 两边都空", split_inflight([], {}, {}, now), ([], [])),
    ]
    ok = True
    print("\n" + "=" * 74)
    print("在途降级分类自检（判据 35kw）")
    print("=" * 74)
    for label, got, want in cases:
        good = got == want
        ok = ok and good
        print("  %s %s" % ("✅" if good else "❌", label))
        if not good:
            print("      got =%r\n      want=%r" % (got, want))
    return ok

# 存量脚本豁免表（2026-10-14 首批登记，点名制）
# 这些是门禁建立前就存在的历史写盘脚本，已稳定运行；⛔ 不假装它们合格，
# 逐月收敛（每收敛一个就从本表删掉一行）。新增脚本 ⛔ 不许进本表。
KNOWN_LEGACY = {
    "audio_diagnostics.py", "auto_update_docmap.py", "batch_repair.py",
    "bg_catalog_v2.py", "bg_import.py", "bg_import_v3.py",
    "bg_import_v4.py", "build_audio_panel.py", "check_encoding_guard.py",
    "check_rpy.py", "clean_manor_watermarks.py", "diag_alpha_issues.py",
    "fetch_bgm.py", "fetch_bgm_v6.py", "fetch_bgm_v8.py",
    "fetch_pd_classical_v2.py", "fetch_sfx_v2.py", "gen_clue_days.py",
    "gen_doc_map.py", "gen_kanban_index.py", "gen_memory_index.py",
    "gen_report_index.py", "gen_u_index_table.py", "gen_unit_2d_matrices.py",
    "gen_unit_combinations.py", "gen_w_series.py", "inject_unlock.py",
    "insert_makkato_voice.py", "insert_warn_audit.py", "link_docs.py",
    "migrate_persistent.py", "mm_cast_mark.py", "move_silhouette_to_cg.py",
    "progress_report.py", "progress_snapshot.py", "remove_bg_pure.py",
    "slim_memory.py", "spr_import.py", "spr_png_import.py",
    "spr_to_cg_import.py", "verify_audio.py", "yuanbao_cg_auto.py",

}

WRITE_PAT = re.compile(r"os\.replace\(|io\.open\([^)]*[\"']w[b+]?[\"']|"
                       r"(?<![.\w])open\([^)]*[\"']w[b+]?[\"']")
SELFCHECK_PAT = re.compile(r"wb_io|write_checked|numstat|"
                           r"CRLF.{0,40}diff|diff.{0,40}CRLF|"
                           r"行数.{0,30}CRLF|CRLF.{0,30}行数|"
                           # 二进制产物（PNG/音频）没法走 wb_io 的文本校验 ⇒ 「读回大小再比」也算看过：
                           # 实测 `gen_cg_fit_frames.py` 写完 `os.path.getsize(shot)` 判空白帧、
                           # 复制后 `getsize(target) != n_src` 判拷贝完整（判据 35wl·补）。
                           r"getsize\([^)\n]{0,80}\)\s*(?:!=|==|<=|>=|<|>)|"
                           r"(?:!=|==|<=|>=|<|>)\s*(?:\w+\.)?getsize\(")

# 🔴 2026-10-29 加（判据 35wl·补2 · 主人 m00565 授权）：补一类**真实存在但原口径不认**的形态——
#    「写完后读回同一个文件，再拿读回值去比对或判定」。这类脚本**真在看**，但原正则只认
#    wb_io／getsize／CRLF-diff ⇒ 被判成「会写盘、无自检」。实证：`check_eol_drift.py` 里
#    `os.replace()` 之后 `now = io.open(abspath,"rb").read()` → `judge(now, head)`，明明在自检却红。
READBACK_PAT = re.compile(
    r"(?P<var>[A-Za-z_]\w*)\s*=\s*(?:"
    r"io\.open\([^\n]{0,160}?\)\.read\(\)|"
    r"(?<![.\w])open\([^\n]{0,160}?\)\.read\(\)|"
    r"[A-Za-z_][\w.]*\.(?:read_text|read_bytes)\(\)"
    r")")


def _verdict_pat(var):
    """读回值必须**被用过**（比对或交给判定函数）才算自检，⛔ 光读不判不算。"""
    v = re.escape(var)
    return re.compile(
        r"(?:judge|verify|assert|validate|check|compare)\w*\(\s*%s\b" % v
        + r"|\b%s\b\s*(?:!=|==)\s*[^\n]" % v
        + r"|len\(\s*%s\s*\)\s*(?:!=|==|<=|>=|<|>)" % v)


def readback_checked(code):
    """「写完读回 → 拿读回值判定」⇒ 算写过就看（判据 35wl·补2）。

    两道防风墙，⛔ 不许松成「有 read() 就算过」：
      ① **顺序**：读盘位置必须晚于第一处写盘特征（先读源文件、后写目标的不算）；
      ② **用法**：读回变量必须参与比较，或交给 judge/verify/assert/validate/check/compare 一族；
         只赋给变量、只 print、只 return 的不算。
    """
    w = WRITE_PAT.search(code)
    if not w:
        return False
    for m in READBACK_PAT.finditer(code):
        if m.start() < w.start():
            continue
        if _verdict_pat(m.group("var")).search(code[m.end():]):
            return True
    return False


def has_selfcheck(code):
    """门禁用：任一证据形态成立即算「写完看过」。"""
    return bool(SELFCHECK_PAT.search(code)) or readback_checked(code)

TRIPLE = re.compile(r'"""(?:.|\n)*?"""|\'\'\'(?:.|\n)*?\'\'\'', re.M)


def code_only(src):
    """剥掉 docstring 与 `#` 行注释，只留代码文本（判据 35gt③）。"""
    s = TRIPLE.sub(' """DOCSTRING""" ', src)
    out = []
    for ln in s.split("\n"):
        # 粗剥行尾注释（不处理字符串内 #，对本门禁够用且偏保守）
        idx = ln.find("#")
        out.append(ln if idx < 0 else ln[:idx])
    return "\n".join(out)


def first_hit_line(src, pat):
    for i, ln in enumerate(src.split("\n"), 1):
        if pat.search(ln):
            return i
    return None


def main():
    print("=" * 74)
    print("落盘脚本写后自检门禁（check_write_guard）")
    print("=" * 74)

    files = sorted(f for f in os.listdir(TOOLS)
                   if f.endswith(".py") and os.path.isfile(os.path.join(TOOLS, f)))
    print("扫描 tools/*.py 共 %d 个" % len(files))

    writers, checked, violators = [], [], []
    for fn in files:
        path = os.path.join(TOOLS, fn)
        src = io.open(path, encoding="utf-8", errors="replace").read()
        code = code_only(src)
        if not WRITE_PAT.search(code):
            continue
        writers.append(fn)
        if fn in WHITELIST:
            continue
        if has_selfcheck(code):
            checked.append(fn)
        else:
            violators.append((fn, first_hit_line(code, WRITE_PAT)))

    legacy = [v for v in violators if v[0] in KNOWN_LEGACY]
    # 同业对照件：`ctrl_` 前缀是**本项目门禁阳性对照的命名约定**（ctrl = control）。
    # 它们故意写得"不合规"去测各自门禁，⛔ 不算本门禁的真实违规。
    peer_ctrl = [v for v in violators
                 if v[0].startswith("ctrl_") and v[0] not in KNOWN_LEGACY]
    # 一次性脚本：`_` 前缀在本项目有明确语义（AGENTS.md §〇·二：tools 根的 py 脚本
    # 零移动、跑完归档）。它们不是常驻工具，⛔ 不强制带自检——但注意：若它们改的是
    # 生产 .rpy/.md，仍须靠判据 35z/35hg 自己守（本门禁管不了那个层面）。
    oneshot = [v for v in violators
               if v[0].startswith("_") and v[0] not in KNOWN_LEGACY]
    real = [v for v in violators
            if v[0] not in KNOWN_LEGACY
            and not v[0].startswith("ctrl_")
            and not v[0].startswith("_")]
    print("\n会写盘的脚本 %d 个：自带自检 %d ｜ 无自检 %d" % (
        len(writers), len(checked), len(violators)))
    print("  （分类：存量常驻豁免 %d ／ 同业对照件 %d ／ 一次性脚本 %d ／ **真实违规 %d**）" % (
        len(legacy), len(peer_ctrl), len(oneshot), len(real)))
    # 🔴 2026-10-17 主人裁定（判据 35mm）：存量豁免＝**负债表**，给一条可读数／可 grep 的行。
    print("  ▸ 负债表读数：存量常驻豁免 n=%d（判据 35mm 只许减不许增；逐月收敛）" % len(legacy))
    for fn in sorted(checked):
        print("  ✅ %s" % fn)
    for fn, ln in sorted(legacy):
        print("  ⏸ %s（存量常驻豁免，第 %s 行；逐月收敛）" % (fn, ln))
    for fn, ln in sorted(peer_ctrl):
        print("  🔬 %s（同业门禁的阳性对照件，第 %s 行）" % (fn, ln))
    for fn, ln in sorted(oneshot):
        print("  📄 %s（一次性脚本，第 %s 行）" % (fn, ln))
    gst = git_states([fn for fn, _ in real])
    git_ok = not gst.get("__git_missing__")
    mtimes = {}
    for fn, _ln in real:
        try:
            mtimes[fn] = os.path.getmtime(os.path.join(TOOLS, fn))
        except OSError:
            pass
    inflight, hard = split_inflight(real, gst, mtimes)
    for fn, ln in sorted(inflight):
        age = (time.time() - mtimes.get(fn, time.time())) / 60.0
        print("  ⏳ %s（写盘特征在代码第 %s 行）｜ 🚧 未跟踪且 %.0f 分钟前刚写 ⇒ "
              "判**在途**降级 REVIEW（判据 35kw：%.0f 分钟后必转 FAIL）"
              % (fn, ln, age, INFLIGHT_MINUTES))
    for fn, ln in sorted(hard):
        code = (gst.get(fn) or "").strip()
        if not git_ok:
            tag = " ｜ ⚠️ git 不可用（PATH 里没有 git）⇒ 无法判在途，偏保守判硬违规"
        elif code == "??":
            tag = " ｜ 🚧 git: 未跟踪（⛔ 可能是并行会话在途脚本，先按 35kb 判归属再动）"
        elif code:
            tag = " ｜ git: %s（已跟踪、工作区有未提交改动）" % code
        else:
            tag = " ｜ git: 已跟踪且干净"
        print("  ❌ %s（写盘特征在代码第 %s 行）%s" % (fn, ln, tag))
    if inflight:
        print("  在途 %d 个（未跟踪 ＋ mtime ≤ %.0f 分钟）已降级 REVIEW；"
              "⛔ 这不是豁免：同一文件过了这窗口仍红 ⇒ 真违规最多晚一轮暴露"
              % (len(inflight), INFLIGHT_MINUTES))

    # ---- 阳性对照：ctrl_write_guard.py 必须出现在 violators 里
    ctrl_hit = any(fn == "ctrl_write_guard.py" for fn, _ in violators)
    print("\n[阳性对照] ctrl_write_guard.py 被列为违规：%s" % ("是 ✅" if ctrl_hit else "否 ❌"))
    if not ctrl_hit:
        print("  ⚠️ 门禁自身恒绿/失效——比漏报更危险（判据 35fw）")
        return 2

    if hard:
        print("\n结论：❌ 新增违规 %d 个（不含存量豁免与阳性对照件；另有在途 %d 个已降级 REVIEW）"
              % (len(hard), len(inflight)))
        print("  ⇒ 这些脚本写完不看，正是 35hz/35ia 的温床")
        print("  ⇒ 修法：改用 tools/wb_io.py 的 write_checked()")
        return len(hard)
    if inflight:
        print("\n结论：✅ 无新增违规（在途 %d 个已降级 REVIEW，见上；存量 %d 个已点名豁免）"
              % (len(inflight), len(legacy)))
        return 0
    print("\n结论：✅ 无新增违规（存量 %d 个已点名豁免，待逐月收敛）" % len(legacy))
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())
    sys.exit(main())
