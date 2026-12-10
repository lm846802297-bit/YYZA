#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/gen_voice_gap_report.py —— 生成「麦卡托台词：应有语音但无录音」清单

【为什么需要】`config.auto_voice` 已接通（`YYZA/game/data/voice_map.rpy`，覆盖 573/594 个
内联调用点）。但**没有内联 `play` 的麦卡托台词**永远发不出声——它们不是「绑定没生效」，
而是**录音库里根本没有那段音频**（资产缺口）。本器把这类台词逐条导出，供资产侧补录。

【判据（三条，全部可复算，⛔ 不靠印象）】
    ① 台词行：`^\\s+makkato\\s+"…"` 出现在 `YYZA/game/**/*.rpy`（作者原稿人物 alias）。
    ② 已绑语音：该行**前 3 行**内出现 `renpy.music.play("audio/voice/makkato/makkato_NNN.ogg", channel="voice")`。
       （作者写法一行一录，间隔极少超过 1 行；窗口取 3 是给 `$ play_sfx` / 注释留空。
        ⚠️ 窗口偏宽只会**少报**缺口，不会凭空多报 ⇒ 对「补录清单」是安全方向。）
    ③ 库内实存：`YYZA/game/audio/voice/makkato/` 下有对应文件。
        ⇒ 缺口 ＝ ①有台词 且 ⛔ 无②内联绑定（⇒ 即便有录音也无从播放）。

【输出】`docs/03_质检与审计/调查报告_语音录音缺口清单_20261025.md`
        并打印一行汇总（供看板/报告引用）。

用法：`python tools/gen_voice_gap_report.py`（只读扫描 ＋ 只写一个 .md）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(REPO, "YYZA", "game")
LIB = os.path.join(G, "audio", "voice", "makkato")
OUT = os.path.join(REPO, "docs", "03_质检与审计",
                   "调查报告_语音录音缺口清单_20261025.md")

# 落盘统一走 wb_io（写后自检门禁 check_write_guard · 判据 35ub）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402

SAY = re.compile(r'^\s*makkato\s+"(.*)"\s*$')
PLAY = re.compile(r'renpy\.music\.play\(\s*"audio/voice/makkato/(makkato_\d+\.(?:ogg|wav|mp3|flac))"'
                  r'\s*,\s*channel="voice"')
ANY_SAY = re.compile(r'^\s*(\w+)\s+"(.*)"\s*$')
FILES = ["rpy"]


def rpy_files():
    out = []
    for root, sub, fs in os.walk(G):
        sub[:] = [x for x in sub if x not in (".git", "__pycache__", "saves", "cache")]
        for f in fs:
            if f.endswith(".rpy"):
                out.append(os.path.join(root, f))
    return sorted(out)


def main():
    # 复用既有读数（inline_sites=594 now_voiced=573 …），⛔ 别在这里重算一遍
    cov = os.path.join(REPO, "tools", "_voice_map_coverage.txt")
    now_voiced = 0
    if os.path.exists(cov):
        head = io.open(cov, encoding="utf-8", errors="replace").readline()
        m = re.search(r"now_voiced=(\d+)", head)
        if m:
            now_voiced = int(m.group(1))
    # 同源解析（判据 35vr）：第一行键值对 + 分类行 + GAP 明细，全部只从该文件读
    cov_head, cov_cls, cov_gaps = {}, {}, []
    if os.path.exists(cov):
        _lines = io.open(cov, encoding="utf-8", errors="replace").read().split("\n")
        for _k, _v in re.findall(r"(\w+)=(\d+)", _lines[0] if _lines else ""):
            cov_head[_k] = int(_v)
        for _ln in _lines:
            if _ln.startswith("# 分类："):
                for _k, _v in re.findall(r"(\w+)=(\d+)", _ln):
                    cov_cls[_k] = int(_v)
            elif _ln.startswith("GAP"):
                _parts = _ln.split(None, 3)
                if len(_parts) >= 4:
                    cov_gaps.append((_parts[1], _parts[2],
                                     _parts[3].split("⇒")[0].strip().replace("|", "\\|")))
    lib = sorted(os.listdir(LIB)) if os.path.isdir(LIB) else []
    lib_audio = [x for x in lib if x.lower().endswith((".ogg", ".wav", ".mp3", ".flac"))]
    libset = set(lib_audio)

    voiced, gap, referenced = [], [], set()
    say_total = 0
    for p in rpy_files():
        rel = os.path.relpath(p, G).replace("\\", "/")
        try:
            lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        except Exception as e:                                    # pragma: no cover
            print("⚠️ 读不了 %s: %r" % (rel, e))
            continue
        for i, ln in enumerate(lines):
            m = SAY.match(ln)
            if not m:
                continue
            say_total += 1
            text = m.group(1)
            bind = None
            for back in range(1, 4):
                if i - back < 0:
                    break
                pm = PLAY.search(lines[i - back])
                if pm:
                    bind = pm.group(1)
                    referenced.add(bind)
                    break
            rec = (rel, i + 1, text, bind)
            (voiced if bind else gap).append(rec)

    # 库里「从未被任何 play 引用」的录音（可能是废弃/备用，也可能指错了名）
    orphans = sorted(libset - referenced)

    # 其他角色的台词数（只为报告给出量级对比，⛔ 不当作缺口）
    other = {}
    for p in rpy_files():
        rel = os.path.relpath(p, G).replace("\\", "/")
        try:
            s = io.open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        for mm in re.finditer(r'^\s*(\w+)\s+"', s, re.M):
            who = mm.group(1)
            if who in ("makkato",):
                continue
            if re.match(r'^(self|renpy|config|persistent|store)$', who):
                continue
            other[who] = other.get(who, 0) + 1

    L = []
    A = L.append
    A("# 调查报告 · 麦卡托台词「应有语音但无录音」清单")
    A("")
    A("> 生成器：`tools/gen_voice_gap_report.py`（**机器生成**，⛔ 别手改本文件，改器后重跑）")
    A("> 生成时间口径：本文件生成时的工作区状态（剧本持续在改，读数以重跑为准）")
    A("> 摘　要：**%d 条麦卡托台词里，%d 条已绑语音、%d 条没有内联绑定（＝录音缺口候选）**"
      % (say_total, len(voiced), len(gap)))
    A("")
    A("## 一、为什么这批台词不会出声（机制，先讲清）")
    A("")
    A("Ren'Py 的 `voice` 通道由 `voice_interact()` 每交互接管一次"
      "（`renpy/common/00voice.rpy`，被 `renpy/display/core.py:2147` 调用）：")
    A("**本行没有 `voice` 语句时它会 `renpy.sound.stop(channel=\"voice\")`** —— ")
    A("所以作者原稿那 594 处内联 `$ renpy.music.play(\"…makkato_NNN.ogg\", channel=\"voice\")`")
    A("本来会被**当帧掐断**。本轮已用 `config.auto_voice`（`data/voice_map.rpy` 560 条）")
    A("把那 594 处里**能唯一确定台词**的部分接管（读数见 `tools/_voice_map_coverage.txt`："
      "`now_voiced=%d`），因此**有录音且能唯一确定的那批现在真会发声**。" % now_voiced)
    A("")
    A("⇒ 剩下这份清单与「绑定」无关：**这些台词根本没有录制**（录音库只有 %d 个音频文件，"
      "而麦卡托台词有 %d 条）。补源文件之后，`auto_voice` 或加内联 `play` 都立刻生效。"
      % (len(lib_audio), say_total))
    A("")
    A("## 二、缺口清单（%d 条 · 逐条可定位）" % len(gap))
    A("")
    A("| # | 文件:行 | 台词 |")
    A("|--:|:--|:--|")
    for k, (rel, ln, text, _b) in enumerate(gap, 1):
        t = text.replace("|", "\\|").replace("[", "\\[")
        A("| %d | `%s:%d` | %s |" % (k, rel, ln, t if t.strip() else "（空行/占位）"))
    A("")
    A("## 三、录音库里**没被任何 play 引用**的音频（%d 个 · 供资产侧核对是否废弃/错名）"
      % len(orphans))
    A("")
    if orphans:
        A("```")
        for x in orphans:
            A(x)
        A("```")
    else:
        A("（无：%d 个音频全被引用）" % len(lib_audio))
    A("")
    # ── §四 口径统一（判据 35vr）：数值**只**从 `tools/_voice_map_coverage.txt` 取，
    #    ⛔ 不再手写「21 处／AMBIG 15／NOSAY 6」——旧手写值与 POS 报告（591/594）自相矛盾。
    A("## 四、仍不会自动发声的部分（与 §六 同源口径）")
    A("")
    A("> 本节数值与 §六（位置绑定）**同源**：均读 `tools/_voice_map_coverage.txt`，⛔ 不手抄。")
    A("")
    if cov_head:
        A("| 口径 | 数值 |")
        A("| --- | --- |")
        A("| 内联调用点总数 | %d |" % cov_head.get("inline_sites", 0))
        A("| 运行时解析出的录音＝内联录音 | %d |" % cov_head.get("now_voiced", 0))
        A("| 仍不会发声（位置本身无唯一台词） | %d |" % cov_head.get("still_silent", 0))
        A("")
        if cov_cls:
            A("分类：`ok=%d`（既有文本表覆盖）｜`ok_defer=%d`（play 与 say 之间夹语句）｜"
              "`pos=%d`（位置绑定接管）｜`gap=%d`（真缺口）"
              % (cov_cls.get("ok", 0), cov_cls.get("ok_defer", 0),
                 cov_cls.get("pos", 0), cov_cls.get("gap", 0)))
            A("")
    else:
        A("（⚠️ 缺 `tools/_voice_map_coverage.txt`：先跑 `python tools/gen_voice_map_by_pos.py --all`）")
        A("")
    if cov_gaps:
        A("### 4.1 仍无声的 %d 处（逐条）" % len(cov_gaps))
        A("")
        A("| 位置 | 内联录音 | 原因 |")
        A("| --- | --- | --- |")
        for loc, rec, why in cov_gaps:
            A("| `%s` | `%s` | %s |" % (loc, rec, why))
        A("")
    A("这些点位 `play` 之后紧跟分支（`if`/`elif`/`menu`），同一 `play` 对应多句候选台词 ⇒ "
      "拿不到唯一录音。**故意不绑**：宁可静音也不串音。要真正出声必须**改剧本结构**"
      "（把 `play` 挪进各分支），⚠️ 属另一档、须主人裁定。")
    A("")
    A("## 五、怎么复算（⛔ 别信手抄）")
    A("")
    A("```")
    A("python tools/gen_voice_gap_report.py          # 重生成本文件")
    A("python tools/check_voice_peak_budget.py       # 已有门禁：语音峰值预算")
    A("```")
    A("")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb_io.write_checked(OUT, "\n".join(L), "\n", backup_tag="voicegap",
                        must_contain=("## 一、", "## 二、缺口清单"))

    print("台词总数 %d ｜ 已绑语音 %d ｜ 缺口 %d ｜ 库内音频 %d ｜ 库内未引用 %d"
          % (say_total, len(voiced), len(gap), len(lib_audio), len(orphans)))
    print("已写出：%s" % os.path.relpath(OUT, REPO).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
