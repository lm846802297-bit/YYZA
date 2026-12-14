# -*- coding: utf-8 -*-
"""
《有翼之暗》音频系统审计（2026-09-14 · 音频系统 v1.0）
=====================================================================
对 data/audio_map.rpy 的映射表（MUSIC / SFX / AMBIENCE / UI_SFX）
与磁盘实际文件逐项对拍，并检查命名规范、通道注册、SFX 变体。

用法：
  python tools/verify_audio.py            # 仅审计（**不写盘**），stdout 印摘要
  python tools/verify_audio.py --stdout   # 审计 + stdout 全量输出
  python tools/verify_audio.py --write    # 审计 + 把报告写入 docs/03_质检与审计/_audio_audit_latest.md

🔴 2026-10-12 修（写盘副作用）：本器原**每次运行都覆写** `_audio_audit_latest.md`，而该文件
   是 **git 已跟踪** 的 ⇒ 跑一次门禁就把工作区改脏（`run_checks.py` 每跑一次就产生一条
   ` M docs/03_质检与审计/_audio_audit_latest.md`，且报告里的**行号**随他人改动漂移）
   ⇒ 现改为 **`--write` 显式才落盘**；默认只读、零副作用（判据 35fw 同族：检查器⛔ 不得改工作区）。

分级：
  FATAL  映射表引用了磁盘上不存在的文件（上线前必须清）
  WARN   命名/规范类问题（不阻断，但破坏一致性）
  INFO   信息类（变体探测、通道使用点统计）

退出码：0 无 FATAL；1 有 FATAL。
"""
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_MAP = os.path.join(ROOT, "YYZA", "game", "data", "audio_map.rpy")
AUDIO_SYS = os.path.join(ROOT, "YYZA", "game", "systems", "audio_system.rpy")
EXTRA_AUDIO_MAP = os.path.join(ROOT, "YYZA", "game", "systems", "music_extra.rpy")
BGM_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "bgm")
SFX_DIR = os.path.join(ROOT, "YYZA", "game", "audio", "sfx")
REPORT = os.path.join(ROOT, "docs", "03_质检与审计", "_audio_audit_latest.md")

TABLES = ("MUSIC", "SFX", "AMBIENCE", "UI_SFX")


# ----------------------------------------------------------------------
# 解析 audio_map.rpy 中的 dict 字面量（不执行 Ren'Py 代码）
# ----------------------------------------------------------------------
def extract_table(src, name):
    """提取 `NAME = {...}` 块，返回 {key: value}；值均为字符串或 None。"""
    m = re.search(r"\b%s\s*=\s*\{" % name, src)
    if not m:
        return None
    start = m.end()
    # 配平花括号（body 内不应有嵌套 dict，但保守处理）
    depth = 1
    i = start
    while i < len(src) and depth > 0:
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1
    body = src[start:i - 1]
    out = {}
    for m in re.finditer(r'"([^"]+)"\s*:\s*("([^"]*)"|None)', body):
        key = m.group(1)
        val = None if m.group(2) == "None" else m.group(3)
        out[key] = val
    return out


# ----------------------------------------------------------------------
# 检查项
# ----------------------------------------------------------------------
def audit():
    with open(AUDIO_MAP, encoding="utf-8") as fh:
        src = fh.read()

    fatal, warn, info = [], [], []

    tables = {}
    for t in TABLES:
        tables[t] = extract_table(src, t)
        if tables[t] is None:
            warn.append("[解析] 映射表 %s 未能解析（结构可能已变化）" % t)

    # 2026-12-15：原创配乐扩展把段落映射放在独立文件（不碰并行会话的 audio_map），
    # 审计需把它并入 MUSIC，否则新曲会被误报成孤儿。
    if os.path.isfile(EXTRA_AUDIO_MAP):
        with open(EXTRA_AUDIO_MAP, encoding="utf-8") as fh:
            extra_src = fh.read()
        m = re.search(r"_music_extra_map\s*=\s*\{(.*?)\}", extra_src, re.S)
        if m:
            if not isinstance(tables.get("MUSIC"), dict):
                tables["MUSIC"] = {}
            for key, val in re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', m.group(1)):
                tables["MUSIC"][key] = val

    # ---- 1. 文件存在性 ----
    # 只统计真实音频：跳过 .gitkeep 等隐藏占位文件（2026-09-19 加，消 2 条噪音 INFO）
    def _audio_only(names):
        return set(n for n in names if not n.startswith("."))
    bgm_files = _audio_only(os.listdir(BGM_DIR)) if os.path.isdir(BGM_DIR) else set()
    sfx_files = _audio_only(os.listdir(SFX_DIR)) if os.path.isdir(SFX_DIR) else set()

    for k, v in (tables.get("MUSIC") or {}).items():
        if v is None:
            continue  # 静音节段
        if v not in bgm_files:
            fatal.append("[MUSIC] %r 引用 %s —— 磁盘缺失" % (k, v))
    for k, v in (tables.get("SFX") or {}).items():
        if v not in sfx_files:
            fatal.append("[SFX] %r 引用 %s —— 磁盘缺失" % (k, v))
    for k, v in (tables.get("AMBIENCE") or {}).items():
        if v not in sfx_files:
            fatal.append("[AMBIENCE] %r 引用 %s —— 磁盘缺失" % (k, v))
    for k, v in (tables.get("UI_SFX") or {}).items():
        if v not in sfx_files:
            fatal.append("[UI_SFX] %r 引用 %s —— 磁盘缺失" % (k, v))

    # 未引用但占磁盘的文件（疑似孤儿）
    referenced = set(v for t in ("MUSIC",) if tables.get(t)
                     for v in tables[t].values() if v)
    for t in ("SFX", "AMBIENCE", "UI_SFX"):
        if tables.get(t):
            referenced.update(v for v in tables[t].values() if v)
    # OP/ED 走 init -1 的「单点定义」（OP_TRACK / ED_TRACK），并不进 MUSIC 表。
    # 缺这一步会把 bgm_op.mp3 / bgm_ed.mp3 误报成孤儿（2026-09-19 修正）。
    for m in re.finditer(r'^\s*(?:OP|ED)_TRACK\s*=\s*"([^"]+)"', src, re.M):
        referenced.add(m.group(1))
    # 预留库存：无 live cue 指向，但有意留在 audio/bgm/ 备后续段落调用。
    # 来源与来由见 YYZA/game/data/audio_map.rpy 的 MUSIC 表头「🔖 预留库存」段。
    RESERVED_BGM = {
        "bgm_sad_waltz.mp3",   # 原 ch3_after_curtain 终章落幕曲；09-15 该段改名 e5_outro 后转「静音继承」
    }
    for f in sorted(bgm_files):
        if f not in referenced and f not in RESERVED_BGM:
            info.append("[孤儿] audio/bgm/%s 未被任何映射引用" % f)
    sfx_used = set(v for t in ("SFX", "AMBIENCE", "UI_SFX")
                   if tables.get(t) for v in tables[t].values() if v)
    # 变体文件不进映射表——它们靠 <基文件主干>_NN.<扩展名> 约定被
    # sfx_variant_pool / play_sfx_v 自动发现。这里同步识别，避免误报孤儿。
    for v in (tables.get("SFX") or {}).values():
        if not v:
            continue
        stem, ext = os.path.splitext(v)
        for i in range(1, 10):
            cand = "%s_%02d%s" % (stem, i, ext)
            if cand in sfx_files:
                sfx_used.add(cand)
            else:
                break
    for f in sorted(sfx_files):
        if f not in sfx_used:
            info.append("[孤儿] audio/sfx/%s 未被任何映射引用" % f)

    # ---- 2. 命名规范 ----
    ascii_re = re.compile(r"^[A-Za-z0-9_.]+$")
    for dname, d in (("bgm", tables.get("MUSIC") or {}),):
        for k, v in d.items():
            if v is None:
                continue
            if not ascii_re.match(v):
                warn.append("[命名] %s: %r 非全 ASCII" % (dname, v))
            if " " in v:
                warn.append("[命名] %s: %r 含空格" % (dname, v))
    for dname, d in (("sfx", tables.get("SFX") or {}),
                     ("sfx", tables.get("AMBIENCE") or {}),
                     ("sfx", tables.get("UI_SFX") or {})):
        for k, v in d.items():
            if v is None:
                continue
            if not ascii_re.match(v):
                warn.append("[命名] %s: %r 非全 ASCII" % (dname, v))
            if not (v.startswith("sfx_") or v.startswith("ambience_")):
                warn.append("[命名] %s: %r 缺 sfx_/ambience_ 前缀" % (dname, v))

    # ---- 3. 通道注册与使用 ----
    if os.path.isfile(AUDIO_SYS):
        with open(AUDIO_SYS, encoding="utf-8") as fh:
            sys_src = fh.read()
        for ch in ("ambience", "ui"):
            reg = re.search(r"register_channel\(\s*\"%s\"" % ch, sys_src)
            if reg:
                info.append("[通道] %s 已在 systems/audio_system.rpy 注册" % ch)
            else:
                fatal.append("[通道] %s 未在 systems/audio_system.rpy 注册（get_channel 会抛异常）" % ch)
    else:
        fatal.append("[通道] systems/audio_system.rpy 缺失——ambience/ui 通道无注册来源")

    # 使用点扫描（剧本 + 系统 + 数据层 helper）
    scan_dirs = (os.path.join(ROOT, "YYZA", "game", "script"),
                 os.path.join(ROOT, "YYZA", "game", "systems"),
                 os.path.join(ROOT, "YYZA", "game", "data"))
    ch_usage = {}
    for d in scan_dirs:
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.endswith(".rpy"):
                continue
            with open(os.path.join(d, fn), encoding="utf-8") as fh:
                for ln, line in enumerate(fh, 1):
                    for ch in ("ambience", "ui", "sound", "music", "voice"):
                        if re.search(r'channel\s*=\s*"%s"' % ch, line):
                            ch_usage.setdefault(ch, []).append("%s:%d" % (fn, ln))
    for ch in ("ambience", "ui"):
        if ch_usage.get(ch):
            info.append("[通道] %s 使用点 %d 处（%s）" % (ch, len(ch_usage[ch]), ", ".join(ch_usage[ch][:5])))
        else:
            info.append("[通道] %s 当前无使用点（映射已定义，待文件就位）" % ch)

    # ---- 4. SFX 变体探测 ----
    variant_count = 0
    for k, v in (tables.get("SFX") or {}).items():
        stem, ext = os.path.splitext(v)
        found = []
        for i in range(1, 10):
            cand = "%s_%02d%s" % (stem, i, ext)
            if cand in sfx_files:
                found.append(cand)
            else:
                break
        if found:
            variant_count += len(found)
            info.append("[变体] %r 发现 %d 个变体（%s…）" % (k, len(found), found[0]))
    if variant_count == 0:
        info.append("[变体] 当前无 multi-shot 变体（play_sfx_v 将回退基文件；高频音效建议补变体）")

    return fatal, warn, info


def main():
    fatal, warn, info = audit()

    full = "--stdout" in sys.argv
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = []
    lines.append("# 音频系统审计报告（自动生成）")
    lines.append("")
    lines.append("> 生成时间：%s · 工具：tools/verify_audio.py · 依据：docs/02_系统设计/有翼之暗_音频系统设计_20260914.md" % now)
    lines.append("")
    lines.append("## 结论")
    lines.append("")
    lines.append("| 级别 | 数量 | 处置 |")
    lines.append("|---|---|---|")
    lines.append("| FATAL | %d | 上线前必清（资产缺失/通道未注册） |" % len(fatal))
    lines.append("| WARN | %d | 不阻断，建议整改 |" % len(warn))
    lines.append("| INFO | %d | 现状说明 |" % len(info))
    lines.append("")

    def dump(title, items):
        lines.append("## %s（%d）" % (title, len(items)))
        lines.append("")
        if not items:
            lines.append("_无_")
            lines.append("")
            return
        for it in items:
            lines.append("- `%s`" % it)
        lines.append("")

    dump("FATAL — 必须清理", fatal)
    dump("WARN — 规范建议", warn)
    dump("INFO — 现状", info)

    # 🔴 2026-10-12 修：默认⛔ 不写盘（本文件是 git 已跟踪的产物，跑门禁不该改工作区）
    do_write = "--write" in sys.argv
    if do_write:
        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))

    if do_write:
        print("[verify_audio] FATAL=%d WARN=%d INFO=%d → %s"
              % (len(fatal), len(warn), len(info), os.path.relpath(REPORT, ROOT)))
    else:
        print("[verify_audio] FATAL=%d WARN=%d INFO=%d（⛔ 未写盘；如需更新报告加 --write）"
              % (len(fatal), len(warn), len(info)))
    if full:
        for it in fatal + warn + info:
            print("  " + it)

    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main())
