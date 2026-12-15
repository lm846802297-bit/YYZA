# -*- coding: utf-8 -*-
"""
阳性对照：tools/audio_diagnostics.py 的 `--loudness-gate`（响度落差异常门禁）
=============================================================================
项目惯例「新器必配 ctrl_* 阳性对照」（参照 tools/ctrl_check_ctrl_encoding_guard.py）。
本对照**不碰真实音频**：在临时目录现造小 wav，喂 `--audio-root` 给被测器，断言：

  ① 红样本（族内极差 46 dB ≫ 阈值 30 dB）⇒ rc=1，且**逐条点名该族与读数**
  ② 绿样本（族内极差 0.2 dB）⇒ rc=0，⛔ 不误伤
  ③ 空目录（无音频）⇒ rc=2（没查到，⛔ 不是违规）
  ④ 假 ffmpeg 路径 ⇒ rc=3（环境不满足，判据 35st：⛔ 缺依赖不当违规）
  ⑤ `--spread-threshold 0.5` 覆盖 ⇒ 同一绿样本变 rc=1（证明阈值真的生效）
  ⑥ 近静音样本 ⇒ 计入「不可测」并被点名（⛔ 不因测不出就静默略过）
  ⑦ 门禁模式**只读**：不重写 docs/…/_audio_diagnostics_latest.md（mtime 不变）

退出码：0=对照全部成立 ／ 1=有断言不成立 ／ 3=环境不满足（找不到 ffmpeg 或 python）
⚠️ 本器 rc=3 沿用全项目统一语义（35st），与被测器的 env 分支一致。

用法：python tools/ctrl_audio_diagnostics_loudness.py
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
import math
import re
import struct
import subprocess
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(HERE, "audio_diagnostics.py")
REPORT = os.path.join(ROOT, "docs", "03_质检与审计", "_audio_diagnostics_latest.md")
CTRL_CACHE_DIR = None

if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:                                     # 复用被测器的 ffmpeg 定位逻辑（⛔ 不另写一套）
    import audio_diagnostics as ad
except Exception:                        # noqa: BLE001
    ad = None

SR = 44100
FAILS = []


def ok(cond, title, detail=""):
    print("%s %s%s" % ("✅" if cond else "❌", title, ("　—　" + detail) if detail else ""))
    if not cond:
        FAILS.append(title)
    return cond


# ----------------------------------------------------------------------
# 造样本 wav（单声道 PCM16 正弦；amp=0 即绝对静音）
# ----------------------------------------------------------------------
def write_wav(path, dur_s, amp, freq=440.0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = int(dur_s * SR)
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, amp * math.sin(2 * math.pi * freq * i / SR))) * 32767))
        for i in range(n))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(frames)
    return path


def run_tool(args):
    if CTRL_CACHE_DIR and "--audio-root" in args:
        root_index = args.index("--audio-root")
        if root_index + 1 < len(args):
            case_tag = os.path.basename(os.path.abspath(args[root_index + 1])) or "root"
            args = list(args) + [
                "--cache-path",
                os.path.join(CTRL_CACHE_DIR, "loudness_cache_%s.json" % case_tag),
            ]
    proc = subprocess.run(
        [sys.executable, TOOL] + args, cwd=ROOT,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=600)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out


def keylines(out, n=4):
    """取输出里最有信息量的几行，便于人工复核。"""
    picked = [ln for ln in out.splitlines()
              if ("极差" in ln and ("超阈值" in ln or "OK" in ln))
              or "RESULT:" in ln or "不可测" in ln]
    return picked[:n]


# ----------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------
def main():
    print("=" * 96)
    print("阳性对照  ctrl_audio_diagnostics_loudness.py  ｜ 目标 tools/audio_diagnostics.py --loudness-gate")
    print("=" * 96)

    if not os.path.isfile(TOOL):
        ok(False, "被测器存在", TOOL + " 不存在")
        return 3
    if ad is None:
        ok(False, "可 import 被测器", "import audio_diagnostics 失败")
        return 3
    ffmpeg, source, tried = ad.find_ffmpeg(None)
    if not ffmpeg:
        print("⛔ 环境不满足：找不到 ffmpeg（rc=3）——先按下面提示补齐再跑本对照")
        ad.print_ffmpeg_missing(tried, prefix="[ctrl]")
        return 3
    print("被测器 ffmpeg = %s（来源：%s）" % (ffmpeg, source))

    report_mtime = os.path.getmtime(REPORT) if os.path.isfile(REPORT) else None
    tmp = tempfile.mkdtemp(prefix="yyza_ctrl_loudness_")
    global CTRL_CACHE_DIR
    CTRL_CACHE_DIR = tmp
    try:
        # ---- ① 红样本：同族内 46 dB 落差 ----
        red = os.path.join(tmp, "case_red")
        write_wav(os.path.join(red, "sfx", "sfx_ctrl_loud.wav"), 1.0, 0.999)
        write_wav(os.path.join(red, "sfx", "sfx_ctrl_quiet.wav"), 1.0, 0.005)
        write_wav(os.path.join(red, "sfx", "sfx_ctrl_silent.wav"), 0.30, 0.0)
        rc_red, out_red = run_tool(["--loudness-gate", "--audio-root", red])
        print("\n[红样本] rc=%d" % rc_red)
        for ln in keylines(out_red):
            print("   " + ln)
        ok(rc_red == 1, "① 红样本 rc=1（超阈值 ⇒ 违规候选）", "实际 rc=%d" % rc_red)
        ok("RESULT: FAIL" in out_red, "① 输出含 RESULT: FAIL")
        m = re.search(r"- sfx：极差 (\d+\.\d) dB > 阈值 (\d+\.\d) dB（最轻 (-?\d+\.\d) ／ 最响 (-?\d+\.\d) LUFS",
                      out_red)
        ok(bool(m), "① 逐条点名 sfx 族与读数（极差/阈值/最轻/最响）",
           m.group(0) if m else "未匹配到点名行")
        if m:
            spread, thr = float(m.group(1)), float(m.group(2))
            ok(spread > thr, "① 点名读数自洽（极差 %.1f > 阈值 %.1f）" % (spread, thr))
        ok("sfx_ctrl_silent.wav" in out_red, "⑥ 近静音样本被点名（不可测，⛔ 不静默略过）")
        ok(("不可测" in out_red), "⑥ 输出含「不可测」计数")

        # ---- ② 绿样本：同族内约 1 dB 落差（0.125 vs 0.14 ⇒ 20log ≈ 0.98 dB）----
        green = os.path.join(tmp, "case_green")
        write_wav(os.path.join(green, "sfx", "sfx_ctrl_a.wav"), 1.0, 0.125)
        write_wav(os.path.join(green, "sfx", "sfx_ctrl_b.wav"), 1.0, 0.140)
        rc_green, out_green = run_tool(["--loudness-gate", "--audio-root", green])
        print("\n[绿样本] rc=%d" % rc_green)
        for ln in keylines(out_green):
            print("   " + ln)
        ok(rc_green == 0, "② 绿样本 rc=0（合规不误伤）", "实际 rc=%d" % rc_green)
        ok("RESULT: PASS" in out_green, "② 输出含 RESULT: PASS")
        ok("超阈值族" not in out_green, "② 合规样本未报红")

        # ---- ⑤ 阈值覆盖真的生效（同一绿样本，阈值压到 0.5 dB ⇒ 转红）----
        rc_thr, out_thr = run_tool(["--loudness-gate", "--audio-root", green,
                                    "--spread-threshold", "0.5"])
        print("\n[阈值覆盖 0.5 dB] rc=%d" % rc_thr)
        for ln in keylines(out_thr):
            print("   " + ln)
        ok(rc_thr == 1, "⑤ --spread-threshold 覆盖生效（绿样本转红）", "实际 rc=%d" % rc_thr)
        ok("阈值 0.5" in out_thr, "⑤ 输出回显覆盖后的阈值")

        # ---- ③ 空目录：没扫到音频 ⇒ rc=2（⛔ 非违规）----
        empty = os.path.join(tmp, "case_empty")
        os.makedirs(empty, exist_ok=True)
        rc_empty, out_empty = run_tool(["--loudness-gate", "--audio-root", empty])
        print("\n[空目录] rc=%d" % rc_empty)
        for ln in keylines(out_empty):
            print("   " + ln)
        ok(rc_empty == 2, "③ 空目录 rc=2（没查到，⛔ 不当违规）", "实际 rc=%d" % rc_empty)
        ok("NO-AUDIO" in out_empty, "③ 输出含 RESULT: NO-AUDIO")

        # ---- ④ 假 ffmpeg：环境不满足 ⇒ rc=3（判据 35st）----
        bogus = os.path.join(tmp, "no_such_ffmpeg.exe")
        rc_env, out_env = run_tool(["--loudness-gate", "--audio-root", green, "--ffmpeg", bogus])
        print("\n[假 ffmpeg] rc=%d" % rc_env)
        for ln in [ln for ln in out_env.splitlines() if "环境不满足" in ln or "RESULT:" in ln][:3]:
            print("   " + ln)
        ok(rc_env == 3, "④ 缺 ffmpeg ⇒ rc=3（环境不满足，⛔ 不当音频违规）", "实际 rc=%d" % rc_env)
        ok("ENV-MISSING" in out_env, "④ 输出含 RESULT: ENV-MISSING")

        # ---- ⑧ 设计性近无声白名单：放行与不误伤 ----
        wl = os.path.join(tmp, "case_whitelist")
        write_wav(os.path.join(wl, "sfx", "sfx_ctrl_hi.wav"), 1.0, 0.999)
        write_wav(os.path.join(wl, "sfx", "sfx_ctrl_mid.wav"), 1.0, 0.30)
        write_wav(os.path.join(wl, "sfx", "sfx_bird.wav"), 1.0, 0.005)   # 白名单条目
        rc_wl, out_wl = run_tool(["--loudness-gate", "--audio-root", wl])
        print("\n[白名单样本] rc=%d" % rc_wl)
        for ln in keylines(out_wl):
            print("   " + ln)
        ok(rc_wl == 0, "⑧ 白名单条目被豁免 ⇒ rc=0（同族 46 dB 落差不再误判）", "实际 rc=%d" % rc_wl)
        ok("豁免" in out_wl and "sfx_bird.wav" in out_wl, "⑧ 输出点名豁免条目（可审计）")
        # 同形样本改名后不在白名单 ⇒ 必须仍报红（证明白名单不是「凡轻皆免」）
        wl_bad = os.path.join(tmp, "case_whitelist_neg")
        write_wav(os.path.join(wl_bad, "sfx", "sfx_ctrl_hi.wav"), 1.0, 0.999)
        write_wav(os.path.join(wl_bad, "sfx", "sfx_ctrl_mid.wav"), 1.0, 0.30)
        write_wav(os.path.join(wl_bad, "sfx", "sfx_ctrl_quiet2.wav"), 1.0, 0.005)
        rc_wlneg, out_wlneg = run_tool(["--loudness-gate", "--audio-root", wl_bad])
        print("\n[白名单阴性] rc=%d" % rc_wlneg)
        for ln in keylines(out_wlneg):
            print("   " + ln)
        ok(rc_wlneg == 1, "⑧ 同形未登记样本仍报红（白名单⛔ 不是「凡轻皆免」）",
           "实际 rc=%d" % rc_wlneg)
        ok("sfx_bird.wav" not in out_wlneg, "⑧ 阴性样本未冒领白名单")

        # ---- ⑦ 门禁模式只读：不重写报告 ----
        now_mtime = os.path.getmtime(REPORT) if os.path.isfile(REPORT) else None
        ok(report_mtime == now_mtime, "⑦ --loudness-gate 未写报告（只读门禁）",
           "报告 mtime %s → %s" % (report_mtime, now_mtime))
    finally:
        try:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:                                    # noqa: BLE001
            pass

    print("\n" + "=" * 96)
    if FAILS:
        print("❌ 阳性对照不成立 %d 项：%s" % (len(FAILS), "；".join(FAILS)))
        print("   被测器可能已失效（⚠️ 恒绿不可信：对照不成立时 ⛔ 别据其读数判音频合规）")
        return 1
    print("✅ 阳性对照全部成立（红/绿/空/环境/阈值覆盖/不可测点名/只读 共 9 组断言）")
    print("   ⇒ `--loudness-gate` 能准确报红并点名，且不误伤合规样本。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
