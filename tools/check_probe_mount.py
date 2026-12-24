# -*- coding: utf-8 -*-
"""check_probe_mount.py —— 真机探针**挂载位置**门禁（2026-10-26 新建）。

⭐ 为什么需要本器（判据 35mx 机器化）：
   Ren'Py boot 顺序是 `splashscreen → 主菜单（等用户点击）→ label start`。
   ⇒ **不点「开始游戏」，`label start` 永不执行**。
   ⚠️ 2026-11-01 订正：本行原文写「`RENPY_SKIP_MAIN_MENU=1` 在本项目实测无效」——**该说法是错的**。
      判据 35jx（2026-10-30 读 SDK `00start.rpy:300`）证明「存在即跳过」；
      2026-11-01 A/B 实测：同一探针带该变量 4.6s 跑通、不带则 55s 超时零产物。
      真正的坑是**每个调用方都得记得传**：`tools/_run_migrated_probes.py`（**该脚本已退役，现不存在**）曾主动 `del`
      掉该变量 ⇒ 探针「rc=0 但零产物」，事后被误记成「挂 start 必不执行」。
      ⇒ 结论不变、理由要改：探针仍须挂 `splashscreen`，为的是**不依赖调用方**。
   ⇒ 探针门控若挂在 `main.rpy` 的 `label start` 下，**跑多久都拿不到结果**
     （rc=0 但零产物），而调用者只会看到「探针没反应」，极难归因。

📌 本仓已**两次**踩同一个坑（均由判据 35mx 记录）：
   · 2026-10-14 音频探针挂 start ⇒ 真机跑 107s、rc=0、零结果
   · 2026-10-26 鸦 DLC 音频探针又挂 start ⇒ 连续 3 次试错（沙箱/dummy/GPU）才查出根因
   ⇒ 第二次之后判定：**必须机器拦**，⛔ 不能再靠人记。

本器查什么（只查挂载位置，⛔ 不验探针内部逻辑）：
   ① `main.rpy` 的 `label start` 段内，**不许**出现指向探针 label 的 `jump`；
   ② `label splashscreen`（`_voice_probe.rpy`）**必须存在**——它是全项目唯一 boot 期
      确定执行的入口，探针只能挂在那里；
   ③ 反向检查：若某探针 label 只被 `start` 引用、未被 `splashscreen` 引用 ⇒ 违规点名；
   ④ 探针 label 的命名识别：`_*probe*` / `_*_entry` / `_*_shot*` / `_*_walk*` 等（见 RE_PROBE_LABEL）；
   ⑤ 门控顺序审计（判据 38bt · 2026-11-08 加）：splashscreen 内登记探针 jump **非首位** ⇒ WARN；
      现存遗留 flag 文件正武装某前置门控且其后有登记探针 ⇒ 点名截胡风险（WARN）。

🔴 退出码语义（判据 35pe/35pd，gate 必须可红）：
     rc=0 ＝ 无 start 挂探针、splashscreen 存在、登记产物均在登记路径（PASS）
     rc=1 ＝ 存在违规（逐条点名文件:行号 + 探针 label）
             **或**登记产物被归档搬走（2026-11-07 加：归档区有副本 ⇒ 本器读不到真值）
     rc=2 ＝ 扫描面为空（main.rpy 或 splashscreen 读不到 ⇒ 判「不可信」，⛔ 不许当绿；判据 35ny）

⚠️ 口径（⛔ 别退回）：
   ① **必须剥 `#` 注释再扫**：迁移后常留「原挂点已迁走」的说明注释，不剥必假阳。
   ② `main.rpy` 里 `label start` 的段范围＝从 `label start:` 到下一个顶层 `label`。
   ③ 探针 label 识别**宁可宽**：漏检的代价是「探针静默失效」（本器存在的理由），
      误检的代价只是多看一眼注释。
   ④ ⛔ 本器**没有**白名单常量（`ALLOW_START_JUMPS` 从未实现过，别去找）：
      「正常剧情跳转不受影响」是靠 RE_PROBE_LABEL 只匹配探针名做到的——
      只拦「指向探针 label」的 jump，不拦所有 jump。

⛔ 只读：不写盘、不改任何文件。`--game` 仅用于阳性对照（指到沙箱副本）。
"""
import argparse
import fnmatch
import glob
import io
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")

# 归档区／回收站前缀（只读回查用 · 与 `tools/archive_guard.py:ARCHIVE_GLOBS` 同口径）
ARCHIVE_ROOTS = ("tools/_archive*", "tools/_rollback*", ".trash")


def _archive_index(repo=None):
    """一次遍历归档区，建 `{文件名: [绝对路径, ...]}` 索引（⛔ 不写盘、不改任何东西）。

    ⭐ 只在**登记路径查不到产物**时才建索引（懒加载），正常全绿时零开销。
    """
    repo = repo or REPO
    idx = {}
    for root_pat in ARCHIVE_ROOTS:
        pat = os.path.join(repo, root_pat.replace("/", os.sep))
        for base in sorted(glob.glob(pat)):
            if not os.path.isdir(base):
                continue
            for dirpath, _dirnames, filenames in os.walk(base):
                for fn in filenames:
                    idx.setdefault(fn, []).append(os.path.join(dirpath, fn))
    return idx


def _archived_hits(pats, idx):
    """按登记的产物路径在归档索引里找同名/同通配的副本，返回绝对路径列表。"""
    out = []
    for pat in pats:
        bn = str(pat).replace("\\", "/").rsplit("/", 1)[-1]
        if any(ch in bn for ch in "*?["):
            for name in sorted(idx):
                if fnmatch.fnmatch(name, bn):
                    out.extend(idx[name])
        else:
            out.extend(idx.get(bn) or [])
    return out


def _rel(p, repo=None):
    repo = repo or REPO
    try:
        return os.path.relpath(p, repo).replace("\\", "/")
    except ValueError:
        return p


MAIN_FILE = "main.rpy"
SPLASH_CANDIDATES = ("_voice_probe.rpy",)

# ============================================================================
# 探针 → 期望产物清单（2026-10-26 加 · 产物新鲜度校验的唯一事实源）
#
# ⭐ 为什么光查挂载位置不够（本轮实证）：12 个探针原挂 `label start` ⇒ 全部永不执行，
#   其中 **11 个自 2026-10-09 立号起从未产出过任何结果**。可它们「挂在 splashscreen」
#   这条一旦修好，检查器就绿了 —— **挂对了 ≠ 真的跑过**。
#   ⇒ 必须再验「产物是否存在、是否新鲜」。
#
# 📌 新增探针时**必须**在此登记产物路径（否则会报「未登记」，⛔ 不许静默逃逸）。
#    截图类探针产物是 PNG 通配，用 glob。
# ============================================================================
PROBE_MANIFEST = [
    ("YYZA_L5_HARDCORE_PROBE",      "_l5_hardcore_probe_entry",
     ["tools/_l5_hardcore_probe_result.txt"], "L5 高难结局门控"),
    ("YYZA_VIEW_C_PROBE",           "_view_c_probe_entry",
     ["tools/_view_c_probe_result.txt"], "视图C 全案时序数据契约"),
    ("YYZA_SOLUTION_GALLERY_PROBE", "_solution_gallery_probe_entry",
     ["tools/_solution_gallery_probe_result.txt"], "解答页签数据契约"),
    ("YYZA_SG_SHOT",                "_solution_gallery_shot_entry",
     ["tools/_sg_shot_*.png"], "解答页真机截图"),
    ("YYZA_SG_UNLOCK",              "_sgu_probe_entry",
     ["tools/_sg_unlock_probe_result.txt"], "解答逐条解锁门槛"),
    ("YYZA_SI_PROBE",               "_si_probe_entry",
     ["tools/_si_probe_result.txt"], "通道G 三层应答"),
    ("YYZA_HS_SHOT",                "_hypothesis_proof_shot_entry",
     ["tools/_hs_shot_*.png"], "卡面『证』视图截图"),
    ("YYZA_DRIVE_GAP",              "_drive_gap_entry",
     ["tools/_drive_gap_result.txt"], "drive 门控覆盖"),
    ("YYZA_U2_DEPLOY",              "_u2_deploy_entry",
     ["tools/_u2_deploy_result.txt"], "U-2 通道投放"),
    ("YYZA_DENOM",                  "_denom_entry",
     ["tools/_denom_result.txt"], "零分母"),
    ("YYZA_SG_MIN",                 "_sg_min_entry",
     ["tools/_sg_min_test.txt"], "最小化隔离测试"),
    ("YYZA_BIRD_SHOT",              "_bird_probe_shot_entry",
     ["tools/_bird_shot_*.png"], "鸦DLC 独立手账提交截图"),
    ("YYZA_NOHU_AUDIO_PROBE",       "_nohu_audio_probe_entry",
     ["_nohu_audio_probe.txt"], "鸦DLC 音频接线（回读 get_playing）"),
    ("YYZA_W_SERIES_PROBE",         "_w_series_probe_entry",
     ["tools/_w_series_probe_result.txt"], "文件22.5 W系列 P7-b 门控（证伪一环全链倒）"),
    ("YYZA_MATRIX_SHOTS_PROBE",     "_matrix_shots_entry",
     ["tools/_shot_presence_timeline_*.png", "tools/_shot_co_conspiracy_*.png",
      "tools/_shot_dead_relay_tab.png", "tools/_matrix_shots_probe.log"],
     "三矩阵 UI 截图（22.2/11.3/22.4 · 2026-11-08 重建）"),
]

# 探针 label 识别（宽口径）：下划线开头 + probe/entry/shot/walk/deploy/gap/denom 等
RE_PROBE_LABEL = re.compile(
    r"^_(?:\w*(?:probe|entry|shot|walk|deploy|gap|denom|wire|verify|trace)\w*)$",
    re.I,
)
RE_LABEL = re.compile(r"^label\s+([A-Za-z_][A-Za-z0-9_]*)\s*:", re.M)
RE_JUMP = re.compile(r"""^\s*jump\s+(?:expression\s+["']([A-Za-z_][A-Za-z0-9_]*)["']|([A-Za-z_][A-Za-z0-9_]*))""", re.M)


def strip_comments(text):
    """剥 `#` 行注释（引号状态机；⛔ 不能简单 split('#')）。保留行号。"""
    out = []
    for line in text.split("\n"):
        quote = None
        cut = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "#":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


def label_spans(text):
    """返回 [(label 名, 起始行号, 结束行号)]（1-based，闭区间）。"""
    lines = text.split("\n")
    starts = []
    for i, ln in enumerate(lines):
        m = RE_LABEL.match(ln)
        if m:
            starts.append((m.group(1), i))
    spans = []
    for k, (name, i) in enumerate(starts):
        end = starts[k + 1][1] - 1 if k + 1 < len(starts) else len(lines) - 1
        spans.append((name, i + 1, end + 1))
    return spans


def read(path):
    if not os.path.exists(path):
        return None
    return io.open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")


def main():
    ap = argparse.ArgumentParser(description="真机探针挂载位置门禁（判据 35mx）")
    ap.add_argument("--game", default=DEFAULT_GAME, help="YYZA/game 目录（阳性对照用）")
    ap.add_argument("--max-print", type=int, default=30)
    ap.add_argument("--stale-days", type=int, default=30,
                    help="产物超过 N 天未更新即 WARN（默认 30）")
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    print("=" * 78)
    print("check_probe_mount —— 真机探针挂载位置（⛔ 不许挂 label start）")
    print("=" * 78)
    print("扫描面: %s" % game)

    if not os.path.isdir(game):
        print("\n❌ 目录不存在 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    main_t = read(os.path.join(game, MAIN_FILE))
    if main_t is None:
        print("\n❌ %s 不存在 ⇒ 扫描面为空，不可信" % MAIN_FILE)
        print("=" * 78)
        return 2

    splash_t = None
    splash_name = None
    for fn in SPLASH_CANDIDATES:
        t = read(os.path.join(game, fn))
        if t is not None and "label splashscreen:" in t:
            splash_t, splash_name = t, fn
            break
    if splash_t is None:
        # 兜底：全目录找
        for base, _d, files in os.walk(game):
            for f in files:
                if f.endswith(".rpy") and f.startswith("_"):
                    t = read(os.path.join(base, f))
                    if t and "label splashscreen:" in t:
                        splash_t, splash_name = t, f
                        break
            if splash_t:
                break

    if splash_t is None:
        print("\n❌ 找不到 `label splashscreen` ⇒ 真机探针**无处可挂**，本器无法判定")
        print("   （该 label 是全项目唯一 boot 期确定执行的入口，见 _voice_probe.rpy 文件头）")
        print("=" * 78)
        return 2

    # ---------- ① main.rpy 的 start 段内所有 jump ----------
    clean_main = strip_comments(main_t)
    spans = label_spans(clean_main)
    start_span = next(((n, s, e) for n, s, e in spans if n == "start"), None)
    if start_span is None:
        print("\n❌ %s 里找不到 `label start` ⇒ 扫描面为空，不可信" % MAIN_FILE)
        print("=" * 78)
        return 2

    _n, s0, s1 = start_span
    lines = clean_main.split("\n")
    seg = "\n".join(lines[s0 - 1:s1])
    start_jumps = []
    for m in RE_JUMP.finditer(seg):
        ln = s0 + seg.count("\n", 0, m.start())
        start_jumps.append((m.group(1) or m.group(2), ln))

    # ---------- ② splashscreen 引用的探针 label ----------
    clean_splash = strip_comments(splash_t)
    splash_jumps = set((m.group(1) or m.group(2)) for m in RE_JUMP.finditer(clean_splash))

    # ---------- ②b 门控顺序审计（判据 38bt · 2026-11-08 加，只 WARN 不判红）----------
    #   38bt 实证：遗留 flag（tools/_kinuportrait_probe.flag）令排其前的 armed 门控
    #   boot 即 jump+quit，**排在它后面的新门控两轮空转**（rc=0 零产物）。
    #   ⇒ 硬话：新门控必须挂 splashscreen 最前；前置任一 armed 门控都会截胡。
    #   本段做两件事：
    #   a) 抽 splashscreen label 体内 jump 的**出现顺序**，登记探针非首位 ⇒ WARN（聚合一行）；
    #   b) 现存 tools/_*.flag 文件名出现在某门控条件里 ⇒ 该门控当前恒 armed（遗留 flag
    #      场景），其后若有登记探针 ⇒ 逐条点名截胡风险（WARN）。
    gate_order = []      # [(jump 目标, 行号)]，splashscreen label 体内出现顺序
    sp_spans = label_spans(clean_splash)
    _sp = next(((n, s, e) for n, s, e in sp_spans if n == "splashscreen"), None)
    order_warns = []
    flag_hijack = []
    if _sp is not None:
        _sn, s_sp, e_sp = _sp
        _body = "\n".join(clean_splash.split("\n")[s_sp - 1:e_sp])
        for m in RE_JUMP.finditer(_body):
            gate_order.append((m.group(1) or m.group(2), s_sp + _body.count("\n", 0, m.start())))
        pos_of = {}
        for i, (tgt, _ln) in enumerate(gate_order):
            pos_of.setdefault(tgt, i)
        nonfirst = [env for env, lab, _p, _d in PROBE_MANIFEST
                    if lab in splash_jumps and pos_of.get(lab, 0) > 0]
        if nonfirst:
            order_warns.append(
                "非首位登记探针 %d 个（38bt：前置任一 armed 门控会截胡，新探针须挂最前）：%s"
                % (len(nonfirst), "、".join(nonfirst)))
        _spl_lines = clean_splash.split("\n")
        for fp in sorted(glob.glob(os.path.join(REPO, "tools", "_*.flag"))):
            fb = os.path.basename(fp)
            for i, (tgt, ln) in enumerate(gate_order):
                prev_ln = gate_order[i - 1][1] if i else s_sp
                cond = "\n".join(_spl_lines[prev_ln - 1: ln])
                if fb in cond:
                    behind = [env for env, lab, _p, _d in PROBE_MANIFEST
                              if lab in splash_jumps and pos_of.get(lab, -1) > i]
                    if behind:
                        flag_hijack.append(
                            "遗留 flag `%s` 正武装第 %d 个门控（jump %s），其后 %d 个登记探针有截胡风险：%s"
                            % (fb, i + 1, tgt, len(behind), "、".join(behind)))
                    break

    print("\n① 挂载面")
    print("   %-16s `label start` 段 L%d–L%d ｜ jump 共 %d 处"
          % (MAIN_FILE, s0, s1, len(start_jumps)))
    print("   %-16s 存在 ✅ ｜ jump 共 %d 处" % (splash_name, len(splash_jumps)))

    # ---------- ③ 违规：start 段内的探针 jump ----------
    bad = []
    for target, ln in start_jumps:
        if RE_PROBE_LABEL.match(target):
            if target in splash_jumps:
                bad.append("%s:%d ⛔ `jump %s` 挂在 label start（探针已挂 splashscreen，"
                           "⛔ 双挂点会让人误判生效面）" % (MAIN_FILE, ln, target))
            else:
                bad.append("%s:%d ⛔ `jump %s` 挂在 label start —— 自动化跑器下**永不执行**"
                           "（判据 35mx：不传 RENPY_SKIP_MAIN_MENU 时 start 不跑；而该变量"
                           "要靠每个调用方记得传，漏一个就静默零产物 ⇒ 探针须挂 splashscreen）"
                           % (MAIN_FILE, ln, target))

    # ---------- ④ 统计：start 段内非探针 jump（正常剧情，不算违规）----------
    normal = [(t, ln) for t, ln in start_jumps if not RE_PROBE_LABEL.match(t)]

    print("\n② start 段内 jump 分类")
    print("   探针 jump（违规）%d ｜ 剧情 jump（正常）%d %s"
          % (len([1 for t, _ in start_jumps if RE_PROBE_LABEL.match(t)]),
             len(normal),
             ("→ " + "、".join(t for t, _ in normal)) if normal else ""))

    if bad:
        print("\n③ 违规: %d" % len(bad))
        for b in bad[: args.max_print]:
            print("   ❌ %s" % b)
        if len(bad) > args.max_print:
            print("   … 其余 %d 条略（--max-print 调整）" % (len(bad) - args.max_print))
        print("\n   ⇒ 修法：把门控搬到 `label splashscreen` 内（见 _voice_probe.rpy 体例），")
        print("     并在 main.rpy 原处留一行「已迁走」说明注释。")

    # ---------- ⑤ 产物新鲜度（2026-10-26 加 · 只 WARN 不判红）----------
    #   ⭐ 光验「挂对了」不够：本轮 12 个探针挂对后一次跑通，但**此前 11 个从未产出过**。
    #      ⇒ 必须能发现「挂对了、却从没跑过 / 很久没跑过」。
    stale = []
    never = []
    not_mounted = []
    archived = []
    archived_envs = set()
    detail = []
    now = time.time()
    arch_idx = None
    for env, lab, pats, desc in PROBE_MANIFEST:
        hits = []
        for pat in pats:
            hits.extend(glob.glob(os.path.join(REPO, pat)))
        if lab not in splash_jumps:
            not_mounted.append("%-30s `%s` 未在 splashscreen 挂载（检查器查不到入口）" % (env, lab))
        if not hits:
            # 🔴 2026-11-07 加：先分流「跑过但被归档」与「真的从未产出」。
            #   实证：9 个产物在 11-06 12:34–12:36 被批量归档搬进
            #   `tools/_archive_products_20261107/`，本器只看登记路径 ⇒ 它们全被记成
            #   「从未产出过结果」，两种**不同事实**被合成一档，且都只 WARN ⇒ OVERALL: PASS
            #   ⇒ gate 静默退化（35yf 的「东西坏了」不是「阈值旧了」）。
            #   分流口径：归档区有副本 ⇒ 登记契约已被破坏（本器读不到真值）⇒ 判红；
            #             两处都没有 ⇒ 探针确实没跑过（历史欠账）⇒ 保持 WARN，⛔ 别当缺陷拦人。
            if arch_idx is None:
                arch_idx = _archive_index()
            moved = _archived_hits(pats, arch_idx)
            if moved:
                try:
                    mt = max(os.path.getmtime(m) for m in moved)
                    when = time.strftime("%m-%d %H:%M", time.localtime(mt))
                except OSError:
                    when = "?"
                archived.append("%-30s %-34s 登记路径无产物，但归档区有 %d 份（最新 %s）：%s"
                                % (env, pats[0], len(moved), when, _rel(moved[0])))
                archived_envs.add(env)
                detail.append((env, desc, None, 0))
                continue
            never.append("%-30s %-34s 从未产出过结果" % (env, pats[0]))
            detail.append((env, desc, None, 0))
            continue
        newest = max(os.path.getmtime(f) for f in hits)
        days = (now - newest) / 86400.0
        detail.append((env, desc, newest, len(hits)))
        if days > args.stale_days:
            stale.append("%-30s %-34s 最后产出 %s（%.0f 天前，阈值 %d）"
                         % (env, os.path.basename(pats[0]), 
                            time.strftime("%Y-%m-%d", time.localtime(newest)),
                            days, args.stale_days))

    print("\n③ 产物新鲜度（登记 %d 个探针 ｜ 阈值 %d 天）" % (len(PROBE_MANIFEST), args.stale_days))
    print("   %-30s %-10s %-22s %s" % ("ENV", "状态", "最后产出", "产物数"))
    for env, desc, newest, n in detail:
        if newest is None:
            st = "📦 已归档" if env in archived_envs else "❌ 从未"
            print("   %-30s %-10s %-22s %d" % (env, st, "—", n))
        else:
            d = (now - newest) / 86400.0
            st = "✅ 新鲜" if d <= args.stale_days else "⚠️ 过期"
            print("   %-30s %-10s %-22s %d" % (
                env, st, time.strftime("%m-%d %H:%M", time.localtime(newest)), n))

    if archived:
        print("\n🔴 登记产物被归档搬走（FAIL · 本器读不到真值 ⇒ 契约已破）")
        for s in archived:
            print("   ❌ %s" % s)
        print("   ⇒ 修法：把产物拷回登记路径（`cp -p` 保 mtime），或改 PROBE_MANIFEST 的登记路径；"
              "\n     ⛔ 别只看 OVERALL 就收工——被搬走的产物不回来，这个探针等于没验。")

    if not_mounted or never or stale:
        print("\n④ 产物警示（WARN · ⛔ 不判红，但请尽快补跑）")
        for s in not_mounted + never + stale:
            print("   ⚠ %s" % s)
        if never:
            # 🔴 2026-11-06 订正：原提示指向 `tools/_run_migrated_probes.py --only`，而该脚本已退役、
            #   `--only` 也从未存在 ⇒ 照提示跑只会 `can't open file`。本清单里的都是 env 门控探针
            #   （挂在 `_voice_probe.rpy` 的 splashscreen），正确跑法是设 ENV 直启 renpy；
            #   `tools/run_probes.py` 跑的是 tests/ 下另一组台（`--help` 可看清单），⛔ 别混。
            print("\n   ⇒ 从未产出者请真机跑一次：设对应 `YYZA_*=1` ＋ `RENPY_SKIP_MAIN_MENU=1` 启动 renpy.exe"
                  "（另见 `python tools/run_probes.py --help` 的 tests/ 台清单，两者不是同一组）")

    if order_warns or flag_hijack:
        print("\n⑤ 门控顺序审计（判据 38bt · WARN · ⛔ 不判红）")
        for s in order_warns + flag_hijack:
            print("   ⚠ %s" % s)
        if flag_hijack:
            print("   ⇒ 修法：删遗留 flag 文件（或给探针加入口自清），并把新门控上移到 splashscreen 最前。")

    print("\n" + "=" * 78)
    if bad or archived:
        if archived:
            print("OVERALL: FAIL  （产物被归档搬走 %d 件 · start 下挂探针 %d 处 · splashscreen %s）"
                  % (len(archived), len(bad), splash_name))
        else:
            print("OVERALL: FAIL  （start 下挂探针 %d 处 · splashscreen %s）" % (len(bad), splash_name))
        print("=" * 78)
        return 1
    warn_n = (len(not_mounted) + len(never) + len(stale)
              + len(order_warns) + len(flag_hijack))
    print("OVERALL: PASS  （start 下探针 0 处 · splashscreen %s 在位 · 剧情 jump %d 处不受影响"
          " · 产物警示 %d）" % (splash_name, len(normal), warn_n))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
