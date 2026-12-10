# -*- coding: utf-8 -*-
"""
《鸦》DLC 音频埋点器 v2（2026-10-25）
=====================================================================
把 docs/05_音频/鸦DLC_配乐蓝图_20261025.md 的每个 passage 插进 nohu_ch*.rpy。

v1 → v2 的改动（v1 实测未命中 8 处后的校正）
-------------------------------------------
v1 用「scene 名 + 第 N 次出现」定位，结果 8 处落空：同一 scene 在一章里反复出现
（`bg_nohu_sakura_riverbank` 在 ch05 出现 4 次、`bg_nohu_ruin` 在 ch09 一次都没有），
且部分章的 scene 名与蓝图预想不同。
v2 改用**段标记**定位：每章正文都有 `# A 松之丘（原作 L1775–L1789）` 这类注释，
它是「段落起点」的权威标记（原作者自己写的分节），比 scene 名稳定。

定位规则
--------
· 主锚＝段标记行（正则 `# <A-H> <标题>（原作 L…）`），插在该段**第一个 `scene` 之后**
  （即换景完成、第一句台词之前）。
· ch00-01 无段标记（它是序＋第一章的合章）⇒ 退回 scene 锚点。
· 幂等：该 passage 已存在则跳过 ⇒ 可重复运行。

用法：
  python tools/apply_nohu_audio_cues.py --dry     # 只报告（默认）
  python tools/apply_nohu_audio_cues.py --apply   # 真写（先留 .bak）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import os
import re
import shutil
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "YYZA", "game", "script")
TAG = ".bak_nohuaudio_20261025"

SEG_RE = re.compile(r"^\s*#\s*-{0,4}\s*([A-H])\s*[·：:']?\s*(.+?)\s*[（(]原作")
SCENE_RE = re.compile(r"^(\s*)scene\s+([A-Za-z0-9_]+)")

# ---------------------------------------------------------------------------
# 埋点表：文件 → [(段字母, 段标题关键词, passage), ...]
# 段标题关键词用于在多个同名段字母（如 ch24 有两个 'C'）里消歧，可为 None。
# ---------------------------------------------------------------------------
CUES_SEG = {
    "nohu_ch02": [
        ("A", "弟弟", "nohu_ch02_veranda"),
        ("C", "向导", "nohu_ch02_paddy"),
        ("D", "规矩", "nohu_ch02_footprints"),
        ("E", "鹭之池", "nohu_ch02_heron"),
        ("F", "外来者", "nohu_ch02_semiko"),
        ("G", "回程", "nohu_ch02_return"),
    ],
    "nohu_ch03": [
        ("A", "早晨", "nohu_ch03_morning"),
        ("B", "外面的世界", "nohu_ch03_lane"),
        ("C", "野长濑废屋", "nohu_ch03_ruin"),
        ("D", "朝萩", "nohu_ch03_knife"),
        ("E", "樱花", "nohu_ch03_sakura"),
    ],
    "nohu_ch04": [
        ("A", "都市回忆", "nohu_ch04_city"),
        ("B", "乙骨工作室", "nohu_ch04_otsukuni"),
        ("C", "鹭之池畔", "nohu_ch04_mercator"),
        ("D", "石阶", "nohu_ch04_palace"),
        ("E", "丑三时", "nohu_ch04_ushimitsu"),
    ],
    "nohu_ch05": [
        ("A", "松之丘", "nohu_ch05_hill"),
        ("B", "乙骨与外人", "nohu_ch05_rumor"),
        ("C", "梦想与野长濑", "nohu_ch05_dream"),
        ("D", "斑纹与阿啄", "nohu_ch05_madara"),
        ("E", "千本家餐桌", "nohu_ch05_dinner"),
    ],
    "nohu_ch06": [
        ("A", "不锁门", "nohu_ch06_gate_open"),
        ("C", "远臣闯门", "nohu_ch06_endo"),
        ("D", "蝉子与婚约", "nohu_ch06_semiko"),
        ("E", "笃郎责难", "nohu_ch06_atsuro"),
        ("F", "宣布薪能", "nohu_ch06_kagura_announce"),
    ],
    "nohu_ch07": [
        ("A", "薪能开场", "nohu_ch07_stage"),
        ("B", "观众席", "nohu_ch07_crowd"),
        ("D", "本殿开门", "nohu_ch07_mirror"),
        ("E", "翁", "nohu_ch07_okina"),
        ("F", "鸦群袭来", "nohu_ch07_crows"),
        ("G", "回家", "nohu_ch07_home"),
        ("H", "啜泣", "nohu_ch07_cry"),
    ],
    "nohu_ch08": [
        ("A", "近午的骚动", "nohu_ch08_death_news"),
        ("B", "三小孩结盟", "nohu_ch08_kids"),
        ("C", "白天的人偶", "nohu_ch08_doll_day"),
        ("D", "逼问", "nohu_ch08_toi"),
    ],
    "nohu_ch09": [
        ("A", "葬礼", "nohu_ch09_funeral"),
        ("B", "蝉子的憔悴", "nohu_ch09_grief"),
        ("C", "仓库的夜", "nohu_ch09_doll_night"),
        ("E", "芹槻的对谈", "nohu_ch09_kisarazu"),
    ],
    "nohu_ch10": [
        ("A", "编竹笼", "nohu_ch10_basket"),
        ("C", "废屋里的报告", "nohu_ch10_report"),
        ("F", "鹭之池畔的绳", "nohu_ch10_rope"),
        ("G", "麦卡托", "nohu_ch10_mercator"),
        ("H", "血红的暮色", "nohu_ch10_dusk_red"),
    ],
    "nohu_ch11": [
        ("A", "闪回", "nohu_ch11_flashback"),
        ("B", "蓑绪屋", "nohu_ch11_minookiya"),
        ("C", "葛", "nohu_ch11_kuzu"),
    ],
    "nohu_ch12": [
        ("A", "传召", "nohu_ch12_climb"),
    ],
    "nohu_ch13": [
        ("A", "幽暗的房间", "nohu_ch13_doll_room"),
        ("B", "硬拉出门", "nohu_ch13_hill"),
        ("C", "千原之丘", "nohu_ch13_hill"),
        ("D", "道路尽头", "nohu_ch13_no_path"),
        ("E", "当夜", "nohu_ch13_stone"),
    ],
    "nohu_ch14": [
        ("A", "中州", "nohu_ch14_islet"),
        ("B", "芋头田", "nohu_ch14_sakura"),
        ("C", "棉被外", "nohu_ch14_quilt"),
        ("D", "隔间门后", "nohu_ch14_hand"),
        ("E", "字条", "nohu_ch14_note"),
    ],
    "nohu_ch15": [
        ("A", "尸体", "nohu_ch15_body"),
        ("B", "芹槻和室", "nohu_ch15_kisarazu"),
        ("C", "野长濑废屋", "nohu_ch15_lab"),
        ("D", "翼赞会", "nohu_ch15_yokusankai"),
        ("E", "千本家玄关", "nohu_ch15_reveal"),
    ],
    "nohu_ch16": [
        ("A", "水桶旁", "nohu_ch16_bucket"),
        ("B", "哥哥硬拉", "nohu_ch16_bucket"),
        ("C", "后院回廊", "nohu_ch16_corridor"),
        ("D", "橡木林", "nohu_ch16_torizo"),
        ("E", "藤之宫家", "nohu_ch16_fujinomiya"),
        ("G", "龙树家", "nohu_ch16_mercator"),
    ],
    "nohu_ch17": [
        ("A", "满月之夜", "nohu_ch17_moon"),
        ("B", "持烛闯入", "nohu_ch17_toi_candle"),
        ("C", "隔晨的锁", "nohu_ch17_lock"),
        ("F", "鬼子", "nohu_ch17_madness"),
        ("G", "回程", "nohu_ch17_end"),
    ],
    "nohu_ch18": [
        ("A", "中州", "nohu_ch18_islet"),
        ("B", "火祭与木祭", "nohu_ch18_festival"),
        ("C", "宿舍", "nohu_ch18_dorm"),
        ("D", "菱形板", "nohu_ch18_board"),
        ("F", "对谈", "nohu_ch18_talk"),
    ],
    "nohu_ch19": [
        ("A", "成长", "nohu_ch19_growth"),
        ("B", "宫殿", "nohu_ch19_palace"),
        ("C", "教义", "nohu_ch19_doctrine"),
        ("E", "下山", "nohu_ch19_descent"),
        ("F", "樱花的夜", "nohu_ch19_sakura_night"),
    ],
    "nohu_ch20": [
        ("A", "缠到手腕", "nohu_ch20_bandage"),
        ("B", "母亲的声音", "nohu_ch20_mother"),
    ],
    "nohu_ch21": [
        ("A", "门外的怒吼", "nohu_ch21_confront"),
        ("B", "换上和服", "nohu_ch21_street"),
        ("C", "仓库二楼", "nohu_ch21_farewell"),
        ("D", "十个饭团", "nohu_ch21_rice"),
    ],
    "nohu_ch22": [
        ("A", "第一夜", "nohu_ch22_first_night"),
        ("B", "隔天的访客", "nohu_ch22_visitor"),
        ("D", "第二个脚步声", "nohu_ch22_closet"),
        ("E", "橘花", "nohu_ch22_kikka"),
        ("F", "橘花的梦想", "nohu_ch22_dream"),
    ],
    "nohu_ch23": [
        ("A", "河堤", "nohu_ch23_river"),
        ("B", "叔叔的梦想", "nohu_ch23_dream"),
        ("C", "家门口的哥哥", "nohu_ch23_door"),
        ("D", "钓鱼场", "nohu_ch23_forest"),
        ("E", "掐杀", "nohu_ch23_strangle"),
        ("F", "死后", "nohu_ch23_after"),
    ],
    "nohu_ch24": [
        ("A", "夜·废屋", "nohu_ch24_night"),
        ("B", "通宵思索", "nohu_ch24_think"),
        ("C", "红叶之道", "nohu_ch24_maple"),
        ("D", "雨", "nohu_ch24_rain"),
        ("E", "冒雨报信", "nohu_ch24_message"),
        ("F", "惨案", "nohu_ch24_massacre"),
        ("G", "头仪与葛", "nohu_ch24_last"),
        ("H", "笃郎与蝉子", "nohu_ch24_semiko"),
    ],
    "nohu_ch25": [
        ("A", "蝉子与松虫", "nohu_ch25_reflect"),
        ("B", "河岸湿地", "nohu_ch25_wetland"),
        ("C", "宫殿门前", "nohu_ch25_palace_gate"),
        ("D", "持统院", "nohu_ch25_tsuchimikado"),
        ("E", "自陈", "nohu_ch25_accuse"),
        ("F", "辨红绿", "nohu_ch25_colors"),
        ("G", "井底", "nohu_ch25_well"),
        ("H", "远臣与乙骨", "nohu_ch25_recap"),
    ],
    "nohu_ch26": [
        ("B", "无脸人偶", "nohu_ch26_doll"),
        ("C", "点火", "nohu_ch26_fire"),
        ("E", "大镜已死", "nohu_ch26_past"),
        ("F", "转变的契机", "nohu_ch26_turn"),
        ("G", "两个知情者", "nohu_ch26_two"),
        ("H", "人偶替身", "nohu_ch26_truth"),
    ],
}

# ch00-01 无段标记 ⇒ 退回 scene 锚点（文件, scene 名, 第 N 次, passage）
CUES_SCENE = [
    ("nohu_ch00-01", "bg_gatekeeper_booth_night_snow_86b", 1, "nohu_ch00_gate"),
    ("nohu_ch00-01", "bg_nohu_mountain_path", 1, "nohu_ch00_mountain"),
    ("nohu_ch00-01", "cg_nohu_road_pothole", 1, "nohu_ch01_road"),
    ("nohu_ch00-01", "black", 1, "nohu_ch01_black"),
    ("nohu_ch00-01", "bg_nohu_senbon_room", 1, "nohu_village"),
    ("nohu_ch00-01", "bg_nohu_senbon_veranda", 1, "nohu_ch01_veranda"),
    ("nohu_ch00-01", "cg_nohu_toi_pink_ears", 1, "nohu_ch01_toi"),
]


def read_text(path):
    with io.open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    """走 wb_io.write_checked（判据 35hz/35ia：脚本写盘必须过校验，⛔ 裸 open 写）。

    本项目曾因「脚本写完不看」出过静默半写事故；write_checked 做
    快照→备份→原子写→强制校验→失败回滚，故此处统一走它。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked
    # 目标 .rpy 的行尾从原文件探测（⛔ 不假定 LF）
    with io.open(path, "rb") as fp:
        head = fp.read(4096)
    eol = "\r\n" if b"\r\n" in head else "\n"
    write_checked(path, text, eol, backup_tag="nohuaudio")


def find_seg_scene_after(lines, letter, keyword):
    """找到匹配 (letter, keyword) 的段标记行，再返回其后的第一个 scene 行索引。"""
    seg_idx = None
    for i, l in enumerate(lines):
        m = SEG_RE.match(l)
        if not m:
            continue
        if m.group(1) != letter:
            continue
        title = m.group(2)
        if keyword and keyword not in title:
            continue
        seg_idx = i
        break
    if seg_idx is None:
        return None, None
    for j in range(seg_idx, min(seg_idx + 40, len(lines))):
        if SCENE_RE.match(lines[j]):
            return j, seg_idx
    # 段内无 scene（承接上一段布景）⇒ 就插在段标记行后
    return seg_idx, seg_idx


def find_scene_nth(lines, scene, nth):
    cnt = 0
    for i, l in enumerate(lines):
        m = SCENE_RE.match(l)
        if m and m.group(2) == scene:
            cnt += 1
            if cnt == nth:
                return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真写（默认 dry-run）")
    args = ap.parse_args()

    total_ins = total_skip = 0
    problems = []
    rows = []

    # ---- 段标记驱动 ----
    for fname, items in sorted(CUES_SEG.items()):
        path = os.path.join(SCRIPT, fname + ".rpy")
        if not os.path.exists(path):
            problems.append((fname, "文件不存在", ""))
            continue
        lines = read_text(path).split("\n")
        ins = skip = 0
        for letter, kw, passage in items:
            cue = '    $ play_bg("%s")' % passage
            if any(passage in l and "play_bg" in l for l in lines):
                skip += 1
                continue
            idx, seg_idx = find_seg_scene_after(lines, letter, kw)
            if idx is None:
                problems.append((fname, "段未找到: %s %s" % (letter, kw), passage))
                continue
            lines.insert(idx + 1, cue)
            ins += 1
        if args.apply and ins:
            bak = path + TAG
            if not os.path.exists(bak):
                shutil.copy2(path, bak)
            write_text(path, "\n".join(lines))
        total_ins += ins
        total_skip += skip
        rows.append((fname, ins, skip, len(items) - ins - skip))

    # ---- scene 驱动（ch00-01）----
    by_file = {}
    for fname, scene, nth, passage in CUES_SCENE:
        by_file.setdefault(fname, []).append((scene, nth, passage))
    for fname, items in sorted(by_file.items()):
        path = os.path.join(SCRIPT, fname + ".rpy")
        lines = read_text(path).split("\n")
        ins = skip = 0
        for scene, nth, passage in items:
            cue = '    $ play_bg("%s")' % passage
            if any(passage in l and "play_bg" in l for l in lines):
                skip += 1
                continue
            idx = find_scene_nth(lines, scene, nth)
            if idx is None:
                problems.append((fname, "scene 未找到: %s #%d" % (scene, nth), passage))
                continue
            lines.insert(idx + 1, cue)
            ins += 1
        if args.apply and ins:
            bak = path + TAG
            if not os.path.exists(bak):
                shutil.copy2(path, bak)
            write_text(path, "\n".join(lines))
        total_ins += ins
        total_skip += skip
        rows.append((fname, ins, skip, len(items) - ins - skip))

    print("%-16s %6s %6s %6s" % ("文件", "插入", "跳过", "问题"))
    for fname, ins, skip, bad in sorted(rows):
        print("%-16s %6d %6d %6d" % (fname, ins, skip, bad))
    print("\n合计：插入 %d ｜ 跳过 %d ｜ 问题 %d" % (total_ins, total_skip, len(problems)))
    if problems:
        print("\n问题明细：")
        for f, why, p in problems:
            print("   %-16s %-40s %s" % (f, why, p))
    print("\n模式：%s" % ("已写入" if args.apply else "dry-run（加 --apply 才写）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
