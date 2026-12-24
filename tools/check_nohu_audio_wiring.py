# -*- coding: utf-8 -*-
"""《鸦》DLC 音频接线门禁（QA239）。

为什么需要它（2026-12-24 QA234–QA239 复盘）：
  1. QA234 教训：4 首 `bgm_nohu_*.ogg` 在盘上存在但没有任何剧本 passage 指向，
     玩家实际听不到；只看「MUSIC 表有值」看不出来，必须从**剧本字面调用**反推。
  2. QA235 教训：旧策划 passage 键与实际 scene 键是两套体系。`MUSIC` 里至今仍留着
     160 个历史蓝图键（脚本零调用），如果拿旧埋点表对账会误以为「已接线」
     （QA242 已把这 160 键清理归零；保留「零调用仅信息汇报」口径防将来误伤）。
  3. QA239 收口：`apply_nohu_audio_cues.py`（段标记策划键，132 键仅 11 键现役）
     与 `fill_nohu_audio_gaps.py`（背景语义补全，计划 92 项里 47 键已调用）均已退役；
     现役唯一入口＝本门禁（只读）。新换景接线按现役 scene 语义直接写 `play_bg`，
     由本器兜底，⛔ 不再使用旧自动埋点脚本。

判据：
  · 规则 1：《鸦》剧本（`YYZA/game/script/nohu_*.rpy`，去注释后）每个字面
    `play_bg("<key>")` 的 key 必须在 `MUSIC` 表中有定义——否则 play_bg 静默跳过，
    BGM 永远不会响。
  · 规则 2：盘上每个 `YYZA/game/audio/bgm/bgm_nohu_*.ogg` 必须被至少一个
    **实际被剧本调用**的 nohu passage 经 `MUSIC` 指向——否则是「盘上有曲、玩家听不到」。
    （`bgm_yyza_nohu_*.ogg` 属曲库/音乐鉴赏 `music_extra.rpy`，不在本器射程。）
  · 规则 3（QA244）：`AMBIENCE_CALLS` 中每个 `nohu_*` 键指向的环境音名必须在
    `AMBIENCE` 中有定义，且对应 `YYZA/game/audio/sfx/<file>` 实际存在——否则
    `play_ambience()` 对未知名/缺文件静默 return，玩家听不到新环境音层。
  · 历史零调用键仍只作信息汇报（默认 PASS，不拦门禁；`--show-legacy` 可列清单；
    现役为 0，保留该口径防将来误伤）。

退出码：0 PASS／1 FAIL（点名 key、文件:行号或曲名与修法）／3 ENV（缺表、缺目录、
表解析失败或扫描面为空）。

用法：
  python tools/check_nohu_audio_wiring.py
  python tools/check_nohu_audio_wiring.py --root <项目根>   # 供阳性对照使用
  python tools/check_nohu_audio_wiring.py --show-legacy     # 附列历史零调用键
"""
import argparse
import ast
import os
import re
import sys
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY_BG_RE = re.compile(r'play_bg\(\s*"([^"]+)"')


def strip_comment(line):
    """去掉行内 `#` 注释，字符串里的 `#` 与转义引号不受影响。"""
    out = []
    q = None
    esc = False
    for ch in line:
        if q:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == q:
                q = None
        else:
            if ch in "\"'":
                q = ch
                out.append(ch)
            elif ch == "#":
                break
            else:
                out.append(ch)
    return "".join(out)


def extract_dict(text, name):
    """从 Ren'Py 的 `init python` 块里抠出顶层 dict 并解析为 Python dict。"""
    m = re.search(r"^[ \t]{4}%s[ \t]*=[ \t]*\{" % re.escape(name), text, re.M)
    if not m:
        return None
    start = text.find("{", m.start())
    depth = 0
    q = None
    esc = False
    end = None
    j = start
    while j < len(text):
        ch = text[j]
        if q:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == q:
                q = None
        else:
            if ch in "\"'":
                q = ch
            elif ch == "#":
                nl = text.find("\n", j)
                j = len(text) if nl < 0 else nl
                continue
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        j += 1
    if end is None:
        return None
    body = text[start:end + 1]
    clean = "\n".join(strip_comment(l) for l in body.splitlines())
    try:
        d = ast.literal_eval(clean)
    except Exception:
        return None
    return d if isinstance(d, dict) else None


def collect_nohu_calls(root):
    """返回 (nohu 文件名列表, {key: [(相对路径, 行号), ...]})；目录缺失返回 (None, None)。"""
    script_dir = os.path.join(root, "YYZA", "game", "script")
    if not os.path.isdir(script_dir):
        return None, None
    files = []
    calls = defaultdict(list)
    for fn in sorted(os.listdir(script_dir)):
        if not (fn.startswith("nohu_") and fn.endswith(".rpy")):
            continue
        inc = os.path.join(script_dir, fn)
        if not os.path.isfile(inc):
            continue
        try:
            with open(inc, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            return None, None
        files.append(fn)
        rel = os.path.join("YYZA", "game", "script", fn)
        for idx, line in enumerate(lines, 1):
            code = strip_comment(line)
            for m in PLAY_BG_RE.finditer(code):
                calls[m.group(1)].append((rel, idx))
    return files, calls


def main(argv=None):
    ap = argparse.ArgumentParser(description="《鸦》DLC 音频接线门禁（QA239）")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="项目根目录（默认 tools 的上级）")
    ap.add_argument("--show-legacy", action="store_true", help="附列 MUSIC 中零调用的历史蓝图键")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)

    map_path = os.path.join(root, "YYZA", "game", "data", "audio_map.rpy")
    if not os.path.isfile(map_path):
        print("ENV: 找不到音频映射表 %s" % map_path)
        return 3
    try:
        with open(map_path, "r", encoding="utf-8", errors="replace") as f:
            map_text = f.read()
    except OSError as e:
        print("ENV: 读取 audio_map.rpy 失败：%s" % e)
        return 3
    music = extract_dict(map_text, "MUSIC")
    if music is None:
        print("ENV: audio_map.rpy 缺少 MUSIC 表或解析失败")
        return 3
    ambience = extract_dict(map_text, "AMBIENCE")
    amb_calls = extract_dict(map_text, "AMBIENCE_CALLS")
    if ambience is None or amb_calls is None:
        print("ENV: audio_map.rpy 缺少 AMBIENCE / AMBIENCE_CALLS 表或解析失败")
        return 3

    files, calls = collect_nohu_calls(root)
    if files is None:
        print("ENV: 找不到 YYZA/game/script")
        return 3
    if not files or not calls:
        print("ENV: 没有扫到任何 nohu_*.rpy 的字面 play_bg 调用（扫描面为空，⛔ 不当干净）")
        return 3

    bgm_dir = os.path.join(root, "YYZA", "game", "audio", "bgm")
    if not os.path.isdir(bgm_dir):
        print("ENV: 找不到 YYZA/game/audio/bgm")
        return 3
    disk_bgm = sorted(
        f for f in os.listdir(bgm_dir)
        if f.startswith("bgm_nohu_") and f.endswith(".ogg")
    )
    if not disk_bgm:
        print("ENV: audio/bgm 下没有 bgm_nohu_*.ogg（资产缺失或路径不对）")
        return 3

    print("==" * 39)
    print("《鸦》DLC 音频接线门禁（QA239）")
    print("  扫描：%d 个 nohu_*.rpy｜%d 处字面 play_bg｜%d 个 passage 键"
          % (len(files), sum(len(v) for v in calls.values()), len(calls)))

    failures = []
    fail_kinds = 0

    # 规则 1：剧本调用键必须都在 MUSIC 表
    missing_music = sorted(k for k in calls if k not in music)
    if missing_music:
        fail_kinds += 1
        failures.append("[规则1] %d 个 nohu passage 不在 MUSIC 表（play_bg 会静默跳过）："
                        % len(missing_music))
        for k in missing_music[:40]:
            loc = calls[k][0]
            failures.append("  - %s → %s:%d" % (k, loc[0].replace("\\", "/"), loc[1]))
        if len(missing_music) > 40:
            failures.append("  … 另有 %d 个" % (len(missing_music) - 40))
        failures.append("  修法：在 YYZA/game/data/audio_map.rpy 的 MUSIC 表补上键（None=进段停乐），"
                        "或改正剧本里的 passage 名。")
    else:
        print("  ✅ [规则1] nohu 字面 play_bg 全部在 MUSIC 表：%d/%d" % (len(calls), len(calls)))

    # 规则 2：盘上 nohu BGM 必须经实际调用可达
    reachable = set()
    for k in calls:
        val = music.get(k)
        if isinstance(val, str):
            reachable.add(val)
    unreachable = [f for f in disk_bgm if f not in reachable]
    if unreachable:
        fail_kinds += 1
        failures.append("[规则2] %d 首 bgm_nohu_*.ogg 盘上有、但无任何被调用的 passage 指向："
                        % len(unreachable))
        for f in unreachable:
            failures.append("  - %s" % f)
        failures.append("  修法：找到应使用它的现役 scene passage，在 MUSIC 表把该键指向它"
                        "（或确认是废弃曲目后按资产流程清理）。")
    else:
        print("  ✅ [规则2] bgm_nohu_*.ogg 全部可由实际调用到达：%d/%d"
              % (len(disk_bgm), len(disk_bgm)))

    # 规则 3：nohu_* 环境音层引用必须可解析且文件在盘
    amb_sfx_dir = os.path.join(root, "YYZA", "game", "audio", "sfx")
    nohu_amb_keys = [k for k in amb_calls if isinstance(k, str) and k.startswith("nohu_")]
    bad_amb_name = {}
    bad_amb_file = {}
    for k in nohu_amb_keys:
        val = amb_calls.get(k)
        if val is None:
            continue
        fname = ambience.get(val)
        if not isinstance(val, str) or not fname:
            bad_amb_name[k] = val
        elif not os.path.isfile(os.path.join(amb_sfx_dir, fname)):
            bad_amb_file[k] = fname
    if bad_amb_name or bad_amb_file:
        fail_kinds += 1
        if bad_amb_name:
            failures.append("[规则3] %d 个 nohu passage 的 AMBIENCE_CALLS 值不在 AMBIENCE 表："
                            % len(bad_amb_name))
            for k in sorted(bad_amb_name):
                failures.append("  - %s → %r" % (k, bad_amb_name[k]))
        if bad_amb_file:
            failures.append("[规则3] %d 个 nohu passage 的环境音文件在盘上不存在："
                            % len(bad_amb_file))
            for k in sorted(bad_amb_file):
                failures.append("  - %s → audio/sfx/%s" % (k, bad_amb_file[k]))
        failures.append("  修法：检查 audio_map.rpy 的 AMBIENCE / AMBIENCE_CALLS，"
                        "确保环境音名有定义且 YYZA/game/audio/sfx/ 下文件存在。")
    else:
        print("  ✅ [规则3] nohu 环境音层全部可解析且文件存在：%d/%d"
              % (len(nohu_amb_keys), len(nohu_amb_keys)))

    legacy = sorted(k for k in music if isinstance(k, str) and k.startswith("nohu_") and k not in calls)
    nohu_music = [k for k in music if isinstance(k, str) and k.startswith("nohu_")]
    called_nohu = [k for k in nohu_music if k in calls]
    legacy_note = "已清零" if not legacy else "保留未裁"
    print("  ℹ️ MUSIC 表共 %d 键｜nohu_* 键 %d（已调用 %d／历史零调用 %d，%s）"
          % (len(music), len(nohu_music), len(called_nohu), len(legacy), legacy_note))

    if args.show_legacy and legacy:
        print("  -- 历史零调用蓝图键 --")
        for k in legacy:
            print("    %s %s" % (k, music.get(k)))

    if failures:
        print("--" * 39)
        for line in failures:
            print(line)
        print("RESULT: FAIL（%d 类）" % fail_kinds)
        return 1

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())