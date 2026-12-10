# -*- coding: utf-8 -*-
"""voice 峰值守卫的「副作用预算」门禁：守卫可以压峰值，⛔ 不能把某条压成族里的异类。

来历（2026-10-25 主人 m01624「可以」）：
  给 voice 加峰值守卫后，232 条台词被压到真峰值 ≤ -1.0 dBTP。这是**用响度换峰值**——
  压得越狠的那条越"退后"。实测最狠的 `makkato_091.ogg` 播后 -19.4 LUFS，
  比台词族中位（-18.0）**轻 1.4 dB**。已试听通过（主人「还不错」），
  但这类偏移**没有任何门禁会抓**（`check_audio_levels.py` 只查覆盖面、`--loudness-gate` 查族间极差）。

本器查三件事（都从生成物行尾注释读，⛔ 不依赖仓外测量报告）：
  ① 每条 voice 项必须带测量注释 `# I=… TP=… → 播后/播后TP`（缺 ⇒ 生成器该重跑）；
  ② 播后真峰值必须 ≤ -1.0 dBTP + 容差（守卫失效/表被手改的硬信号）；
  ③ 播后响度不得低于**同族中位**超过 QUIET_MARGIN_DB（默认 3.0dB，理由见下方常量注释）；

退出码：0=通过｜1=有候选/违规（点名，给修法）｜3=表文件缺失（环境不满足）
"""
import argparse
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TABLE_DEFAULT = os.path.join(ROOT, "YYZA", "game", "data", "audio_levels.rpy")

QUIET_MARGIN_DB = 3.0        # 播后响度允许比同族中位低多少（见下方「阈值为什么是 3.0」）
PEAK_TOLERANCE = 0.05        # 播后真峰值允许的读数抖动（-1.0 dBTP 目标）
SILENT_LUFS = -60.0          # 原始就低于此的＝近静音/极短，不参与「偏轻」判定（测量下限值）

# 阈值为什么是 3.0（2026-10-25 实测定档，⛔ 别随手调低）：
#   全族 232 条播后中位 -18.4 LUFS；实测有 **22 条** 落在「比中位轻 1.0~2.7 dB」区间
#   （`makkato_349` 最狠 2.7 dB）——这是守卫「用响度换峰值」的**固有分布**，不是缺陷，
#   主人 2026-10-25 试听这批样本后判「还不错」。⇒ 阈值取 3.0 让它**现在是绿的**，
#   但一旦出现 >3 dB 的新离群（守卫被改坏、表被手改、新资产极端削波）立刻点名。
#   ⛔ 别为了让门禁「更好看」把它调到 2.x——那会把已裁定的存量重新变红。

ROW = re.compile(
    r'^\s*"(?P<path>[^"]+)":\s*(?P<coef>[0-9.]+),\s*#\s*'
    r'I=(?P<i>-?[0-9.]+)\s+TP=(?P<tp>[-+][0-9.]+)\s*→\s*'
    r'(?P<pi>-?[0-9.]+)/(?P<pp>[-+][0-9.]+)\s*$'
)
RAW_ROW = re.compile(r'^\s*"(?P<path>[^"]+)":\s*(?P<coef>[0-9.]+),\s*$')
FAM_HDR = re.compile(r'^\s*#\s*----\s*(?P<fam>[a-z]+)（')


def parse(table_path):
    """返回 (voice_entries, unannotated_voice, fam_of_line) —— voice 段由族注释界定。"""
    entries, unannotated = [], []
    fam = None
    for line in io.open(table_path, encoding="utf-8").read().splitlines():
        m = FAM_HDR.match(line)
        if m:
            fam = m.group("fam")
            continue
        if fam != "voice":
            continue
        m = ROW.match(line)
        if m:
            entries.append({
                "path": m.group("path"), "coef": float(m.group("coef")),
                "raw_i": float(m.group("i")), "raw_tp": float(m.group("tp")),
                "post_i": float(m.group("pi")), "post_tp": float(m.group("pp")),
            })
            continue
        m = RAW_ROW.match(line)
        if m:
            unannotated.append(m.group("path"))
    return entries, unannotated


def median(vals):
    s = sorted(vals)
    n = len(s)
    if n == 0:
        return 0.0
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--table", default=os.environ.get("YYZA_AUDIO_LEVELS", TABLE_DEFAULT))
    ap.add_argument("--margin", type=float, default=QUIET_MARGIN_DB)
    args = ap.parse_args()

    if not os.path.exists(args.table):
        print("ENV 系数表不存在：%s" % args.table)
        return 3
    entries, unannotated = parse(args.table)
    if not entries and not unannotated:
        print("ENV 表里没有 voice 段（或 voice 段为空）：%s" % args.table)
        return 3

    problems, candidates = [], []
    total = len(entries) + len(unannotated)

    if unannotated:
        problems.append(
            "voice 段有 %d 条缺测量注释（生成器该重跑）：%s"
            % (len(unannotated), "、".join(unannotated[:5]) +
               ("…" if len(unannotated) > 5 else "")))

    for e in entries:
        if e["coef"] > 1.0 + 1e-9:
            problems.append("%s 系数 %.4f > 1.0（voice 是峰值守卫，只压不抬）"
                            % (e["path"], e["coef"]))
        if e["post_tp"] > -1.0 + PEAK_TOLERANCE:
            problems.append("%s 播后真峰值 %+.2f dBTP > -1.00（守卫未压到位）"
                            % (e["path"], e["post_tp"]))

    med = median([e["post_i"] for e in entries]) if entries else 0.0
    judged = 0
    for e in entries:
        if e["raw_i"] < SILENT_LUFS:          # 近静音/极短：响度读数是下限值，无可比性
            continue
        judged += 1
        dev = med - e["post_i"]
        if dev <= args.margin:
            continue
        candidates.append("%s 播后 %.1f LUFS，比中位 %.1f 轻 %.1f dB（阈值 %.1f）"
                          % (e["path"], e["post_i"], med, dev, args.margin))

    print("系数表：%s" % args.table)
    print("voice 守卫 %d 条（其中 %d 条参与偏轻判定，%d 条近静音已排除）；"
          "播后响度中位 %.1f LUFS；播后真峰值最大 %+.2f dBTP"
          % (total, judged, total - judged, med,
             max([e["post_tp"] for e in entries], default=0.0)))
    print("偏轻阈值：中位 - %.1f dB（存量 1.0~2.7 dB 的 22 条已裁定接受，见文件头注释）" % args.margin)
    for p in problems:
        print("  ✗ %s" % p)
    for c in candidates:
        print("  ⚠ %s" % c)

    if problems:
        print("\n结论：❌ 硬违规 %d 条 —— 守卫失效或表被手改。修法：重跑 "
              "`python tools/gen_audio_levels.py --apply`；⛔ 别手改生成物。" % len(problems))
        return 1
    if candidates:
        print("\n结论：⚠ 有 %d 条候选（播后比中位轻超过 %.1f dB）。修法：先听一遍；"
              "确认是守卫造成的 ⇒ 复核 decide() 的 voice 分支；"
              "确认可接受 ⇒ 把实测区间写进本器文件头注释再调阈值（⛔ 别静默忽略）。"
              % (len(candidates), args.margin))
        return 1
    print("\n结论：✅ 通过（守卫全部 ≤ -1.00 dBTP，无超出阈值的偏轻条目）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
