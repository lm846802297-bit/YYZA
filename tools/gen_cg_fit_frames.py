#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""gen_cg_fit_frames.py —— 一条命令取证：起探针 → warp 到剧本行 → 撤 flag → 归档帧（2026-10-27）

为什么要有它
------------
`cg_frame` 的缝填充（方案 C）只能在**真实渲染帧**上量（离线源图量不到缝、量不到面板色）。
此前的做法是手写 flag、手跑 `renpy.exe run --warp ...`、手删 flag，共 4 步且**易漏**：
  · 忘了删 flag ⇒ 下次随便跑一次游戏就在 tick 6 抢屏截图，污染正常游玩（最危险的那个）；
  · warp 行号写错 ⇒ 探针拍到的不是目标帧，且**看起来像成功**（PNG 照样生成）；
  · 截图写盘比 renpy 退出晚 ⇒ 立刻读文件读到上一轮的旧帧（假绿）。
本脚本把这三件事一次性焊死：flag 用 `try/finally` 保证撤、每条都核 `SHOT/DONE` 日志、
并按 **mtime 必须晚于启动时刻** 判「这张帧是本次新生成的」。

用法
----
    python tools/gen_cg_fit_frames.py                # 跑注册表里全部 5 条
    python tools/gen_cg_fit_frames.py --only makkato_chapel twins_17
    python tools/gen_cg_fit_frames.py --list         # 只看注册表，不跑
    python tools/gen_cg_fit_frames.py --archive      # 跑完把帧移进 tools/_archive_products_<日期>/
    python tools/gen_cg_fit_frames.py --force        # flag 已存在时也继续（默认拒绝）

退出码
------
    0  全部成功（每个目标都拿到本次新生成的 PNG）
    1  有目标失败（超时／日志无 SHOT 或 DONE／PNG 没更新）
    2  用法错误（未知目标名）
    3  ENV 不满足（找不到 Ren'Py SDK 或探针 `YYZA/game/_probe_cgfit.rpy`）——⛔ 不计违规（判据 35st）

探针契约（`YYZA/game/_probe_cgfit.rpy`，被 .gitignore 忽略、不入库）
-------------------------------------------------------------------
flag `tools/_cgfit_probe.flag` 每行一条：
  · 裸 image 名      ⇒ SHOW 模式（tick 6：renpy.scene() → hide 屏 → renpy.show(name)）
  · `CAPTURE:label`  ⇒ CAPTURE 模式（tick 45：不清 scene，只 hide 屏，拍剧本自己叠好的那一帧）
  · `BOUNDS:<tag>`   ⇒ 另记该 tag 的屏幕矩形
日志 `tools/_cgfit_probe.log`（append）关键行：`INIT` / `SHOW|CAPTURE` / `BOUNDS` / `BOUNDS_TAG` /
`SCREEN (w,h)` / `SHOT <path>` / `DONE tick=N`。拍完探针自己 `renpy.quit()`。
"""
import argparse
import datetime
import os
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402  —— 写后自检的唯一实现（判据 35hz／check_write_guard）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
GAME = os.path.join(ROOT, "YYZA")
PROBE = os.path.join(GAME, "game", "_probe_cgfit.rpy")
FLAG = os.path.join(TOOLS, "_cgfit_probe.flag")
LOG = os.path.join(TOOLS, "_cgfit_probe.log")
SHOTS = os.path.join(TOOLS, "_cgfit_shots")
DEFAULT_RENPY = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

# ⭐ 注册表：新增取证目标只改这里。key ＝ 截图名（落 tools/_cgfit_shots/<key>.png）
#   mode  : "show"（裸名）｜"capture"（CAPTURE:<key>，拍剧本已叠好的帧）
#   warp  : (相对 game/ 的脚本路径, 行号)  —— 必须是**可执行语句**行，见 renpy --warp 限制
#   bounds: 额外要记屏幕矩形的 tag（用于「立绘真实占位」这类几何取证）
TARGETS = {
    "makkato_chapel": dict(
        mode="show", image="frame_cg_makkato_chapel",
        warp=("script/d7_church.rpy", 1665), bounds=[]),
    "lake_boat": dict(
        mode="show", image="frame_cg_lake_boat",
        warp=("script/d5_makkato.rpy", 596), bounds=[]),
    "arima_18": dict(
        mode="show", image="frame_cg_arima_18_snow_night_return",
        warp=("script/d8_l4_reveal.rpy", 157), bounds=[]),
    "twins_17": dict(
        mode="show", image="frame_cg_arima_twins_17_with_daughters",
        warp=("script/d8_l4_reveal.rpy", 181), bounds=[]),
    "d3_yugao_warm": dict(
        mode="capture", image="d3_yugao_warm",
        warp=("script/d3_amine.rpy", 191),
        bounds=["spr_yugao", "frame_cg_shizuma_19_stair_glare"]),
    # ── 以下 9 条：`check_cg_fit_table.py` 快照里 gap≈1px 的**窄缝** CG（2026-10-27 补覆盖）
    #    8 张 1328×1776 ⇒ fit_w 807.6 ⇒ gap 1.2px；1 张 1047×1400 ⇒ fit_w 807.8 ⇒ gap 1.1px。
    #    缝宽 <2px 时 `check_cg_gap_fill.py` 判「缝宽不足、判据不适用」记 NOTE（⛔ 不判红也不假装量过）。
    "nohu_mercator": dict(
        mode="show", image="frame_cg_nohu_mercator",
        warp=("script/nohu_ch16.rpy", 1210), bounds=[]),
    "nohu_matsumushi_moon": dict(
        mode="show", image="frame_cg_nohu_matsumushi_moon",
        warp=("script/nohu_ch15.rpy", 136), bounds=[]),
    "nohu_semiko_pale": dict(
        mode="show", image="frame_cg_nohu_semiko_pale",
        warp=("script/nohu_ch02.rpy", 856), bounds=[]),
    "nohu_toi_entry": dict(
        mode="show", image="frame_cg_nohu_toi_entry",
        warp=("script/nohu_ch05.rpy", 164), bounds=[]),
    "nohu_kimono_sleeve": dict(
        mode="show", image="frame_cg_nohu_kimono_sleeve",
        warp=("script/nohu_ch08.rpy", 656), bounds=[]),
    "nohu_doll_vs_semiko": dict(
        mode="show", image="frame_cg_nohu_doll_vs_semiko",
        warp=("script/nohu_ch08.rpy", 677), bounds=[]),
    # 默认 variant=crimson 的 `frame_cg_nohu_doll_candle`；剧本实际挂点用的是 _at_ember 变体，
    # 这里只借该行作 warp 跳板（SHOW 模式由探针自己 show 指定 image）。
    "nohu_doll_candle": dict(
        mode="show", image="frame_cg_nohu_doll_candle",
        warp=("script/nohu_ch09.rpy", 319), bounds=[]),
    "nohu_kiss": dict(
        mode="show", image="frame_cg_nohu_kiss",
        warp=("script/nohu_ch17.rpy", 186), bounds=[]),
    "shizuki_cell_kneel": dict(
        mode="show", image="frame_cg_shizuki_01_cell_kneel",
        warp=("script/d8_l4_reveal.rpy", 1213), bounds=[]),
    # ── ch26 蝴蝶消散／河水复流 差分三帧（2026-11-09 h26-4 真机截图复核）──
    #    三行都是裸 `scene <cg> with dissolve` 语句行；CAPTURE 模式拍剧本叠好的真实帧。
    #    afterflow vs riverbed_end 同机位差分：只有水流区变化、河床/天空轮廓一致 ⇒ 差分生效。
    "nohu_riverbed": dict(
        mode="capture", image="cg_nohu_riverbed",
        warp=("script/nohu_ch26.rpy", 601), bounds=[]),
    "nohu_riverbed_end": dict(
        mode="capture", image="cg_nohu_riverbed_end",
        warp=("script/nohu_ch26.rpy", 696), bounds=[]),
    "nohu_riverbed_afterflow": dict(
        mode="capture", image="cg_nohu_riverbed_afterflow",
        warp=("script/nohu_ch26.rpy", 701), bounds=[]),
}

# 别名 → key（省得手打长名）
ALIAS = {
    "makkato": "makkato_chapel", "chapel": "makkato_chapel",
    "lake": "lake_boat", "boat": "lake_boat",
    "arima18": "arima_18", "a18": "arima_18",
    "twins": "twins_17", "t17": "twins_17",
    "yugao": "d3_yugao_warm", "warm": "d3_yugao_warm",
    # 窄缝批（gap≈1px）
    "mercator": "nohu_mercator", "matsumushi": "nohu_matsumushi_moon",
    "semiko": "nohu_semiko_pale", "toi": "nohu_toi_entry",
    "kimono": "nohu_kimono_sleeve", "dollvs": "nohu_doll_vs_semiko",
    "dollcandle": "nohu_doll_candle", "kiss": "nohu_kiss",
    "shizuki": "shizuki_cell_kneel",
    # ch26 riverbed 差分三帧
    "riverbed": "nohu_riverbed",
    "rbed": "nohu_riverbed",
    "rbed_end": "nohu_riverbed_end",
    "afterflow": "nohu_riverbed_afterflow",
    "af": "nohu_riverbed_afterflow",
}


def _png_name(t):
    """探针把帧存成 `<image 名>.png`（`_probe_cgfit.rpy` 第 122 行 `_cf_name + ".png"`），
    ⛔ 不是注册表 key；SHOW 目标正好是 `frame_cg_<id>.png` ＝ `check_cg_gap_fill.py` 认的名字。"""
    return "%s.png" % t["image"]


def _flag_lines(t):
    """按探针契约拼 flag 内容（顺序：模式行在前，BOUNDS 行在后）。"""
    if t["mode"] == "capture":
        lines = ["CAPTURE:%s" % t["image"]]
    else:
        lines = [t["image"]]
    lines += ["BOUNDS:%s" % tag for tag in t["bounds"]]
    return lines


def _read_new_log(from_pos):
    if not os.path.exists(LOG):
        return ""
    with open(LOG, "r", encoding="utf-8", errors="replace") as f:
        f.seek(from_pos)
        return f.read()


def run_one(key, renpy, timeout, verbose=True):
    """跑一个目标，返回 (ok: bool, msg: str)。flag 由 try/finally 保证撤掉。"""
    t = TARGETS[key]
    script, line = t["warp"]
    shot = os.path.join(SHOTS, _png_name(t))
    os.makedirs(SHOTS, exist_ok=True)
    if os.path.exists(shot):
        os.remove(shot)          # 先删旧帧 ⇒ 「存在」本身就等于「本次生成」（二次保险）
    log_pos = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    started = datetime.datetime.now()

    # 🔴 写后自检（check_write_guard／判据 35hz）：flag 写歪＝探针拍错帧，而且**看起来像成功**
    #   （PNG 照样生成）——与本脚本要防的「漏删 flag」同级危险。故走 wb_io.write_checked：
    #   写后强校验必须出现每条 flag 行，不符即回滚并抛（⛔ 不静默继续跑 renpy）。
    _flag_txt = "\n".join(_flag_lines(t)) + "\n"
    wb_io.write_checked(FLAG, _flag_txt, "\n", must_contain=tuple(_flag_lines(t)))
    try:
        cmd = [renpy, GAME, "run", "--warp", "%s:%d" % (script, line)]
        if verbose:
            print("  ▶ %s  ← --warp %s:%d  (%s)" % (key, script, line, t["mode"]))
        try:
            p = subprocess.run(cmd, cwd=ROOT, timeout=timeout,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            rc = p.returncode
            out = (p.stdout or b"").decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            return False, "超时 %ds（⛔ 大概率卡在某个交互上，检查 warp 行号）" % timeout
        except OSError as e:
            return False, "启动 renpy 失败：%s" % e
    finally:
        # 🔴 无论如何先撤 flag：漏撤会让下次正常游玩被探针抢屏（本脚本存在的首要理由）
        for _p in (FLAG, FLAG + ".bak_wb"):
            try:
                os.remove(_p)
            except OSError:
                pass

    tail = _read_new_log(log_pos)
    if "SHOT" not in tail:
        hint = ""
        if "INIT armed=False" in tail or not tail.strip():
            hint = "｜⛔ 探针没被激活（flag 路径／探针没被加载）"
        elif "CAPTURE" not in tail and "SHOW" not in tail:
            hint = "｜⛔ 没走到拍帧 tick（warp 行号可能不是可执行语句，或没到目标帧）"
        return False, "日志里没有 SHOT%s（renpy rc=%s）" % (hint, rc)
    if "DONE" not in tail:
        return False, "日志有 SHOT 但没有 DONE（探针中途退出）"

    if not os.path.exists(shot):
        return False, "日志说拍了，但 %s 不存在" % os.path.relpath(shot, ROOT)
    mtime = datetime.datetime.fromtimestamp(os.path.getmtime(shot))
    if mtime < started - datetime.timedelta(seconds=120):
        return False, "PNG mtime=%s 早于本次启动 %s（读到旧帧）" % (
            mtime.strftime("%H:%M:%S"), started.strftime("%H:%M:%S"))
    size = os.path.getsize(shot)
    if size < 20 * 1024:
        return False, "PNG 只有 %d B（疑似空白帧）" % size
    return True, "%s  %.0f KB  %s" % (
        os.path.relpath(shot, ROOT), size / 1024.0, mtime.strftime("%H:%M:%S"))


def _archive(keys, verbose=True):
    """把本次帧移进 tools/_archive_products_<YYYYMMDD>/（移动非删除，与产物归档规范一致）。"""
    dst = os.path.join(TOOLS, "_archive_products_%s" % datetime.date.today().strftime("%Y%m%d"))
    os.makedirs(dst, exist_ok=True)
    moved = []
    for key in keys:
        src = os.path.join(SHOTS, _png_name(TARGETS[key]))
        if not os.path.exists(src):
            continue
        target = os.path.join(dst, os.path.basename(src))
        n_src = os.path.getsize(src)
        if os.path.exists(target):        # 同名旧证据先让位，避免覆盖
            os.replace(target, target + ".prev")
            if not os.path.exists(target + ".prev"):
                raise RuntimeError(
                    "[gen_cg_fit_frames] ⛔ 让位重命名失败：%s" % (target + ".prev"))
        shutil.move(src, target)
        # 写后自检（判据 35hz）：移动也得核 —— 目标存在、字节数和源完全一致，否则当场炸
        if not os.path.exists(target) or os.path.getsize(target) != n_src:
            raise RuntimeError(
                "[gen_cg_fit_frames] ⛔ 归档写后自检失败：%s（期望 %d B，实得 %s）"
                % (os.path.relpath(target, ROOT), n_src,
                   os.path.getsize(target) if os.path.exists(target) else "不存在"))
        moved.append(os.path.relpath(target, ROOT))
    if verbose:
        print("  📦 归档 %d 个帧 → %s" % (len(moved), os.path.relpath(dst, ROOT)))
    return moved


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True, description="CG 缝填充取证：一条命令起探针取真机帧")
    ap.add_argument("--only", nargs="+", metavar="KEY", help="只跑指定目标（可用别名）")
    ap.add_argument("--list", action="store_true", help="列出注册表目标，不跑")
    ap.add_argument("--archive", action="store_true", help="跑完把帧归档到 tools/_archive_products_<日期>/")
    ap.add_argument("--force", action="store_true", help="flag 已存在也继续（默认拒绝，防顶掉别人的取证）")
    ap.add_argument("--renpy", default=os.environ.get("YYZA_RENPY", DEFAULT_RENPY), help="renpy.exe 路径")
    ap.add_argument("--timeout", type=int, default=240, help="单个目标的超时秒数（默认 240）")
    args = ap.parse_args(argv)

    if args.list:
        print("注册表（%d 条）：" % len(TARGETS))
        for k, t in TARGETS.items():
            print("  %-16s %-8s %-40s ← %s:%d" % (
                k, t["mode"], t["image"], t["warp"][0], t["warp"][1]))
        return 0

    keys = list(TARGETS)
    if args.only:
        keys = []
        for name in args.only:
            k = name if name in TARGETS else ALIAS.get(name)
            if not k or k not in TARGETS:
                print("❌ 未知目标 %r（--list 看全表）" % name)
                return 2
            if k not in keys:
                keys.append(k)

    # —— ENV 前置检查（⛔ 缺依赖不算违规，判 35st）——
    if not os.path.exists(args.renpy):
        print("🟡 ENV 找不到 Ren'Py SDK：%s" % args.renpy)
        print("   用 --renpy <路径> 或环境变量 YYZA_RENPY 指定；本项 ⛔ 不计失败。")
        return 3
    if not os.path.exists(PROBE):
        print("🟡 ENV 找不到探针 %s" % os.path.relpath(PROBE, ROOT))
        print("   （探针被 .gitignore 忽略、不进库，需本机自带；本项 ⛔ 不计失败。）")
        return 3
    if os.path.exists(FLAG) and not args.force:
        print("❌ 已存在 %s（可能有别的取证在跑）" % os.path.relpath(FLAG, ROOT))
        print("   内容 %r ⇒ 确认是残留就加 --force，或手动删掉。" %
              open(FLAG, "r", encoding="utf-8", errors="replace").read()[:120])
        return 1

    print("取证 %d 个目标 ｜ renpy=%s" % (len(keys), args.renpy))
    ok_keys, fails = [], []
    for key in keys:
        ok, msg = run_one(key, args.renpy, args.timeout)
        print(("  ✅ " if ok else "  ❌ ") + key + "  " + msg)
        (ok_keys if ok else fails).append(key)

    if args.archive and ok_keys:
        _archive(ok_keys)

    print("=" * 60)
    print("成功 %d / %d%s" % (len(ok_keys), len(keys),
                             "" if not fails else "（失败：%s）" % ", ".join(fails)))
    if fails:
        print("⛔ 有目标没取到本次新帧 —— ⛔ 别拿旧帧下结论")
        return 1
    print("✅ 全部取证完成；帧在 %s" % os.path.relpath(SHOTS, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
