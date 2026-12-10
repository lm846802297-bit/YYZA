# -*- coding: utf-8 -*-
"""族内响度极差（spread）基线门禁：已裁定「不治」的极差，不许悄悄再变大。

来历（2026-10-25 · 主人裁定后补的门禁）：
  全库 720 个音频的族内原始响度极差长期存在——
    · bgm      24.4 dB（min `bgm_reveal.mp3` -34.7 / max `bgm_dark_shadows.mp3` -10.3）
      〔⚠️ 2026-11-08：`bgm_reveal` 改资产后实测 **17.9 dB**（min `bgm_testimony.mp3` -28.2）；
         基线仍留 24.4＝只拦扩大，下同〕
    · ambience 13.3 dB（min `ambience_rain.wav` -27.2 / max `ambience_stream.ogg` -13.9）
      〔原 10.7 dB（min `ambience_rain.mp3` -27.8）系 2026-10-25 取样；2026-11-07 主人裁定同步，见 BASELINE 注释〕
    · sfx      34.7 dB（min `sfx_bird.wav` -45.8 / max `sfx_musicbox_short.mp3` -11.1）
  两条修法都试过、都不划算：放开 +12dB 抬升封顶会把底噪一起抬（`bgm_reveal` 实测），
  按资产重做＝重编码（违保真度优先⑤）。⇒ 主人裁定**不动**，只记账。

  🔴 2026-11-07 实测复证（⛔ 别再拿"还有余量"论证放开封顶）：
    ⚠️ 2026-11-08 更新：`bgm_reveal.mp3` 已按候选 A 纯增益 +11.7 dB 改资产
    （I=-23.3 ／ TP=-8.0 ／ LRA 20.6），系数随之由 3.9811（+12.0 dB，撞封顶）
    降到 1.8408（+5.3 dB，播后 -18.0/TP -2.7）⇒ 下面这段复证数字是**改前的历史读数**，
    保留作「为何当初不改封顶」的取证，⛔ 不要当成现状引用。
    改前读数：`bgm_reveal.mp3`  I=-34.73 ／ **TP=-19.41** ／ LRA=18.70。
    TP 很低 ⇒ 数学上按真峰值封顶能安全抬到约 +18 dB（抬完 TP≈-2.7，不会削顶）。
    **但这正是当年实测否决的那条路**：抬升后底噪一起上来，听感更差（docstring 上句的"实测"即指此）。
    ⇒ 结论：4.7 dB 差额（播后 -22.7 低于同族目标 -18.0）是**故意留的取舍，不是漏算的 bug**；
    想真修只能重做母带（先降噪再抬）= 重编码 ⇒ 违保真度⑤。本器只记账，⛔ 不主张放开封顶。
  但「不动」不等于「不管」：新资产进来会让极差继续变大且**没有任何器会抓**
  （`check_audio_levels.py` 只查覆盖面、`check_voice_peak_budget.py` 只查 voice 播后偏离、
  `audio_diagnostics.py --loudness-gate` 是 screen 且读仓外报告）。

本器查两件事（2026-11-07 加第二件）：
  ① 每族**原始响度极差**相对基线不得扩大超过 `SPREAD_TOLERANCE_DB`（0.5dB）。
  ② 每族**最大增益偏离**｜20lg(coef)｜不得扩大超过 `MAX_GAIN_TOLERANCE_DB`（0.3dB）。
     为什么加：极差只是"最响-最轻"的代理，抓不到「母带离目标很远、靠系数硬拉」的资产——
     例如 `ambience_stream.ogg` 原始 -13.9（目标 -24）需 **-10.1 dB** 衰减，
     `bgm_reveal.mp3` 需 **+12.0 dB**（改前撞在抬升封顶上 ⇒ 播后仍比同族轻约 4.7 dB；
     2026-11-08 已改为「改资产 +11.7 dB」⇒ 现仅需 +5.3 dB，不再有播后差额）。
     ⚠️ 现状最大偏离者已换成 `bgm_secret_manor.mp3`（+9.6 dB）。
     这类资产听感上是"这一首明显不对"，但极差可能完全没变 ⇒ 极差门禁看不见。
  数据源＝`YYZA/game/data/audio_levels.rpy` 的行尾测量注释（`# I=… TP=… → 播后/播后TP`），
  ⛔ 不读仓外测量报告（会过期、会被重扫覆盖）。
  近静音（`I <= SILENT_LUFS`，EBU R128 对 <0.4s / 近静音的下限读数）**不参与极差**——
  否则 8 个短 sfx 的 -70.0 会把 sfx 极差从 34.7 虚增到 58.9（2026-10-25 实测踩过）。

退出码：0=各族极差都在基线内｜1=有族极差扩大（点名 min/max 与新增量，给修法）｜3=表文件缺失/无测量注释（环境不满足）
"""
import argparse
import io
import os
import math
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TABLE_DEFAULT = os.path.join(ROOT, "YYZA", "game", "data", "audio_levels.rpy")

SPREAD_TOLERANCE_DB = 0.5    # 允许的极差增长（读数抖动 + 舍入）；超过即点名
MAX_GAIN_TOLERANCE_DB = 0.3  # 允许的「最大增益偏离」增长；超过即点名
SILENT_LUFS = -60.0          # 原始响度低于此＝近静音/极短，不参与极差（R128 下限读数）

# 「最大增益偏离」基线（2026-11-07 实测于同一张表；与 BASELINE 同理＝已裁定的存量事实）
#   · 读数口径：对每条资产算 20lg(coef)，取族内**绝对值最大**者。
#   · 现状（2026-11-07 实测）：bgm 12.0（bgm_reveal.mp3，正好撞 +12dB 抬升封顶）
#          ／ambience 10.1（ambience_stream.ogg 衰减）
#          ／sfx 6.0（pfx_ink_splash.wav）／voice 1.9（makkato_278.ogg）。
#   · ⚠️ 2026-11-08：bgm 侧现状已变为 **9.6（bgm_secret_manor.mp3）**（bgm_reveal 改资产后
#          不再撞封顶）。基线仍留 12.0（只拦「扩大」；下调会有下次新资产误报，见 BASELINE 注释）。
#   · ⛔ 别为了让门禁变绿去调这些数字；资产变轻/变响到需要更大系数时，先按下面「修法」处置。
GAIN_BASELINE = {"bgm": 12.0, "ambience": 10.1, "sfx": 6.0, "voice": 1.9}

# 基线（2026-10-25 实测于上表，主人裁定「不动」）。
# ⚠️ 这些数字是**已裁定的存量事实**，不是目标值：
#   · 想让某族极差变小 ⇒ 只有两条路（放宽抬升封顶会抬底噪／重编码资产），都要主人点头；
#   · 实测读数因资产增删而**变小**时，⛔ 别急着把基线往下调死（下一次新资产进来会误报），
#     先确认是永久移除还是临时状态；确需下调时同步改本节注释并写日志。
BASELINE = {
    "bgm":      {"spread": 24.4, "count": 71},
    # ambience：2026-11-07 主人裁定同步（原话「按你建议做」，建议原文＝
    #   `"ambience": {"spread": 13.3, "count": 12}` 并同步本节数字）。
    #   为何升：基线取样时族内 9 条；其后新增 `ambience_rain.wav`（11-01 cbb007a4）、
    #   `ambience_stream.ogg`（11-06 3de17ecb）等**设计内**资产 ⇒ 原始极差 13.3。
    #   为何不是坏资产：播放端 post 极差仅 1.1 dB（12 条播后值 -23.9~-25.0），听感齐平；
    #   原始极差只是母带不齐，且同日 `ambience_rain.mp3` 削顶已按方案 A 重做（2a84ce58）。
    "ambience": {"spread": 13.3, "count": 12},
    "sfx":      {"spread": 34.7, "count": 56},   # 63 条内 7 条近静音已排除
}

FAM_HDR = re.compile(r'^\s*#\s*----\s*(?P<fam>[a-z]+)（')
ROW = re.compile(
    r'^\s*"(?P<path>[^"]+)":\s*(?P<coef>[0-9.]+),\s*#\s*'
    r'I=(?P<i>-?[0-9.]+)\s+TP=(?P<tp>[-+][0-9.]+)\s*→\s*'
    r'(?P<pi>-?[0-9.]+)/(?P<pp>[-+][0-9.]+)\s*$'
)


def parse(table_path):
    """按族注释分段收集 (path, raw_i)；返回 {fam: [(path, i), ...]}。"""
    fam_of = {}
    fam = None
    for line in io.open(table_path, encoding="utf-8").read().splitlines():
        m = FAM_HDR.match(line)
        if m:
            fam = m.group("fam")
            fam_of.setdefault(fam, [])
            continue
        if fam is None:
            continue
        m = ROW.match(line)
        if m:
            fam_of[fam].append((m.group("path"), float(m.group("i")),
                                float(m.group("coef"))))
    return fam_of


def summarise(items):
    live = [(p, i, c) for p, i, c in items if i > SILENT_LUFS]
    dropped = len(items) - len(live)
    if not live:
        return None
    lo = min(live, key=lambda t: t[1])
    hi = max(live, key=lambda t: t[1])
    # 增益口径：coef 是播放时乘的线性系数 ⇒ 20lg(coef) 即"这条资产被拉了多少 dB"
    gains = [(p, round(20.0 * math.log10(c), 2) if c > 0 else -99.0) for p, _i, c in live]
    worst = max(gains, key=lambda t: abs(t[1]))
    return {
        "count": len(live), "dropped": dropped,
        "min_i": lo[1], "min_f": lo[0], "max_i": hi[1], "max_f": hi[0],
        "spread": round(hi[1] - lo[1], 1),
        "max_gain": abs(worst[1]), "max_gain_signed": worst[1], "max_gain_f": worst[0],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="族内响度极差基线门禁")
    ap.add_argument("--root", default=ROOT, help="项目根（阳性对照用临时根）")
    ap.add_argument("--table", default=None, help="表文件路径（默认 <root>/YYZA/game/data/audio_levels.rpy）")
    args = ap.parse_args(argv)

    table = args.table or os.path.join(args.root, "YYZA", "game", "data", "audio_levels.rpy")
    if not os.path.isfile(table):
        print("❌ 表文件缺失：%s" % table)
        print("   ⇒ 先跑 python tools/gen_audio_levels.py --apply")
        return 3

    try:
        fams = parse(table)
    except Exception as e:
        print("❌ 解析失败：%s: %s" % (type(e).__name__, e))
        return 3

    total = sum(len(v) for v in fams.values())
    if total == 0:
        print("❌ %s 里没有任何带测量注释的表项" % os.path.relpath(table, args.root))
        print("   ⇒ 生成器需带 --measure 重跑（注释是本器唯一数据源）")
        return 3

    print("表：%s（带测量注释 %d 条）" % (os.path.relpath(table, args.root), total))
    bad = []
    gain_bad = []
    for fam in ("bgm", "ambience", "sfx", "voice"):
        if fam not in fams or not fams[fam]:
            continue
        s = summarise(fams[fam])
        if s is None:
            print("  %-9s 全部近静音，跳过" % fam)
            continue
        base = BASELINE.get(fam)
        if base is None:
            print("  %-9s %3d 条  极差 %5.1f（无基线，仅报告）" % (fam, s["count"], s["spread"]))
        else:
            delta = round(s["spread"] - base["spread"], 1)
            mark = "✅" if delta <= SPREAD_TOLERANCE_DB else "🔴"
            note = "" if s["dropped"] == 0 else "，排除近静音 %d" % s["dropped"]
            print("  %s %-9s %3d 条%s  极差 %5.1f（基线 %5.1f，Δ%+5.1f）  min %6.1f %s / max %6.1f %s"
                  % (mark, fam, s["count"], note, s["spread"], base["spread"], delta,
                     s["min_i"], os.path.basename(s["min_f"]), s["max_i"], os.path.basename(s["max_f"])))
            if delta > SPREAD_TOLERANCE_DB:
                bad.append((fam, s, base, delta))

        gbase = GAIN_BASELINE.get(fam)
        if gbase is not None:
            gdelta = round(s["max_gain"] - gbase, 1)
            gmark = "✅" if gdelta <= MAX_GAIN_TOLERANCE_DB else "🔴"
            print("      %s 最大增益偏离 %5.1f dB（%+5.1f，基线 %5.1f，Δ%+5.1f） %s"
                  % (gmark, s["max_gain"], s["max_gain_signed"], gbase, gdelta,
                     os.path.basename(s["max_gain_f"])))
            if gdelta > MAX_GAIN_TOLERANCE_DB:
                gain_bad.append((fam, s, gbase, gdelta))

    if not bad and not gain_bad:
        print("\n结论：✅ 极差与最大增益偏离都在基线内（容差 %.1f / %.1f dB）"
              % (SPREAD_TOLERANCE_DB, MAX_GAIN_TOLERANCE_DB))
        return 0

    if bad:
        print("\n结论：🔴 %d 个族的极差比基线扩大了（容差 %.1f dB）"
              % (len(bad), SPREAD_TOLERANCE_DB))
        for fam, s, base, delta in bad:
            print("  · %s：%.1f → %.1f（%+.1f dB）" % (fam, base["spread"], s["spread"], delta))
            print("    最轻 %6.1f %s ／ 最响 %6.1f %s"
                  % (s["min_i"], s["min_f"], s["max_i"], s["max_f"]))
    if gain_bad:
        print("\n结论：🔴 %d 个族的最大增益偏离比基线扩大了（容差 %.1f dB）"
              % (len(gain_bad), MAX_GAIN_TOLERANCE_DB))
        for fam, s, gbase, gdelta in gain_bad:
            print("  · %s：%.1f → %.1f dB（%+.1f dB）  ⇒ %s 需 %+.1f dB"
                  % (fam, gbase, s["max_gain"], gdelta,
                     s["max_gain_f"], s["max_gain_signed"]))
            print("    含义：母带离目标太远、播放端靠系数硬拉；听感会与同族明显不齐。")
    print("\n修法（三选一，⛔ 别为了让门禁变绿去改基线）：")
    print("  ① 新资产响度本来就是设计意图 ⇒ 主人裁定后同步 BASELINE 并写日志（附裁定原话）；")
    print("  ② 新资产是坏资产（像 2026-10-25 的 `ambience_fireplace.mp3` -54.1 LUFS）"
          " ⇒ 走 loudnorm 修资产 + gen_audio_levels.py 重跑；")
    print("  ③ 只是抬升封顶挡住了（曲子本来就轻、峰值又高）⇒ 报主人裁定，⛔ 别自行放宽封顶（会抬底噪）。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
