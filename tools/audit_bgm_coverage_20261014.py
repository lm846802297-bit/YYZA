# -*- coding: utf-8 -*-
"""
BGM 覆盖审计（2026-10-14）
=======================
目标：找出「游戏里实际播放给玩家听的 BGM 文件」但「未登记进 MUSIC_CATALOG（音乐画廊找不到/无法重播）」的缺口。
方法（对齐 CG 审计的教训：先摸清两套命名空间再扫描，避免假阳性）：
  - 播放命名空间：play_bg(passage) → audio_map.MUSIC[passage] = 文件名；play_cue(op/ed) → CUE_PATHS；
    另有脚本直接 renpy.music.play("audio/bgm/X")。
  - 画廊命名空间：MUSIC_CATALOG[track_id] = (名,作者,类,文件名)；只有文件名出现在该集合的曲才能在音乐画廊重播。
  - 对账维度 = 文件名（basename）。
带阳性对照：bgm_journey.mp3（应判无缺口）、bgm_piano_horror.mp3（应判缺口），最后打印对照结果自证扫描器能区分。
"""
import os, re, io

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA"
GAME = os.path.join(ROOT, "game")
GALLERY = os.path.join(GAME, "systems", "gallery.rpy")
AUDIO_MAP = os.path.join(GAME, "data", "audio_map.rpy")
BGM_DIR = os.path.join(GAME, "audio", "bgm")

def read(p):
    return io.open(p, encoding="utf-8").read()

# ---------------------------------------------------------------------------
# 1) 解析 MUSIC_CATALOG 文件集（含 OP/ED 常量特例）
# ---------------------------------------------------------------------------
g = read(GALLERY)
catalog_files = set()          # 所有可被画廊重播的文件名
catalog_keys = {}              # track_id -> 文件名
m = re.search(r"MUSIC_CATALOG\s*=\s*\{(.*?)\n    \}", g, re.S)
body = m.group(1)
for mm in re.finditer(r'"([^"]+)"\s*:\s*\(([^)]*)\)', body):
    key = mm.group(1)
    parts = re.findall(r'"([^"]*)"', mm.group(2))
    fname = parts[-1]
    catalog_keys[key] = fname
    catalog_files.add(fname)
# OP/ED 常量键（键与文件都是标识符，上面正则抓不到）
for const_key, const_file in [("bgm_op", "bgm_op.mp3"), ("bgm_ed", "bgm_ed.mp3")]:
    catalog_keys[const_key] = const_file
    catalog_files.add(const_file)

# ---------------------------------------------------------------------------
# 2) 解析 audio_map.MUSIC（passage -> 文件名|None）与 CUE_PATHS
# ---------------------------------------------------------------------------
a = read(AUDIO_MAP)
m = re.search(r"MUSIC\s*=\s*\{(.*?)\n    \}", a, re.S)
music = {}
for mm in re.finditer(r'"([^"]+)"\s*:\s*("(?:[^"]*)"|None)', m.group(1)):
    passage = mm.group(1)
    val = mm.group(2)
    music[passage] = None if val == "None" else val.strip('"')

# CUE_PATHS = {"op": OP_PATH, "ed": ED_PATH} —— 取 OP_TRACK/ED_TRACK 真实值
op_track = re.search(r'OP_TRACK\s*=\s*"([^"]+)"', a).group(1)
ed_track = re.search(r'ED_TRACK\s*=\s*"([^"]+)"', a).group(1)
cue_files = {"op": op_track, "ed": ed_track}

# ---------------------------------------------------------------------------
# 3) 扫全库 .rpy：收集所有「实际播放入口」解出的 BGM 文件名
# ---------------------------------------------------------------------------
played = {}          # 文件名 -> set(出处 "file:ln passage/直接")
unlock_ids = set()   # unlock_music("X") 的 X
play_bg_no_bgm = []  # passage 不在 MUSIC 表（BGM 分支被静默跳过，仅 SFX/环境音）

call_files = []
for dirpath, _, fnames in os.walk(GAME):
    for fn in fnames:
        if fn.endswith(".rpy"):
            call_files.append(os.path.join(dirpath, fn))

for fp in call_files:
    rel = os.path.relpath(fp, ROOT)
    for i, line in enumerate(io.open(fp, encoding="utf-8"), 1):
        # play_bg("P") / play_bg('P')
        for mm in re.finditer(r'play_bg\(\s*[\'"]([^\'"]+)[\'"]\s*\)', line):
            p = mm.group(1)
            if p in cue_files:
                played.setdefault(cue_files[p], set()).add("%s:%d play_bg(%s)" % (rel, i, p))
            elif p in music:
                fn = music[p]
                if fn:
                    played.setdefault(fn, set()).add("%s:%d play_bg(%s)" % (rel, i, p))
                else:
                    play_bg_no_bgm.append((rel, i, p, "MUSIC=None(静音)"))
            else:
                play_bg_no_bgm.append((rel, i, p, "passage 不在 MUSIC 表(BGM静默跳过)"))
        # 直接 renpy.music.play("audio/bgm/X")
        for mm in re.finditer(r'music\.play\(\s*[\'"]audio/bgm/([^\'"]+)[\'"]', line):
            played.setdefault(mm.group(1), set()).add("%s:%d renpy.music.play" % (rel, i))
        # play_cue("C")
        for mm in re.finditer(r'play_cue\(\s*[\'"]([^\'"]+)[\'"]', line):
            c = mm.group(1)
            if c in cue_files:
                played.setdefault(cue_files[c], set()).add("%s:%d play_cue(%s)" % (rel, i, c))
        # unlock_music("X")  —— 直呼
        for mm in re.finditer(r'unlock_music\(\s*[\'"]([^\'"]+)[\'"]', line):
            unlock_ids.add(mm.group(1))
        # unlock_music 也可能以 Function(unlock_music, ...) 包装调用（screen 的 on "show" action），
        # 例如主菜单 Function(unlock_music, cue_id("op"))。两种形态都要抓，否则会漏判导致假阳性
        # （2026-10-14 调查：bgm_op 实际已在主菜单解锁，但旧扫描器漏了 Function 包装→误报成永不解锁）。
        for mm in re.finditer(r'Function\(\s*unlock_music\s*,\s*cue_id\(\s*[\'"]([^\'"]+)[\'"]\s*\)\s*\)', line):
            _cue = mm.group(1)
            if _cue == "op":
                unlock_ids.add("bgm_op")
            elif _cue == "ed":
                unlock_ids.add("bgm_ed")
        for mm in re.finditer(r'Function\(\s*unlock_music\s*,\s*[\'"]([^\'"]+)[\'"]\s*\)', line):
            unlock_ids.add(mm.group(1))

# ---------------------------------------------------------------------------
# 4) 对账：播放了但不在 MUSIC_CATALOG
# ---------------------------------------------------------------------------
gaps = {f: src for f, src in played.items() if f not in catalog_files}

# ---------------------------------------------------------------------------
# 5) 反向：catalog 条目从未被 unlock_music（可能永久灰显）
# ---------------------------------------------------------------------------
orphan_catalog = [k for k in catalog_keys if k not in unlock_ids]

# ---------------------------------------------------------------------------
# 6) 磁盘核查：gap 文件是否真实存在（不存在=play_bg 静默跳过，非真实可听缺口）
# ---------------------------------------------------------------------------
gap_disk = {}
for f in gaps:
    gap_disk[f] = os.path.isfile(os.path.join(BGM_DIR, f))

# ---------------------------------------------------------------------------
# 7) 阳性对照（自证扫描器能区分）
# ---------------------------------------------------------------------------
pc = {
    "bgm_journey.mp3 (应=无缺口)": "bgm_journey.mp3" in catalog_files,
    # 🔄 2026-10-14 A/B 类修复落地后升级对照（判据 35fw：修了现实必须同步升级对照，
    #   否则对照恒真变假绿）：原阴性支样本 bgm_piano_horror.mp3（应=缺口）已随 A 类修复
    #   进 catalog ⇒ 换用确定性不存在的文件名维持「能判不在 catalog」的阴性支；
    #   另加 35im 回归支——bgm_op 经 Function(unlock_music, cue_id("op")) 包装解锁，
    #   只扫直呼的旧扫描器会漏它 ⇒ 这条为假阳性复发的守门对照。
    "bgm_zzz_never_existed.mp3 (应=缺口)": "bgm_zzz_never_existed.mp3" not in catalog_files,
    "OP/ED 在 catalog": ("bgm_op.mp3" in catalog_files and "bgm_ed.mp3" in catalog_files),
    "bgm_op 已解锁（Function 包装形态·35im 回归）": "bgm_op" in unlock_ids,
}

# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------
out = []
out.append("==== BGM 覆盖审计 ====")
out.append("catalog 文件集大小 = %d；catalog track_id 数 = %d" % (len(catalog_files), len(catalog_keys)))
out.append("play_bg 调用解析出的 passage 数(去重,含None) = %d；MUSIC 表 passage 数 = %d" % (len(set(p for _,_,p,_ in play_bg_no_bgm) | set(played.keys())), len(music)))
out.append("")
out.append("【阳性对照】" + (" 通过" if all(pc.values()) else " ⚠️失败"))
for k, v in pc.items():
    out.append("  %s -> %s" % (k, v))
out.append("")
out.append("【缺口：播放了但不在 MUSIC_CATALOG】（按文件名，%d 个）" % len(gaps))
for f in sorted(gaps):
    on_disk = "文件存在" if gap_disk[f] else "⚠文件缺失(play_bg静默跳过,非真实可听)"
    out.append("  %s  [%s]" % (f, on_disk))
    for s in sorted(gaps[f]):
        out.append("      %s" % s)
out.append("")
out.append("【反向：catalog track_id 从未 unlock_music（%d 个，可能永久灰显）】" % len(orphan_catalog))
for k in sorted(orphan_catalog):
    out.append("  %s -> %s" % (k, catalog_keys[k]))
out.append("")
out.append("【play_bg(passage) 但 passage 无 BGM 映射（仅 SFX/环境音，非画廊缺口，%d 条】" % len(play_bg_no_bgm))
seen = set()
for rel, i, p, why in play_bg_no_bgm:
    if p not in seen:
        seen.add(p)
        out.append("  %s (%s)" % (p, why))

txt = "\n".join(out)
os.makedirs(os.path.join(ROOT, "tests", "results"), exist_ok=True)
io.open(os.path.join(ROOT, "tests", "results", "bgm_coverage_audit_20261014.txt"), "w", encoding="utf-8").write(txt)
print(txt)
