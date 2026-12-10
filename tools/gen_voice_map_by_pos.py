# -*- coding: utf-8 -*-
"""gen_voice_map_by_pos.py —— 麦卡托语音「位置精确绑定」表生成器（voice-disambig · 2026-10-25）

【为什么要它】
`config.auto_voice` 上一批只按**纯文本**匹配（`data/voice_map.rpy` 的 `_YYZA_VOICE_TEXT_MAP`）：
台词文本 → 唯一录音。这挡不住「同一句台词在多个场景出现、各配不同录音」的歧义，
也挡不住「该行没有唯一台词」的点位。本生成器把这些**按位置**钉死。

【位置键是什么 · 已实测，不靠猜】
Ren'Py 传给 `config.auto_voice(tlid)` 的入参是 translation identifier，形态
`<label>_<md5[:8]>`（`renpy/translation/__init__.py:317` `unique_identifier()`）：
  · 前半 ＝ 该 say 所在 label（含分支 label），**不是**文件名/行号；
  · md5 只由该 say 的 `get_code()`（文本＋标签＋参数）决定 ⇒ **同文同后缀**，
    不同场景的同一句台词常共享后缀，靠它区分**不成立**；
  · 可靠处＝引擎为**每条 say 语句**各生成一条 id，且 id 内含 label ⇒
    整体 id 与「文件:行」是 1:1 的。
所以本器先让引擎把 `script.translator.default_translates`（member＝TranslateSay）
全量导出成 `tools/_voice_tlid_dump.json`（见 `--dump`），再与剧本里
`$ renpy.music.play("audio/voice/makkato/makkato_NNN.ogg", channel="voice", loop=False)`
的**行级数据源**（作者亲笔内联绑定）做「文件:行」连接：**录音取内联值，键取引擎 id**。

【每个点位的分类（可复算，不是目测）】
  ok        文本表已能解析到「与该行内联录音同一个文件」 ⇒ 既有路径，⛔ 不进 POS
  ok_defer  该 play 与它的 say 之间夹了别的语句（`$ start_text_glitch` / `scene` /
            `pause` / 另一个 play），但向后跨过这些语句找到的那句 makkato say
            经文本表解析**正好等于**内联录音 ⇒ 声音照样正确（内联 play 是孤儿，不扣分）
  pos       文本表解析不到 / 解析到**别的**录音 / 归一化后文本为空 ⇒ 进 POS 表
  gap       向后找不到可归属的 makkato say（跨到 menu/if/label/return 就停）⇒
            该位置 auto_voice 不会被调用，属真缺口，**不硬凑**
POS 表只收 `pos`。`ok` / `ok_defer` 一条都不收 ⇒ 既有 573 条按文本的路径零回归。

【用法】
  python tools/gen_voice_map_by_pos.py --dump     # 生成探针 → 跑一次引擎 → 导出 tlid 表 → 删探针
  python tools/gen_voice_map_by_pos.py --audit    # 只读：逐点位分类账 + 覆盖率（不写盘）
  python tools/gen_voice_map_by_pos.py            # 生成 POS 表（写 data/voice_map.rpy）+ coverage
  python tools/gen_voice_map_by_pos.py --report   # 刷新缺口清单 md 的小节 + coverage
  python tools/gen_voice_map_by_pos.py --all      # 上面全做（缺 dump 时先导）

写盘走 `tools/wb_io.py:write_checked`（备份 → 原子替换 → 写后强制校验 → 失败回滚），
备份 tag＝`vdisambig`（同 tag 只留最近一次）。

⛔ 本器只碰：data/voice_map.rpy（marker 区间）、tools/_voice_map_coverage.txt、
   docs/03_质检与审计/调查报告_语音录音缺口清单_20261025.md（marker 区间）、
   临时探针 YYZA/game/_voice_pos_probe.rpy（--dump 生成、跑完即删）。
"""
from __future__ import print_function

import argparse
import ast
import io
import json
import os
import re
import struct
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(REPO, "YYZA", "game")
SCRIPTS = os.path.join(GAME, "script")
DATA = os.path.join(GAME, "data", "voice_map.rpy")
SYS = os.path.join(GAME, "systems", "voice_map.rpy")
DUMP = os.path.join(REPO, "tools", "_voice_tlid_dump.json")
COVF = os.path.join(REPO, "tools", "_voice_map_coverage.txt")
PROBE = os.path.join(GAME, "_voice_pos_probe.rpy")
MD = os.path.join(REPO, "docs", "03_质检与审计",
                  "调查报告_语音录音缺口清单_20261025.md")
RENPY = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
VOICE_DIR = "audio/voice/makkato/"
LIB_DIR = os.path.join(GAME, "audio", "voice", "makkato")

BEGIN = u"# ==== POS-DISAMBIG-BEGIN"
END = u"# ==== POS-DISAMBIG-END"
MD_BEGIN = u"## 六、位置精确绑定（POS-DISAMBIG）· 2026-10-25"
MD_END = u"<!-- POS-DISAMBIG-END -->"

PLAY_RE = re.compile(
    r'^\s*\$?\s*renpy\.music\.play\(\s*"audio/voice/makkato/(makkato_[0-9A-Za-z_]+\.(?:ogg|wav))"'
    r'\s*,\s*channel="voice"')

# 向后找 say 时：遇到这些语句就停（分支/流程边界，跨过去就是猜）
STOP_RE = re.compile(r'^\s*(menu\s*:|if\s|elif\s|else\s*:|while\s|for\s|label\s|jump\s|'
                     r'call\s|return\s*$|python\s*:|init\s|screen\s|class\s|def\s)')
# 这些语句可以跨过去（纯演出/播放/无台词语句）
SKIP_RE = re.compile(r'^\s*(\$|scene\s|show\s|hide\s|play\s|stop\s|queue\s|pause\b|with\s|'
                     r'window\s|voice\s|image\s|transform\s|splashscreen|nvl\s|'
                     r'transform\s|style\s|default\s|define\s|\$\s)')
MAX_LOOKAHEAD = 40


# ---------------------------------------------------------------- 归一化
TAG_RE = re.compile(r"\[\[\s*[a-z\-]+\s*:\s*([^\]]*)\]\]")
BARE_RE = re.compile(r"\[\[[^\]]*\]\]")


def norm(text):
    """必须与 systems/voice_map.rpy 的 _yyza_voice_norm 逐字一致。"""
    if not text:
        return u""
    s = TAG_RE.sub(lambda m: m.group(1), text)
    s = BARE_RE.sub(u"", s)
    return u"".join([ch for ch in s if ch.isalnum()])


# ---------------------------------------------------------------- 读数据表
def load_table(path, var):
    """从 .rpy 里抽取 `var = {...}` 字面量（Python 3 的 ast 接受 u"" 前缀）。"""
    src = io.open(path, encoding="utf-8").read()
    i = src.find(var + " = {")
    if i < 0:
        raise SystemExit(u"⛔ 在 %s 找不到 %s 表" % (path, var))
    j = src.find("{", i)
    depth = 0
    k = j
    while k < len(src):
        ch = src[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    return ast.literal_eval(src[j:k + 1])


# ---------------------------------------------------------------- 扫点位
def iter_script_files():
    """只扫剧本目录。

    ⛔ 不能全 game/ 递归：`systems/voice_map.rpy:256` 是探针里的一行内联 play
    （P6x 复现生产形态用），递归进来会把点位总数撑成 595，分母失真。
    """
    out = []
    for root, dirs, files in os.walk(SCRIPTS):
        dirs[:] = [d for d in dirs if d not in ("cache", "saves", ".dsh")]
        for fn in files:
            if fn.endswith(".rpy") and not fn.startswith("_"):
                out.append(os.path.join(root, fn))
    out.sort()
    return out


def rel(path):
    return os.path.relpath(path, GAME).replace("\\", "/")


def first_stmt(lines, i):
    j = i + 1
    while j < len(lines):
        s = lines[j].strip()
        if s == u"" or s.startswith(u"#"):
            j += 1
            continue
        return j
    return None


def lookahead_say(lines, i, dump_idx, relpath):
    """play 之后（跳过演出/播放类语句）找到的第一句 makkato say；跨到流程边界就放弃。"""
    j = i + 1
    n = 0
    while j < len(lines) and n < MAX_LOOKAHEAD:
        n += 1
        raw = lines[j]
        s = raw.strip()
        if s == u"" or s.startswith(u"#"):
            j += 1
            continue
        got = [g for g in dump_idx.get((relpath, j + 1), []) if g.get("who") == "makkato"]
        if got:
            return j, got[0]
        if STOP_RE.match(raw):
            return None, None
        if SKIP_RE.match(raw):
            j += 1
            continue
        # 兜底：既不是已知演出语句、也没有 say 记录 ⇒ 当作 say 但引擎没认（可疑）
        j += 1
    return None, None


def scan_sites():
    sites = []
    for path in iter_script_files():
        lines = io.open(path, encoding="utf-8").read().splitlines()
        r = rel(path)
        for i, line in enumerate(lines):
            m = PLAY_RE.match(line)
            if not m:
                continue
            j = first_stmt(lines, i)
            sites.append({
                "file": r,
                "play_line": i + 1,
                "stmt_line": (j + 1) if j is not None else None,
                "voice": m.group(1),
                "inline": VOICE_DIR + m.group(1),
            })
    return sites


def load_dump():
    if not os.path.exists(DUMP):
        raise SystemExit(u"⛔ 缺 %s —— 先跑 `python tools/gen_voice_map_by_pos.py --dump`" % DUMP)
    raw = json.load(io.open(DUMP, encoding="utf-8"))
    idx = {}
    for x in raw:
        f = (x.get("file") or u"").replace("\\", "/")
        if f.startswith("game/"):
            f = f[5:]
        idx.setdefault((f, int(x.get("line") or 0)), []).append(x)
    return raw, idx


# ---------------------------------------------------------------- 分类
def classify(sites, text_map, ambig, dump_idx, lines_cache):
    for s in sites:
        lines = lines_cache[s["file"]]
        i = s["play_line"] - 1
        s.update({"tlid": None, "who": None, "key": None, "resolve": None,
                  "say_line": None, "status": "gap", "note": u""})
        j = first_stmt(lines, i)
        adj = None
        if j is not None:
            got = [g for g in dump_idx.get((s["file"], j + 1), []) if g.get("who") == "makkato"]
            if got:
                adj = got[0]
        if adj is not None:
            say_line, g, deferred = j + 1, adj, False
        else:
            jj, gg = lookahead_say(lines, i, dump_idx, s["file"])
            if gg is None:
                s["status"] = "gap"
                br = branch_says(lines, i, dump_idx, s["file"])
                if br:
                    s["note"] = (u"play 后是分支（if/elif/menu），分支内共 %d 句 makkato 台词"
                                 u"（%s）⇒ 无唯一台词，⛔ 不硬绑（绑错＝串音）"
                                 % (len(br), u"／".join(u"L%d" % b[0] for b in br[:6])))
                else:
                    s["note"] = u"play 后无 makkato say 可归属（跨到 menu/if/label/return 或无 say）"
                continue
            say_line, g, deferred = jj + 1, gg, True
        s["say_line"] = say_line
        s["tlid"] = g["tlid"]
        s["who"] = g.get("who")
        s["key"] = norm(g.get("what"))
        s["resolve"] = text_map.get(s["key"]) if s["key"] else None
        same = (s["resolve"] == s["inline"])
        if deferred and same:
            s["status"] = "ok_defer"     # 夹了语句，但最终那句解析到同一录音 ⇒ 声音正确
            continue
        if deferred and not same:
            s["status"] = "pos"
            s["note"] = u"play 与 say 之间夹语句（say@%d），文本表 %s" % (
                say_line, (u"解析到 " + os.path.basename(s["resolve"])) if s["resolve"]
                else u"查不到")
            continue
        if same:
            s["status"] = "ok"
            continue
        s["status"] = "pos"
        if not s["key"]:
            s["note"] = u"归一化后文本为空（原文 %r）⇒ 文本表永远查不到" % (g.get("what"),)
        elif s["key"] in ambig:
            s["note"] = u"文本重复歧义：文本表会播 %s，该行内联是 %s" % (
                os.path.basename(s["resolve"]) if s["resolve"] else u"（无，已剔除）",
                s["voice"])
        else:
            s["note"] = u"文本表会播 %s（≠ 该行内联 %s）＝串音" % (
                os.path.basename(s["resolve"]) if s["resolve"] else u"（查不到）", s["voice"])
    return sites


def lib_check(fn):
    p = os.path.join(LIB_DIR, os.path.basename(fn))
    return os.path.exists(p) and os.path.getsize(p) > 0


# ------------------------------------------------- 「文件存在」不等于「能出声」
def ogg_duration(path):
    """解析 ogg 末页 granule ⇒ 解码时长（秒）。纯标准库，⛔ 不依赖第三方。

    ⚠️ 这是本轮踩到的真坑：`makkato_557.ogg` 文件存在、`renpy.loadable()` 为 True，
    但 granule 只有 256（22.05kHz ⇒ **0.012 秒**）——探针里怎么播都
    `get_playing("voice")=None`，因为文件本来就等于空的。⇒ 资产核对必须查时长，
    不能只查 exists/size。
    """
    try:
        with open(path, "rb") as f:
            d = f.read()
    except OSError:
        return None
    i = 0
    last = 0
    while True:
        i = d.find(b"OggS", i)
        if i < 0 or i + 27 > len(d):
            break
        gran = struct.unpack("<Q", d[i + 6:i + 14])[0]
        nseg = d[i + 26]
        off = i + 27
        if off + nseg > len(d):
            break
        pl = sum(d[off:off + nseg])
        if gran:
            last = gran
        i = off + nseg + pl
    # 本库全是 22050Hz 单声道（实测 575 个 .ogg 全是 22050）
    return last / 22050.0


SHORT_SEC = 0.10   # 解码时长 < 0.10s ⇒ 视作「有文件但等于没声音」


def asset_audit(sites):
    """核对每个被引用的录音：存在 / 非空 / 解码时长。返回 (rows, bad)。"""
    seen = {}
    for s in sites:
        for fn in (s.get("inline"), s.get("resolve")):
            if fn:
                seen[fn] = True
    rows = []
    for fn in sorted(seen):
        p = os.path.join(LIB_DIR, os.path.basename(fn))
        ex = os.path.exists(p)
        sz = os.path.getsize(p) if ex else 0
        dur = ogg_duration(p) if ex else None
        rows.append((fn, ex, sz, dur))
    bad = [r for r in rows if (not r[1]) or r[2] <= 0 or r[3] is None or r[3] < SHORT_SEC]
    return rows, bad


def branch_says(lines, i, dump_idx, relpath):
    """play 后跨过分支边界，收集分支内出现的 makkato say 行号（用于解释 gap 的成因）。"""
    out = []
    n = 0
    k = i + 1
    while k < len(lines) and n < 40:
        n += 1
        if PLAY_RE.match(lines[k]):
            break
        if re.match(r'^\s*label\s', lines[k]):
            break
        for g in dump_idx.get((relpath, k + 1), []):
            if g.get("who") == "makkato":
                out.append((k + 1, g))
        k += 1
    return out


def load_sites_ready():
    text_map = load_table(DATA, "_YYZA_VOICE_TEXT_MAP")
    ambig = load_table(DATA, "_YYZA_VOICE_AMBIGUOUS")
    sites = scan_sites()
    lines_cache = {}
    for s in sites:
        if s["file"] not in lines_cache:
            lines_cache[s["file"]] = io.open(
                os.path.join(GAME, s["file"]), encoding="utf-8").read().splitlines()
    raw, idx = load_dump()
    classify(sites, text_map, ambig, idx, lines_cache)
    return sites, text_map


# ---------------------------------------------------------------- 写 POS 表
def build_pos_block(sites, nsites):
    pos = [(s["tlid"], s["inline"], s["who"]) for s in sites if s["status"] == "pos"]
    pos.sort()
    n_ok = len([s for s in sites if s["status"] in ("ok", "ok_defer")])
    L = []
    L.append(BEGIN + u" · tools/gen_voice_map_by_pos.py 生成，⛔ 勿手改 ====")
    L.append(u"# 位置精确绑定（voice-disambig · 2026-10-25）")
    L.append(u"# 键＝Ren'Py translation identifier（`<label>_<md5[:8]>`，"
             u"renpy/translation/__init__.py:317）：它对**每条 say 语句**唯一，")
    L.append(u"#   同一句台词出现在不同 label／不同行 ⇒ 不同 id —— 这正是纯文本表分不开的")
    L.append(u"#   %d 处重复台词，外加 1 处归一化后为空的「……」。"
             % len([s for s in sites if s["status"] == "pos" and s["key"] in
                    load_table(DATA, "_YYZA_VOICE_AMBIGUOUS")]))
    L.append(u"# 值＝(录音, 说话人)。录音取自该行紧邻的作者内联 `renpy.music.play(...)`，")
    L.append(u"#   ⛔ 非按序号推断、非手抄。")
    L.append(u"# 收录范围：仅「文本表查不到 / 查到别号 / 归一化后为空」的点位（%d 条）。"
             u"文本表已能正确解析的 %d 处**一条都不收** ⇒ 既有按文本的路径零回归。"
             % (len(pos), n_ok))
    L.append(u"# 生成方式：引擎导出的 `script.translator.default_translates`（%d 条，"
             u"tools/_voice_tlid_dump.json）" % nsites)
    L.append(u"#   × 剧本内联 play 的「文件:行」做连接 ⇒ 可复算。")
    L.append(u"init -6 python:")
    L.append(u"    _YYZA_VOICE_POS_MAP = {")
    for tlid, fn, who in pos:
        L.append(u'        u"%s": (u"%s", u"%s"),' % (tlid, fn, who))
    L.append(u"    }")
    L.append(END)
    return u"\n".join(L) + u"\n"


def splice(path, block, begin=BEGIN, end=END, backup_tag="vdisambig"):
    src = io.open(path, encoding="utf-8", newline="").read()
    eol = u"\r\n" if u"\r\n" in src else u"\n"
    flat = src.replace(u"\r\n", u"\n")
    i = flat.find(begin)
    if i >= 0:
        j = flat.find(end, i)
        if j < 0:
            raise SystemExit(u"⛔ %s 有 BEGIN 没 END，拒绝改" % path)
        j = flat.find(u"\n", j)
        j = len(flat) if j < 0 else j + 1
        new = flat[:i] + block + flat[j:]
    else:
        new = flat.rstrip(u"\n") + u"\n\n" + block
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import wb_io
    wb_io.write_checked(path, new, eol, backup_tag=backup_tag,
                        must_contain=(begin, end))
    return len(new.split(u"\n"))


# ---------------------------------------------------------------- 读数
def tally(sites):
    c = {}
    for s in sites:
        c[s["status"]] = c.get(s["status"], 0) + 1
    return c


def render_cov(sites):
    c = tally(sites)
    total = len(sites)
    voiced = c.get("ok", 0) + c.get("ok_defer", 0) + c.get("pos", 0)
    L = []
    L.append(u"inline_sites=%d  now_voiced=%d  still_silent=%d"
             % (total, voiced, total - voiced))
    L.append(u"# 生成：python tools/gen_voice_map_by_pos.py（voice-disambig · 2026-10-25）")
    L.append(u"# 口径：now_voiced ＝ 运行时解析出的录音**等于**该点位内联 play 的录音。")
    L.append(u"#   pos 条目经 _YYZA_VOICE_POS_MAP 按 tlid 精确接管；ok/ok_defer 走既有文本表。")
    L.append(u"# 分类：ok=%d  ok_defer=%d  pos=%d  gap=%d"
             % (c.get("ok", 0), c.get("ok_defer", 0), c.get("pos", 0), c.get("gap", 0)))
    L.append(u"")
    L.append(u"-- 仍不会发声的调用点（位置本身没有可归属台词，属资产缺口，不硬凑）--")
    for s in sites:
        if s["status"] == "gap":
            L.append(u"GAP    %s:%d  %s  %s" % (s["file"], s["play_line"], s["voice"], s["note"]))
    L.append(u"")
    L.append(u"-- 本轮由位置绑定（POS）接管的点位 --")
    for s in sites:
        if s["status"] == "pos":
            L.append(u"POS    %s:%d  %s  say@%s  tlid=%s  %s"
                     % (s["file"], s["play_line"], s["voice"], s["say_line"], s["tlid"],
                        s["note"]))
    L.append(u"")
    L.append(u"-- 内联 play 与它的 say 之间夹了别的语句、但声音仍正确的点位 --")
    for s in sites:
        if s["status"] == "ok_defer":
            L.append(u"DEFER  %s:%d  %s  say@%s（文本表解析到同一文件）"
                     % (s["file"], s["play_line"], s["voice"], s["say_line"]))
    rows, bad = asset_audit(sites)
    L.append(u"")
    L.append(u"-- 资产核对：被引用录音 %d 个；缺失/空/解码时长<%.2fs 的 %d 个 --"
             % (len(rows), SHORT_SEC, len(bad)))
    for fn, ex, sz, dur in bad:
        L.append(u"BAD    %s  exists=%s size=%d dur=%s"
                 % (os.path.basename(fn), ex, sz,
                    (u"%.3fs" % dur) if dur is not None else u"?"))
    return u"\n".join(L) + u"\n"


def render_md(sites, dump_n):
    c = tally(sites)
    total = len(sites)
    pos = [s for s in sites if s["status"] == "pos"]
    gap = [s for s in sites if s["status"] == "gap"]
    defer = [s for s in sites if s["status"] == "ok_defer"]
    voiced = c.get("ok", 0) + c.get("ok_defer", 0) + c.get("pos", 0)
    L = []
    L.append(MD_BEGIN)
    L.append(u"")
    L.append(u"> 本节由 `tools/gen_voice_map_by_pos.py --report` 生成，⛔ 勿手改（改生成器）。")
    L.append(u"")
    L.append(u"### 6.1 做法")
    L.append(u"")
    L.append(u"上一批 `config.auto_voice` 只按**台词文本**查表，文本重复即无解。本轮补一层"
             u"**位置键**：Ren'Py 交给 `config.auto_voice(tlid)` 的是 translation identifier"
             u"（`<label>_<md5[:8]>`，见 `renpy/translation/__init__.py:317`），"
             u"引擎为**每条 say 语句**各生成一条 ⇒ 用「文件:行」与引擎 id 连接，"
             u"即可把「同一句台词、不同场景、不同录音」逐一钉死。")
    L.append(u"")
    L.append(u"键由引擎导出（`tools/_voice_tlid_dump.json`，`script.translator.default_translates`"
             u" 全量 %d 条），录音取该行紧邻的作者内联 `renpy.music.play(...)`"
             u" ⇒ 非手抄、可复算。" % dump_n)
    L.append(u"")
    L.append(u"### 6.2 覆盖率")
    L.append(u"")
    L.append(u"| 口径 | 数值 |")
    L.append(u"| --- | --- |")
    L.append(u"| 内联调用点总数 | %d |" % total)
    L.append(u"| 运行时解析出的录音 **＝** 内联录音 | **%d / %d** |" % (voiced, total))
    L.append(u"| ├ 既有文本表已正确覆盖 | %d |" % c.get("ok", 0))
    L.append(u"| ├ play 与 say 之间夹语句、声音仍正确 | %d |" % len(defer))
    L.append(u"| └ 本轮 POS 位置绑定接管 | %d |" % len(pos))
    L.append(u"| 真缺口（位置本身无台词可归属） | %d |" % len(gap))
    L.append(u"")
    L.append(u"### 6.3 POS 接管的 %d 处（逐条）" % len(pos))
    L.append(u"")
    L.append(u"| 位置 | 内联录音 | 归属 say 行 | 修前行为 |")
    L.append(u"| --- | --- | --- | --- |")
    for s in pos:
        L.append(u"| `%s:%d` | `%s` | %s | %s |" % (s["file"], s["play_line"], s["voice"],
                                                    s["say_line"], s["note"]))
    L.append(u"")
    L.append(u"### 6.4 仍无声的 %d 处（诚实清单）" % len(gap))
    L.append(u"")
    L.append(u"| 位置 | 内联录音 | 原因 |")
    L.append(u"| --- | --- | --- |")
    for s in gap:
        L.append(u"| `%s:%d` | `%s` | %s |" % (s["file"], s["play_line"], s["voice"], s["note"]))
    L.append(u"")
    L.append(u"### 6.5 资产核对：文件存在 ≠ 能出声")
    L.append(u"")
    rows, bad = asset_audit(sites)
    L.append(u"被引用的录音 **%d** 个，逐个核 `exists` / `size` / **ogg 解码时长**"
             u"（末页 granule ÷ 22050Hz，纯标准库解析）；异常 **%d** 个：" % (len(rows), len(bad)))
    L.append(u"")
    if bad:
        L.append(u"| 录音 | 存在 | 字节 | 解码时长 | 说明 |")
        L.append(u"| --- | --- | ---: | ---: | --- |")
        for fn, ex, sz, dur in bad:
            L.append(u"| `%s` | %s | %d | %s | %s |"
                     % (os.path.basename(fn), ex, sz,
                        (u"%.3fs" % dur) if dur is not None else u"?",
                        u"空文件/损坏" if (not ex or sz <= 0) else
                        u"**时长过短（截断）**：文件在、`renpy.loadable()`=True，但播放瞬间就结束"
                        u"⇒ `get_playing(\"voice\")` 恒为 None"))
    else:
        L.append(u"无异常。")
    L.append(u"")
    L.append(u"### 6.6 落点")
    L.append(u"")
    L.append(u"POS 表落在 `YYZA/game/data/voice_map.rpy` 的 `_YYZA_VOICE_POS_MAP`"
             u"（marker 区间内，%d 条）；运行时由 `YYZA/game/systems/voice_map.rpy` 的"
             u" `_yyza_auto_voice()` **先**查它、再回落文本表，两条路径互不覆盖。" % len(pos))
    L.append(u"")
    L.append(MD_END)
    return u"\n".join(L) + u"\n"


# ---------------------------------------------------------------- dump
PROBE_SRC = u'''# -*- coding: utf-8 -*-
# _voice_pos_probe.rpy —— 一次性 tlid 导出探针（tools/gen_voice_map_by_pos.py --dump 生成，跑完即删）
# 目的：`config.auto_voice(tlid)` 的入参是 translation identifier（<label>_<md5[:8]>，
#   renpy/translation/__init__.py:317），不含文件名/行号 ⇒ 必须由引擎自己给出
#   (文件:行) ↔ tlid 的对应关系。本探针遍历
#   renpy.game.script.translator.default_translates（member＝TranslateSay）落盘。
# ⚠️ 别自建 label splashscreen（重复 label ⇒ lint 报错）；本探针由 systems/voice_map.rpy
#    的 _vmap_probe_label 里 `call expression` 进入（残片不存在时该行空转）。
init 900 python:
    _yyza_pos_probe_defined = True


label _yyza_pos_probe_label:

    python:
        import json as _ypd_json
        import io as _ypd_io
        _ypd_out = []
        for _ident, _node in renpy.game.script.translator.default_translates.items():
            _ypd_out.append({{
                "tlid": _ident,
                "file": (getattr(_node, "filename", None) or ""),
                "line": getattr(_node, "linenumber", 0),
                "who": getattr(_node, "who", None),
                "what": getattr(_node, "what", None),
            }})
        _ypd_path = _YYZA_VMAP_ROOT + "\\\\tools\\\\_voice_tlid_dump.json"
        with _ypd_io.open(_ypd_path, "w", encoding="utf-8", newline="\\n") as _f:
            _f.write(_ypd_json.dumps(_ypd_out, ensure_ascii=False, indent=0))
        _vmap_probe_log(u"PD0 dump tlids={{}} -> {{}}".format(len(_ypd_out), _ypd_path))

    return
'''


def do_dump():
    io.open(PROBE, "w", encoding="utf-8", newline="\n").write(PROBE_SRC)
    print(u"· 写探针 %s" % os.path.basename(PROBE))
    env = dict(os.environ)
    env["YYZA_VMAP_PROBE"] = "1"
    try:
        p = subprocess.run([RENPY, os.path.join(REPO, "YYZA")], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        out = (p.stdout or b"").decode("utf-8", "replace")
        tail = u"\n".join([x for x in out.splitlines() if x.strip()][-6:])
        if tail:
            print(u"· renpy 尾部输出:\n%s" % tail)
    finally:
        if os.path.exists(PROBE):
            os.remove(PROBE)
            print(u"· 已删探针 %s" % os.path.basename(PROBE))
    if not os.path.exists(DUMP):
        raise SystemExit(u"⛔ 探针没产出 dump，检查 tools/_voice_map.log 的 PD0 行")
    raw = json.load(io.open(DUMP, encoding="utf-8"))
    print(u"· dump OK: %d 条 tlid → tools/_voice_tlid_dump.json" % len(raw))
    return len(raw)


# ---------------------------------------------------------------- 主流程
def do_audit():
    sites, text_map = load_sites_ready()
    ambig = load_table(DATA, "_YYZA_VOICE_AMBIGUOUS")
    print(u"· 文本表 %d 条 / 歧义文本 %d 条" % (len(text_map), len(ambig)))
    per = {}
    for s in sites:
        v = per.setdefault(s["file"], [0, 0])
        v[0] += 1
        if s["status"] in ("ok", "ok_defer", "pos"):
            v[1] += 1
    print(u"· 内联点位 %d 处：" % len(sites))
    for f in sorted(per):
        print(u"    %-42s %3d 点位，覆盖 %3d" % (f, per[f][0], per[f][1]))
    c = tally(sites)
    print(u"· 分类：" + u"  ".join(u"%s=%d" % (k, c[k]) for k in sorted(c)))
    print(u"· 覆盖率 = %d/%d（严口径：解析到的文件 == 内联文件）"
          % (c.get("ok", 0) + c.get("ok_defer", 0) + c.get("pos", 0), len(sites)))
    print(u"")
    for s in sites:
        if s["status"] != "ok":
            print(u"  [%-8s] %s:%d  say@%s  %-18s tlid=%-42s key=%s%s"
                  % (s["status"], s["file"], s["play_line"], s["say_line"], s["voice"],
                     s["tlid"], s["key"] or u"", (u"\n             " + s["note"]) if s["note"] else u""))
    rows, bad = asset_audit(sites)
    print(u"· 资产核对：被引用录音 %d 个（存在性＋解码时长）" % len(rows))
    print(u"  缺失/空/解码过短（<%0.2fs）= %d 个" % (SHORT_SEC, len(bad)))
    for fn, ex, sz, dur in bad:
        print(u"    BAD %s exists=%s size=%d dur=%s"
              % (os.path.basename(fn), ex, sz,
                 (u"%.3fs" % dur) if dur is not None else u"?"))
    miss = [s for s in sites if not lib_check(s["voice"])]
    print(u"· 内联录音在库内缺失：%d 处" % len(miss))
    for s in miss:
        print(u"    MISSING %s:%d %s" % (s["file"], s["play_line"], s["voice"]))
    return sites


def do_write():
    sites, _tm = load_sites_ready()
    pos = [s for s in sites if s["status"] == "pos"]
    seen = {}
    for s in pos:
        if not s["tlid"]:
            raise SystemExit(u"⛔ pos 点位缺 tlid：%s:%d" % (s["file"], s["play_line"]))
        if s["tlid"] in seen:
            raise SystemExit(u"⛔ tlid 重复：%s" % s["tlid"])
        seen[s["tlid"]] = s
        if not lib_check(s["inline"]):
            raise SystemExit(u"⛔ 目标录音不在库内：%s:%d %s"
                             % (s["file"], s["play_line"], s["inline"]))
    raw, _idx = load_dump()
    block = build_pos_block(sites, len(raw))
    n = splice(DATA, block)
    print(u"· 已写 data/voice_map.rpy（POS %d 条，全文 %d 行）" % (len(pos), n))
    io.open(COVF, "w", encoding="utf-8", newline="\n").write(render_cov(sites))
    print(u"· 已写 tools/_voice_map_coverage.txt")
    return sites


def do_report():
    sites, _tm = load_sites_ready()
    raw, _idx = load_dump()
    splice(MD, render_md(sites, len(raw)), MD_BEGIN, MD_END, backup_tag="vdisambig")
    io.open(COVF, "w", encoding="utf-8", newline="\n").write(render_cov(sites))
    print(u"· 已写 docs/03_质检与审计/调查报告_语音录音缺口清单_20261025.md")
    print(u"· 已写 tools/_voice_map_coverage.txt")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.dump:
        do_dump()
        return
    if a.all:
        if not os.path.exists(DUMP):
            do_dump()
        do_write()
        do_report()
        return
    if a.audit:
        do_audit()
        return
    if a.report:
        do_report()
        return
    do_write()


if __name__ == "__main__":
    main()
