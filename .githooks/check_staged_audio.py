# -*- coding: utf-8 -*-
""".githooks/check_staged_audio.py —— 提交前「音频资产 ↔ 音量系数表」一致性门（档3）

为什么要有这一档（2026-10-25 主人「按你建议」批准）：
  `tools/check_audio_levels.py` 已经是门禁，但它**只在收尾全量回归时**才跑。
  而本仓是多会话并行开发，「加了一批 bgm 但忘了重跑生成器」这类提交会在收尾时
  才变成红灯，此时改动已经滚了几十个文件、分不清是谁漏的。
  ⇒ 把这条规则前移到**提交那一刻**：暂存里只要有音频资产，就核一次表。

为什么⛔ 不在钩子里直接跑 `tools/check_audio_levels.py`（判据 35gf）：
  那个器扫的是**磁盘全量**。并行会话刚加了 3 个 bgm 还没提交时，我的提交会被
  他们的文件判红（「不是我的漂移挡了我的提交」）。⇒ 本脚本只判**本次暂存**里
  涉及的那几个音频路径，与别人的在途资产完全隔离。

判据：
  rc=0 PASS   暂存的新增/修改音频（bgm/环境音/SFX）都有表项；暂存的删除音频没有残留表项；
              暂存的系数表本身每一条需覆盖族都有测量注释（表模式，2026-10-27 加）
  rc=1 FAIL   有暂存音频缺表项 / 有暂存删除的音频在表里还留着（表过期）/
              表里有需覆盖族的条目缺测量注释（疑为手写，见下）
  rc=3 ENV    找不到系数表、或不在 git 仓库里

表模式（2026-10-27 主人「按你建议」批准，判据补充）：
  资产门只查「本次暂存的音频」⇒ 有人直接手改 `audio_levels.rpy`（例如把某条
  0.8710 抹成 1.0000、或删掉行尾注释让它「看起来干净」）时，资产门是瞎的：
  没有新音频进暂存，门压根不触发。而缺注释的系数无法追溯来源。
  ⇒ 只要暂存里出现系数表本身，就把「需覆盖族（bgm/ambience/sfx）每一条都必须带
  `# I=… TP=… → …` 测量注释」反过来查一遍。
  ⛔ 仍然**不读磁盘**（同 35gf 的理由：并行会话在途资产不挡你的提交）。

用法：
  python .githooks/check_staged_audio.py               # 看暂存区（钩子里的用法）
  python .githooks/check_staged_audio.py --paths a,b   # 自测：直接喂路径，不读 git
"""
import argparse
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

AUDIO_PREFIX = "YYZA/game/audio/"
PLAY_PREFIX = "audio/"
# 要求「必须有表项」的族（voice 是峰值守卫，只登记需要压的，⛔ 不要求覆盖）
MUST_COVER = ("bgm", "ambience", "sfx")
EXTS = (".ogg", ".mp3", ".wav", ".flac")
TABLE_PATH = "YYZA/game/data/audio_levels.rpy"      # 系数表本体（表模式触发用）


def git(*args):
    out = subprocess.run(["git"] + list(args), cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8",
                         errors="replace")
    return out.returncode, (out.stdout or "")


def staged_paths():
    """返回 (新增/修改/重命名, 删除) 两批仓库相对路径。"""
    rc, out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    if rc != 0:
        return None, None
    add = [p.strip() for p in out.splitlines() if p.strip()]
    rc2, out2 = git("diff", "--cached", "--name-only", "--diff-filter=D")
    if rc2 != 0:
        return None, None
    dele = [p.strip() for p in out2.splitlines() if p.strip()]
    return add, dele


def table_text():
    """优先读**暂存区版本**的表（那才是即将提交的内容），否则读工作区。"""
    rc, out = git("show", ":YYZA/game/data/audio_levels.rpy")
    if rc == 0 and out.strip():
        return out, "暂存区"
    path = os.path.join(ROOT, "YYZA", "game", "data", "audio_levels.rpy")
    if not os.path.exists(path):
        return None, None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read(), "工作区"


def parse_table(text):
    """表文本 → {key: 行尾测量注释 or None}（与 tools/gen_audio_levels.parse_table 同口径）。

    行格式（生成器写出的样子）：
        "audio/bgm/x.ogg": 0.8710,  # I=-16.8 TP=-0.6 → -18.0/-1.0
    注释即「这条系数是量出来的」凭证（判据：系数是量了才有的）。
    """
    out = {}
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith('"'):
            continue
        quote = s.find('"', 1)
        if quote < 0:
            continue
        key = s[1:quote]
        if not key.startswith(PLAY_PREFIX):
            continue
        comment = None
        hi = s.find("#", quote)
        if hi > 0:
            comment = s[hi + 1:].strip()
        out[key] = comment
    return out


def parse_keys(text):
    """兼容旧调用：只要键集合。"""
    return set(parse_table(text))


def has_measure(comment):
    """行尾注释是否像「FFmpeg 量过」的读数（I=… TP=… → …）。"""
    if not comment:
        return False
    return ("I=" in comment) and ("TP=" in comment) and ("→" in comment)


def to_play_path(repo_path):
    """"YYZA/game/audio/bgm/x.mp3" → "audio/bgm/x.mp3"；非音频返回 None。"""
    if not repo_path.startswith(AUDIO_PREFIX):
        return None
    if os.path.splitext(repo_path)[1].lower() not in EXTS:
        return None
    return PLAY_PREFIX + repo_path[len(AUDIO_PREFIX):]


def family_of(play_path):
    try:
        import gen_audio_levels as GAL
        return GAL.family(play_path)
    except Exception:
        # 导入失败时按目录兜底（不阻断提交，但仍能给出有用判据）
        parts = play_path.split("/")
        if len(parts) >= 2 and parts[1] in ("bgm", "sfx", "voice"):
            return parts[1]
        return "other"


def main():
    ap = argparse.ArgumentParser(description="提交前音频资产 ↔ 音量系数表一致性门")
    ap.add_argument("--paths", default="",
                    help="自测用：逗号分隔的仓库相对路径（替代暂存区）")
    ap.add_argument("--table", default="",
                    help="自测用：直接读指定表文件（替代 git 暂存区/工作区）")
    ap.add_argument("--table-mode", action="store_true",
                    help="自测用：强制进入表模式（假装系数表被暂存）")
    args = ap.parse_args()

    if args.paths:
        add = [p.strip() for p in args.paths.split(",") if p.strip()]
        dele = []
    else:
        add, dele = staged_paths()
        if add is None:
            print("ENV 取不到暂存区改动（不在 git 仓库？）")
            return 3

    table_staged = args.table_mode or (TABLE_PATH in add)

    touched = [(p, to_play_path(p)) for p in add]
    touched = [(p, k) for p, k in touched if k]
    removed = [(p, to_play_path(p)) for p in dele]
    removed = [(p, k) for p, k in removed if k]

    if not touched and not removed and not table_staged:
        return 0        # 本次提交不涉及音频资产与系数表，零开销放行

    if args.table:
        try:
            with open(args.table, "r", encoding="utf-8", errors="replace") as fh:
                text, where = fh.read(), os.path.basename(args.table)
        except OSError as exc:
            print("ENV 读不到 --table 指定的表文件：%s（%s）" % (args.table, exc))
            return 3
    else:
        text, where = table_text()
    if text is None:
        print("ENV 找不到 YYZA/game/data/audio_levels.rpy（先跑 python tools/gen_audio_levels.py --apply）")
        return 3
    table = parse_table(text)
    keys = set(table)
    if not keys:
        print("FAIL 系数表解析为空，无法校验（表文件可能被截断）：YYZA/game/data/audio_levels.rpy")
        return 1

    print("音频资产门：本次暂存新增/修改 %d 个、删除 %d 个%s；系数表读自%s（%d 条键）"
          % (len(touched), len(removed),
             "、系数表本体已暂存（表模式）" if table_staged else "", where, len(keys)))

    missing, unmeasured, stale = [], [], []
    for repo_path, key in touched:
        fam = family_of(key)
        if fam in MUST_COVER and key not in keys:
            missing.append((key, fam))
        elif fam in MUST_COVER and not has_measure(table.get(key)):
            unmeasured.append((key, fam))
    for repo_path, key in removed:
        if key in keys:
            stale.append(key)

    # 表模式：需覆盖族的**每一条**都必须带测量注释（⛔ 不读磁盘 → 不掺别人的在途资产）
    table_unmeasured = []
    if table_staged:
        for key, comment in table.items():
            if family_of(key) in MUST_COVER and not has_measure(comment):
                table_unmeasured.append((key, family_of(key)))

    if missing:
        print("FAIL 有 %d 个暂存音频没有系数表项 ⇒ 播放时按原音量 1.0，同族响度会不齐：" % len(missing))
        for key, fam in missing[:20]:
            print("    [%s] %s" % (fam, key))
        print("    修法：先测量再重生成表并一起提交 ——")
        print("        python tools/audio_diagnostics.py --no-bundle --ffmpeg <ffmpeg.exe>  # 出测量报告")
        print("        python tools/gen_audio_levels.py --measure <报告.md> --apply")
        print("        git add YYZA/game/data/audio_levels.rpy")
    if unmeasured:
        print("FAIL 有 %d 个暂存音频的表项**没有测量注释**（疑为手写/空值，不是量出来的）："
              % len(unmeasured))
        for key, fam in unmeasured[:20]:
            print("    [%s] %s" % (fam, key))
        print("    判据：系数必须来自 FFmpeg 实测（行尾 `# I=… TP=… → …`），")
        print("          ⛔ 手写一条 1.0000 能骗过「有表项」，但会让该曲响度不齐且无人可查。")
        print("    修法：python tools/gen_audio_levels.py --measure <最新报告> --apply")

    if stale:
        print("FAIL 有 %d 个暂存删除的音频在系数表里还留着（表过期）：" % len(stale))
        for key in stale[:20]:
            print("    %s" % key)
        print("    修法：python tools/gen_audio_levels.py --measure <最新报告> --apply")

    if table_unmeasured:
        print("FAIL 系数表里有 %d 条需覆盖族的条目**没有测量注释**（疑为手写/被删注释）："
              % len(table_unmeasured))
        for key, fam in table_unmeasured[:20]:
            print("    [%s] %s" % (fam, key))
        print("    判据：系数必须来自 FFmpeg 实测（行尾 `# I=… TP=… → …`）。手改一个数字")
        print("          （例如把 0.8710 改成 1.0000）能过资产门，但骗不过这一关。")
        print("    修法：python tools/gen_audio_levels.py --measure <最新报告> --apply")
        print("          ⛔ 别手工补注释——注释写的是**测量值**，编造的读数比缺注释更坏。")

    if missing or unmeasured or stale or table_unmeasured:
        print("")
        print("  说明：本门只判**本次暂存**的音频与系数表（判据 35gf：并行会话的在途资产不挡你的提交）。")
        print("  若确认是误报或本次只是删资产、表另提：git commit --no-verify（须在提交信息里说明原因）。")
        return 1

    print("PASS 暂存音频与系数表一致（%d 个需覆盖的族全部有表项、且都带测量注释%s）"
          % (len(touched), "；%d 条删除已同步" % len(stale) if stale else ""))
    if table_staged:
        n_cover = sum(1 for k in table if family_of(k) in MUST_COVER)
        print("PASS 系数表本体：%d 条需覆盖族条目全部带测量注释（表模式）" % n_cover)
    return 0


if __name__ == "__main__":
    sys.exit(main())
