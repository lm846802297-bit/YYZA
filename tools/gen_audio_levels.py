# -*- coding: utf-8 -*-
"""从 EBU R128 测量报告生成 BGM/环境音/SFX 的音量系数表（Ren'Py 侧 relative_volume）。

原理：不改音频文件（零重编码、保真度 100%），只在播放时乘一个系数把各族拉到统一听感。
  · bgm       → 目标集成响度 -18.0 LUFS（对齐台词中位 -18.0，不抢戏）
  · ambience  → 目标 -24.0 LUFS（垫底环境床），抬升封顶 +12dB（防放大底噪）
  · sfx       → ⛔ 只压不抬：仅把真峰值 > -1 dBTP 的（削波）压到 -3 dBTP
                （SFX 的「响/轻」是设计意图，按峰值拉齐会抹平 slash 与 click 的差别；
                 全部 56 条仍入表以便覆盖门禁，未达阈值的系数＝1.0000）
  · voice     → 峰值守卫（2026-10-25 起）：只把真峰值 > -1 dBTP 的压回 -1.0（只压不抬）；
                其余不入表。台词响度本身已整齐（中位 -18.0），这里只治削波。
所有抬升都受「真峰值 ≤ -1.0 dBTP」封顶，避免数字域削波。

用法：
  python tools/gen_audio_levels.py                      # dry-run，只打印统计
  python tools/gen_audio_levels.py --apply               # 写 YYZA/game/data/audio_levels.rpy
  python tools/gen_audio_levels.py --measure <报告>      # 只用指定那一份（可复现）
  python tools/gen_audio_levels.py --check               # 覆盖门禁：bgm/sfx/ambience 全覆盖（rc=1 缺项）；
                                                        # voice 例外——它是峰值守卫，只登记要压的那几条

测量报告格式（每行一条，Markdown 表格）：
  | `YYZA/game/audio/bgm/xxx.mp3` | -10.3 | 0.0 | -5.7 | -5.7 | 3.2 MB |
"""
import argparse
import json
import math
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "YYZA", "game")
AUDIO = os.path.join(GAME, "audio")
OUT_DEFAULT = os.path.join(GAME, "data", "audio_levels.rpy")
# 测量报告目录与命名族（同一批扫描会产出 audio_loudness_YYYYMMDD[a-z].md 多版）。
# 🔴 2026-10-25 判据 35tv：原实现把**单个旧文件名**硬编码成默认源 —— 拿旧源 `--apply`
#    会把新音频整批删掉（实测 audio_levels.rpy 375→330 条、bgm 74→42）。
#    ⇒ 默认改成「自动合并全部候选，同一文件以最新测量为准」；单源仍可用 --measure 指定（可复现）。
MEASURE_DIR = r"C:\yyza_vendor"
MEASURE_GLOB = "audio_loudness_*.md"
MEASURE_FALLBACK = os.path.join(MEASURE_DIR, "audio_loudness_20261025.md")   # 仅报错提示用

TARGET_BGM_LUFS = -18.0
TARGET_AMB_LUFS = -24.0
TARGET_SFX_PEAK = -3.0
PEAK_CEILING = -1.0        # 抬升后真峰值上限
SILENT_LUFS = -60.0        # 低于此视为测不出（近静音/极短）

# 显式固定系数（系数, 理由）。用于「设计上必须保持极轻」的音效：
#   这类文件本身被测成「测不出响度」（-70 LUFS），若按常规走 skipped（播放 1.0）
#   会被覆盖门禁判红；若按 sfx 常规「只压不抬」也会因 peak 未超阈值而得 1.0 ——
#   两条路结果都是 1.0，但只有显式登记才**留下"这是设计意图"的痕迹**（判据 35mo 精神）。
FIXED_FACTOR = {
    # 🔴 2026-10-26 新增：室内空气层必须**原样播放**，⛔ 不得被 ambience 族的
    #   「统一拉到 -24 LUFS」抬起来。实测它原始 -49 LUFS，生成器会算 +12dB（×3.98）
    #   把它抬到 -37 LUFS —— 那就不再是「近不可闻」而是「听得见的底噪」，
    #   设计意图被抹平（同 35va 的教训：设计性极值必须有显式覆盖口）。
    "audio/sfx/ambience_indoor_air.ogg": (
        1.0,
        "室内空气层：峰值 -34dBFS / RMS -46.7dBFS，设计上就该近不可闻，"
        "⛔ 不得被 ambience 族的 -24 LUFS 归一抬升（否则会盖住台词）",
    ),
    "audio/sfx/sfx_breath_thin.wav": (
        1.0,
        "ch23 掐杀段的空气底噪：峰值 -26dBFS / RMS -42dBFS，设计上就应近不可闻，"
        "⛔ 不得被响度归一化抬起（否则「死寂感」消失）。播放端另有 relative_volume=0.55",
    ),
}
# 既有手工系数（2026-12-15 原创配乐扩展手工入表时留下的 3 个非自动值；2026-12-23 QA232 显式固化）。
# 这三首按「自动拉到 -18 LUFS」本应得 1.4125 / 1.3964，但原表手工写的是更低的值：
#   · 无证据表明是漏改，按「既有听感不改」原样保留，避免下次 gen_audio_levels --apply 静默覆盖；
#   · 若主人裁定统一到 -18 LUFS，删掉对应条目即可走自动计算。
MANUAL_KEEP = {
    "audio/bgm/bgm_yyza_yugao_wait.ogg": (
        1.0,
        "2026-12-15 手写值 1.0（自动算约 1.3964）；QA232 固化保持既有听感",
    ),
    "audio/bgm/bgm_yyza_arashiyama.ogg": (
        1.0,
        "2026-12-15 手写值 1.0（自动算约 1.3964）；QA232 固化保持既有听感",
    ),
    "audio/bgm/bgm_yyza_nohu_heron_pond.ogg": (
        1.0593,
        "2026-12-15 手写值 1.0593（自动算 1.4125）；QA232 固化保持既有听感",
    ),
}
FACTOR_MIN, FACTOR_MAX = 0.0625, 16.0   # ±24 dB

ROW_RE = re.compile(
    r"^\|\s*`([^`]+)`\s*\|\s*(-?\d+(?:\.\d+)?)\s*\|\s*(-?\d+(?:\.\d+)?)\s*\|")

# v2.0 报告（2026-11-01）：§2.3 逐文件明细列序＝族｜文件｜时长 s｜集成 LUFS｜真峰值 dBTP｜备注，
# 路径是 game/ 相对形（voice/…、sfx/…）⇒ 键 = "audio/" + 路径。
# 与旧 ROW_RE 不相交：旧报告行首格是 `YYZA/game/…`（反引号包绝对路径），v2.0 行首格是族名。
ROW_RE_V2 = re.compile(
    r"^\|\s*[a-z]+\s*\|\s*`([^`]+)`\s*\|\s*([-+]?\d+(?:\.\d+)?)\s*\|"
    r"\s*([-+]?\d+(?:\.\d+)?)\s*\|\s*([-+]?\d+(?:\.\d+)?)\s*\|")

# v2.0 静音行：近静音/过短 ⇒ 集成 LUFS 列是 n/a（真峰值仍可测，如 makkato_557 的 +0.0）。
# 旧 vendor 测量源对这类行写 I=-70.0 哨兵 ⇒ sfx 分支（无静音护栏）据此保系数 1.0 入表、
# voice 分支按峰值守卫照常工作；⛔ 若直接跳过会让 --check 的「sfx 全覆盖」FAIL（9 条实证）。
ROW_RE_V2_NA = re.compile(
    r"^\|\s*[a-z]+\s*\|\s*`([^`]+)`\s*\|\s*([-+]?\d+(?:\.\d+)?)\s*\|"
    r"\s*n/a\s*\|\s*([-+]?\d+(?:\.\d+)?)\s*\|")
SILENT_SENTINEL_LUFS = -70.0


def family(rel_path):
    """按播放路径判族：返回 'bgm' / 'ambience' / 'sfx' / 'voice' / None（不动）。"""
    base = os.path.basename(rel_path)
    norm = rel_path.replace("\\", "/")
    if norm.startswith("audio/bgm/"):
        return "bgm"
    if norm.startswith("audio/voice/"):
        return "voice"
    if norm.startswith("audio/sfx/"):
        if base.startswith("ambience_"):
            return "ambience"
        return "sfx"
    return None


def parse_lines(lines):
    """→ {播放路径相对 game/ 的形式: (lufs, peak)}（逐行解析；parse_measure 与 selftest 共用）"""
    rows = {}
    for line in lines:
        s = line.strip()
        m = ROW_RE.match(s)
        if m:
            raw, lufs, peak = m.group(1), float(m.group(2)), float(m.group(3))
            p = raw.replace("\\", "/")
            idx = p.find("YYZA/game/")
            if idx < 0:
                continue
            rows[p[idx + len("YYZA/game/"):]] = (lufs, peak)
            continue
        m = ROW_RE_V2.match(s)
        if m:
            p = "audio/" + m.group(1).replace("\\", "/")
            rows[p] = (float(m.group(3)), float(m.group(4)))  # (lufs, peak)
            continue
        m = ROW_RE_V2_NA.match(s)
        if m:
            p = "audio/" + m.group(1).replace("\\", "/")
            rows[p] = (SILENT_SENTINEL_LUFS, float(m.group(3)))
    return rows


def parse_measure(path):
    """→ {播放路径相对 game/ 的形式: (lufs, peak)}"""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return parse_lines(fh)


# ---------------------------------------------------------------------------
# 解析自检（--selftest）：三种行形态的阳性对照（判据 36ah·3）
#
# 为什么固化（2026-11-01 实证）：报告 v2.0 改版后 v1 正则对新表 **0 行可解析**，
# 生成器只回 rc=3（ENV 语义 ⛔ 不拦门禁）⇒ 是「音频资产门拦下提交」才暴露的。
# ⇒ 解析器漂移必须有常驻自检：**解析数 ≠ 形态数的时刻要有人拦**。
# ---------------------------------------------------------------------------
SELFTEST_FIXTURE = """\
| 族 | 文件 | 时长 s | 集成 LUFS | 真峰值 dBTP | 备注 |
|---|---|---|---|---|---|
| bgm | `bgm/bgm_normal.mp3` | 106.13 | -10.3 | -1.1 | - |
| voice | `voice/makkato/makkato_557.ogg` | 0.02 | n/a | +0.0 | 不可测 |
| sfx | `sfx/sfx_clip.wav` | 0.50 | -22.0 | +0.7 | 削波 |
| ambience | `sfx/ambience_rain.wav` | 30.00 | -27.2 | -16.6 | - |
| `YYZA/game/audio/bgm/legacy_oldsong.mp3` | -11.0 | 0.5 | -5.0 | -4.5 | 11.3 MB |
| `audio/bgm/outside_project.mp3` | -10.0 | 0.0 | -5.0 | -5.0 | 3.0 MB |
"""


def selftest():
    """解析器三形态阳性对照（v2.0 行／显式 +TP／n-a 静音行）＋ v1 兼容＋两条负例。

    fixture 内联（⛔ 不落盘）：走 parse_lines 共用通道 ⇒ 与真实报告同一解析路径。
    """
    expect = {
        # ① v2.0 普通行：LUFS/TP 都是负数
        "audio/bgm/bgm_normal.mp3": (-10.3, -1.1),
        # ② v2.0 n/a 静音行：LUFS 哨兵 -70.0，TP 仍取（+0.0 显式正号）
        "audio/voice/makkato/makkato_557.ogg": (SILENT_SENTINEL_LUFS, 0.0),
        # ③ v2.0 显式 +TP 行：+0.7 必须能解析（数字类缺 [-+]? 会丢整行 ⇒ 实测 156 条）
        "audio/sfx/sfx_clip.wav": (-22.0, 0.7),
        # ④ ambience_ 前缀走 sfx/ 子目录（分族口径只在 family() 定义一次）
        "audio/sfx/ambience_rain.wav": (-27.2, -16.6),
        # ⑤ v1 兼容行：反引号绝对路径
        "audio/bgm/legacy_oldsong.mp3": (-11.0, 0.5),
    }
    rows = parse_lines(SELFTEST_FIXTURE.splitlines())
    fails = []
    for k, v in sorted(expect.items()):
        got = rows.get(k)
        if got is None:
            print("  ❌ %-44s 缺行（期望 %s）" % (k, v))
            fails.append(k)
        elif abs(got[0] - v[0]) > 1e-6 or abs(got[1] - v[1]) > 1e-6:
            print("  ❌ %-44s 得 %s，期望 %s" % (k, got, v))
            fails.append(k)
        else:
            print("  ✅ %-44s %s" % (k, got))
    # 负例①：v1 行但无 YYZA/game/ 前缀 ⇒ 必须被跳过（否则凭空多一条）
    if "audio/bgm/outside_project.mp3" in rows:
        print("  ❌ 负例误收：无 YYZA/game/ 前缀的 v1 行不该入表")
        fails.append("neg-no-prefix")
    else:
        print("  ✅ 负例：无 YYZA/game/ 前缀的 v1 行不入表")
    # 负例②：总行数恰好等于期望数（表头/分隔行不得被解析）
    if len(rows) != len(expect):
        print("  ❌ 行数 %d ≠ 期望 %d（表头/分隔行被误解析？）" % (len(rows), len(expect)))
        fails.append("count")
    else:
        print("  ✅ 行数 %d（表头/分隔行零误收）" % len(rows))
    if fails:
        print("SELFTEST: FAIL（%d 项）" % len(fails))
        return 1
    print("SELFTEST: PASS %d/5（v2.0 行／+TP／n-a 静音／ambience 前缀／v1 兼容；负例 2 条不误收）"
          % len(expect))
    return 0


def decide(fam, lufs, peak):
    """→ (系数, ΔdB)；返回 None 表示不动（族外/测不出）。"""
    if fam == "bgm":
        if lufs <= SILENT_LUFS:
            return None
        delta = TARGET_BGM_LUFS - lufs
        lo, hi = -24.0, 12.0          # 抬升封顶 +12dB：bgm_reveal 是 -34.7LUFS 的稀疏曲，猛抬会放大底噪
    elif fam == "ambience":
        if lufs <= SILENT_LUFS:
            return None
        delta = TARGET_AMB_LUFS - lufs
        lo, hi = -24.0, 12.0          # 抬升封顶 +12dB：环境床常是近静音 pad，猛抬会放大底噪
    elif fam == "voice":
        # 峰值守卫（2026-10-25 主人裁定）：voice **不做响度归一**（577 条本就整齐：
        # 中位 -18.0、族内极差 7.9dB），只把**播放期真峰值 > -1.0 dBTP** 的压回 -1.0。
        # 为什么动它：voice 的系数原本恒 1.0（不入表），实测 120 条真峰值 >0 dBTP
        # （max +0.9），即**播放期真越 0 dBFS**；而非 voice 那 14 条已被本表压到 -1.00。
        # 为什么压到 -1.0 而不是像 sfx 那样压到 -3.0：台词是信息载体，多压 2dB 会
        # 让这几百句比相邻台词明显轻一档 ⇒ 只消掉越线量，最大 -1.9dB。
        # 为什么零重编码就能生效：voice 全库是脚本直调 renpy.music.play(channel="voice")，
        # 引擎无逐文件音量 ⇒ 由 audio_system.rpy 的 play 钩子播放时查本表注入 relative_volume。
        delta = PEAK_CEILING - peak if peak > PEAK_CEILING else 0.0
        lo, hi = -6.0, 0.0
    else:  # sfx：只压不抬（削波修复），不抹平设计意图里的响/轻差别
        delta = TARGET_SFX_PEAK - peak if peak > PEAK_CEILING else 0.0
        lo, hi = -24.0, 0.0
    delta = min(delta, PEAK_CEILING - peak)     # 抬升不得推过 -1 dBTP
    delta = max(lo, min(hi, delta))
    factor = round(10.0 ** (delta / 20.0), 4)
    factor = max(FACTOR_MIN, min(FACTOR_MAX, factor))
    return factor, delta


def disk_files():
    """磁盘上实际存在的 bgm/sfx 音频 → 播放路径集合。"""
    found = set()
    for sub in ("bgm", "sfx"):
        d = os.path.join(AUDIO, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if os.path.splitext(fn)[1].lower() in (".ogg", ".mp3", ".wav", ".flac"):
                found.add("audio/%s/%s" % (sub, fn))
    return found


def voice_files():
    """磁盘上的 voice 音频 → 播放路径集合（audio/voice/** 递归）。"""
    found = set()
    base = os.path.join(AUDIO, "voice")
    for dirpath, _dirnames, filenames in os.walk(base):
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in (".ogg", ".mp3", ".wav", ".flac"):
                full = os.path.join(dirpath, fn)
                found.add(os.path.relpath(full, GAME).replace("\\", "/"))
    return found


def parse_table(out_path):
    """从已生成的 .rpy 里读回 AUDIO_LEVEL 的键。"""
    keys = set()
    if not os.path.exists(out_path):
        return keys
    with open(out_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = re.match(r'^\s*"(audio/[^"]+)"\s*:', line)
            if m:
                keys.add(m.group(1))
    return keys


def dropped_existing_keys(old_keys, new_table):
    """既有表里有、本次生成结果里没有、且音频文件仍在磁盘上的键。

    2026-12-23 QA232：gen_audio_levels --apply 曾把 12 条 bgm_yyza_* 手工行
    静默裁掉（原因＝它们没进 vendor 测量报告，生成器只按报告建表）⇒
    加守卫：--apply 前发现这类「仍存在却被丢」的键直接拒写，防再次发生。
    """
    return sorted(
        k for k in old_keys
        if k not in new_table
        and os.path.exists(os.path.join(GAME, k.replace("/", os.sep)))
    )


def _annot(k, v, meas):
    """行尾注释：原始 I / 真峰值 / 播后落点。

    为什么把测量值写进生成物（2026-10-25）：`tools/check_voice_peak_budget.py` 要判断
    「守卫把某条压得比同族中位轻太多」，而这个判断**既需要系数、也需要原始响度**。
    把原始值固化在行尾注释里 ⇒ 门禁不必依赖仓外的测量报告（报告会过期、会被重扫覆盖）。
    """
    if not meas or k not in meas:
        return ""
    lufs, peak = meas[k]
    post_i = lufs + 20.0 * math.log10(v) if v > 0 else lufs
    post_p = peak + 20.0 * math.log10(v) if v > 0 else peak
    return "  # I=%-.1f TP=%+.1f → %-.1f/%+.1f" % (lufs, peak, post_i, post_p)


def render(table, skipped, src, meas=None):
    lines = [
        "# -*- coding: utf-8 -*-",
        "# ============================================================================",
        "# 音频音量系数表（自动生成 · ⛔ 勿手改）",
        "# 生成器：tools/gen_audio_levels.py    数据源：EBU R128 测量报告",
        "#   %s" % src,
        "#",
        "# 为什么是「播放时乘系数」而不是「重编码音频」：",
        "#   本项目保真度优先 ⇒ 不重编码 381MB 音频（mp3→mp3、ogg→ogg 都是有损二次编码）。",
        "#   改 Ren'Py 侧 relative_volume 是零损失、可逐条回滚、以后加曲只补一行。",
        "#",
        "# 目标：bgm → -18.0 LUFS（对齐台词中位 -18.0，不抢戏）",
        "#       ambience → -24.0 LUFS（环境床垫底）",
        "#       sfx → 只压不抬（仅把真峰值 >-1 dBTP 的削波压到 -3 dBTP；未超阈值者＝1.0000）",
        "#       voice → 峰值守卫（只压不抬：仅把真峰值 >-1 dBTP 的压回 -1.0；其余＝不入表）",
        "# 所有抬升受「真峰值 ≤ -1.0 dBTP」封顶、且各族抬升再封顶 +12dB，防数字域削波与放大底噪。",
        "#",
        "# 接线点（改播放处，不改音频）：",
        "#   play_bg 的 BGM 播放 / play_ambience / play_sfx / set_mood",
        "#   voice：全库脚本直调 renpy.music.play(channel=\"voice\")，由 systems/audio_system.rpy",
        "#          的 play 钩子在播放时查本表注入 relative_volume（引擎无逐文件音量）。",
        "# ⛔ 未接线：play_ui_sfx（volume=0.6 手工调）、sound_absence / sound_dissonance",
        "#   （后三处是「似有若无」的演出纪律，音量 ≤0.15，乘系数会破坏设计）。",
        "# ============================================================================",
        "define AUDIO_LEVEL = {",
    ]
    for fam in ("bgm", "ambience", "sfx", "voice"):
        items = [(k, v) for k, v in table.items() if family(k) == fam]
        if fam == "voice":
            # voice 是**峰值守卫**而非响度归一 ⇒ 只登记真要压的（系数 1.0 的不入表，
            # 免得 577 条表项把「这一族被改过」的信号淹掉）
            items = [(k, v) for k, v in items if abs(v - 1.0) > 1e-9]
        if not items:
            continue
        lines.append("    # ---- %s（%d 条）----" % (fam, len(items)))
        for k, v in sorted(items):
            lines.append('    "%s": %.4f,%s' % (k, v, _annot(k, v, meas)))
    lines.append("}")
    if skipped:
        lines.append("")
        lines.append("# 测不出响度、未入表（播放时按原音量 1.0）：")
        for k in sorted(skipped):
            lines.append("#   %s" % k)
    return "\n".join(lines) + "\n"


def measure_candidates():
    """→ [(mtime, path)]，按 mtime 新→旧。"""
    import glob
    out = []
    for p in glob.glob(os.path.join(MEASURE_DIR, MEASURE_GLOB)):
        try:
            out.append((os.path.getmtime(p), p))
        except OSError:
            continue
    out.sort(reverse=True)
    return out


def resolve_measure(explicit):
    """→ (rows, label, per_source)

    explicit 非空 ⇒ **只读那一份**（向后兼容／可复现）；
    否则 ⇒ 合并全部候选、**同一文件以最新测量为准**（新的先填，旧的不覆盖）。
    ⛔ 不要退回「单个硬编码文件名」——那正是 35tv 踩过的坑。
    """
    if explicit:
        if not os.path.exists(explicit):
            return {}, explicit, []
        return parse_measure(explicit), explicit, [(os.path.basename(explicit), 0)]

    rows = {}
    per = []
    label = "自动合并：%s" % os.path.join(MEASURE_DIR, MEASURE_GLOB)
    for _mt, p in measure_candidates():
        m = parse_measure(p)
        added = [k for k in m if k not in rows]
        for k in added:
            rows[k] = m[k]
        per.append((os.path.basename(p), len(added)))
    return rows, label, per


def print_counts(out_path):
    """只读导出各族磁盘文件数（JSON）——供「基线文档」抄数字，⛔ 不再手数。

    为什么要这个入口（2026-10-25 主人「按你建议」）：
      `tools/_verify_progress_doc.py` 里的音频基线（音频总数／其中 BGM／其中 SFX）是**手写常量**，
      每次有人加资产就得手改，漏改即「3 处漂移」红灯——本轮 nohu 新增 40 个资产就是这么红的。
      有了本入口，基线维护者只需 `python tools/gen_audio_levels.py --counts` 抄一次，
      ⛔ 不必去猜「audio/sfx 里哪些算 ambience」这种口径问题（口径只在本文件的 family() 里定义一次）。

    输出（stdout，纯 JSON；⛔ 不写任何文件）：
      {"total_disk": 720, "disk": {"bgm": 71, "ambience": 9, "sfx": 63, "voice": 577, "other": 0},
       "table": {"bgm": 71, "ambience": 9, "sfx": 63, "voice": 232}}
    """
    exts = (".ogg", ".mp3", ".wav", ".flac")
    disk = {}
    total = 0
    for dirpath, _dirnames, filenames in os.walk(AUDIO):
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() not in exts:
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), GAME).replace("\\", "/")
            disk[family(rel)] = disk.get(family(rel), 0) + 1
            total += 1
    table = {}
    for k in parse_table(out_path):
        table[family(k)] = table.get(family(k), 0) + 1
    print(json.dumps({"total_disk": total, "disk": disk, "table": table},
                     ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def main():
    ap = argparse.ArgumentParser(description="生成音频音量系数表")
    ap.add_argument("--measure", default=os.environ.get("YYZA_AUDIO_MEASURE", ""),
                    help="测量报告路径（不传＝自动合并 %s/%s，同一文件以最新测量为准）"
                         % (MEASURE_DIR, MEASURE_GLOB))
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--apply", action="store_true", help="写入 .rpy（默认 dry-run）")
    ap.add_argument("--check", action="store_true", help="覆盖门禁：磁盘音频是否都有表项")
    ap.add_argument("--counts", action="store_true",
                    help="只读导出各族**磁盘**文件数（JSON），供基线文档／检查器消费，⛔ 不写盘")
    ap.add_argument("--selftest", action="store_true",
                    help="解析器三形态阳性对照（内联 fixture、零写盘、不碰真实报告）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    if args.counts:
        return print_counts(args.out)

    if args.check:
        keys = parse_table(args.out)
        if not keys:
            print("FAIL 音量系数表不存在或为空：%s" % args.out)
            return 1
        disk = disk_files()                     # bgm / sfx / ambience：必须全覆盖
        missing = sorted(disk - keys)
        # 过期项：表项指向的文件已不存在（voice 也要查，按真实路径判）
        stale = sorted(
            k for k in keys
            if not os.path.exists(os.path.join(GAME, k.replace("/", os.sep))))
        # voice 是**峰值守卫**（只登记要压的那些），⛔ 不要求全覆盖，别按「漏表」报
        guard = sorted(k for k in keys if family(k) == "voice")
        print("覆盖门禁：磁盘音频 %d 个（bgm/sfx/ambience 须全覆盖）/ 表项 %d 条"
              "（其中 voice 峰值守卫 %d 条，磁盘 voice 共 %d 个）"
              % (len(disk), len(keys), len(guard), len(voice_files())))
        if missing:
            print("FAIL 磁盘上有 %d 个音频没有系数表项（播放时按 1.0，族内响度会不齐）：" % len(missing))
            for k in missing[:20]:
                print("    %s" % k)
            if len(missing) > 20:
                print("    ……共 %d 个" % len(missing))
        if stale:
            print("WARN 表里有 %d 条指向已不存在的文件：" % len(stale))
            for k in stale[:10]:
                print("    %s" % k)
        if missing or stale:
            return 1
        print("PASS 覆盖完整（bgm/sfx/ambience 磁盘 ↔ 表 一一对应；voice 峰值守卫 %d 条，"
              "其余 voice 按原音量 1.0）" % len(guard))
        return 0

    meas, src_label, per_src = resolve_measure(args.measure)
    if args.measure and not os.path.exists(args.measure):
        print("ENV 测量报告不存在：%s" % args.measure)
        print("    先跑响度扫描（ffmpeg ebur128）生成报告，或用 --measure 指定路径")
        return 3
    if not meas:
        print("ENV 测量报告里没解析到任何行：%s" % src_label)
        return 3
    for name, n in per_src:
        if n:
            print("测量源 %-44s 贡献 %4d 条" % (name, n))

    # 🔴 判据 35tv 之二：按磁盘过滤 —— 测量报告里已删掉的文件⛔ 不许留在表里，
    #    否则 `--check` 会报「表项指向已不存在的文件」（2026-10-25 实测 3 条 bgm 过期项）。
    gone = sorted(k for k in meas
                  if not os.path.exists(os.path.join(GAME, k.replace("/", os.sep))))
    for k in gone:
        del meas[k]
    if gone:
        print("⚠ 有 %d 个测量项的文件已不在磁盘（已裁掉，防表项指向不存在的文件）：" % len(gone))
        for k in gone[:5]:
            print("    %s" % k)

    table, skipped, stats = {}, [], {}
    noop_voice = []                      # voice 里「真峰值没越线」的：系数 1.0＝不需要压 ⇒ 不入表
    for path, (lufs, peak) in sorted(meas.items()):
        fam = family(path)
        if fam is None:
            continue
        _fixed = FIXED_FACTOR.get(path) or MANUAL_KEEP.get(path)
        if _fixed:
            factor, _why = _fixed
            table[path] = factor
            s = stats.setdefault(fam, {"n": 0, "min": 99.0, "max": -99.0, "sum": 0.0})
            s["n"] += 1
            s["min"] = min(s["min"], factor)
            s["max"] = max(s["max"], factor)
            s["sum"] += factor
            continue
        d = decide(fam, lufs, peak)
        if d is None:
            skipped.append(path)
            continue
        # voice 峰值守卫：系数正好 1.0 表示「没越线、不需要压」⇒ 按文档不入表（判据 35tv 族）
        if fam == "voice" and d[0] >= 1.0:
            noop_voice.append(path)
            continue
        factor, delta = d
        table[path] = factor
        s = stats.setdefault(fam, {"n": 0, "min": 99.0, "max": -99.0, "sum": 0.0})
        s["n"] += 1
        s["min"] = min(s["min"], factor)
        s["max"] = max(s["max"], factor)
        s["sum"] += factor

    print("测量报告：%s" % src_label)
    if noop_voice:
        print("voice 未越峰值线、无需压低 ⇒ 不入表 %d 条（文档口径：其余不入表）" % len(noop_voice))
    print("测得文件 %d 个；入表 %d 条；测不出响度跳过 %d 个" % (len(meas), len(table), len(skipped)))
    for fam in ("bgm", "ambience", "sfx", "voice"):
        s = stats.get(fam)
        if not s:
            continue
        print("  %-9s %3d 条  系数 %.3f ~ %.3f（均值 %.3f）"
              % (fam, s["n"], s["min"], s["max"], s["sum"] / s["n"]))

    disk = disk_files()
    missing = sorted(disk - set(table))
    print("磁盘音频 %d 个，其中未入表 %d 个" % (len(disk), len(missing)))
    for k in missing[:10]:
        print("    %s" % k)

    old_keys = parse_table(args.out)
    dropped = dropped_existing_keys(old_keys, table)
    if dropped:
        print("\n❌ 拒写：%d 条既有表项仍存在于磁盘、却不在本次生成结果中（防静默丢行）：" % len(dropped))
        for k in dropped[:20]:
            print("    %s" % k)
        if len(dropped) > 20:
            print("    ……共 %d 个" % len(dropped))
        print("    → 先补测量报告（让报告覆盖这些文件）再重跑；本次未写盘。")
        return 5

    text = render(table, skipped, src_label, meas)
    if not args.apply:
        print("\n[dry-run] 未写文件；加 --apply 生成 %s" % os.path.relpath(args.out, ROOT))
        return 0

    # 🔴 写盘一律走 wb_io.write_checked（判据 35hz/35ia/35ms）：
    #    快照 → .bak → 原子写 → 写后强校验（行数/eol/必含串）→ 失败回滚。
    #    ⛔ 不要退回裸 open() + os.replace：tools/check_write_guard.py 会判「只写不检」违规。
    import wb_io
    try:
        wb_io.write_checked(
            args.out, text, eol="\n", backup_tag="audiolevel",
            must_contain=("AUDIO_LEVEL = {", "自动生成"),
        )
    except Exception as exc:                                    # noqa: BLE001
        print("❌ 写盘失败（已回滚）：%s" % exc)
        return 4
    raw = open(args.out, "rb").read()
    print("\n已写入 %s（%d 行，%d 字节，CRLF 差=%d）"
          % (os.path.relpath(args.out, ROOT), raw.count(b"\n"), len(raw),
             raw.count(b"\r\n")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
