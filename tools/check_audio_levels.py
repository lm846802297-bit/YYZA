# -*- coding: utf-8 -*-
"""音量系数表覆盖门禁：磁盘上每个 BGM/环境音/SFX 音频都必须在 audio_levels.rpy 里有表项。

为什么要有这条门禁：系数表是**自动生成的快照**。新加一个 bgm_xxx.mp3 而忘了重跑生成器，
播放时就按 1.0（原音量）走 ⇒ 该曲会明显比同族其他曲忽大忽小，而这种「听感不齐」
没有任何现成检查器抓得到（不是语法错、不是缺文件、不是布局问题）。

判据：
  · rc=0 PASS   磁盘 bgm/环境音/SFX ↔ 表项 一一对应（外加 voice 峰值守卫条目全部有效）
  · rc=1 FAIL   有音频没表项（新资产没重跑 tools/gen_audio_levels.py）
                或表里有指向已删文件的过期项（voice 过期同样算）
  · rc=3 ENV    表文件不存在（先跑生成器）

⚠️ voice 例外（2026-10-25 起）：voice 不是「响度归一」而是**峰值守卫**——577 条台词本就整齐
（中位 -18.0、极差 7.9dB），表里只登记**真峰值 >-1 dBTP、需要压**的那 120 条。
⇒ ⛔ 不要求 voice 全覆盖（否则每天都红）；✅ 要求「表里登记了的 voice 都必须真实存在」。

用法：
  python tools/check_audio_levels.py
  python tools/check_audio_levels.py --root <项目根>      # 供阳性对照用
"""
import argparse
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    import gen_audio_levels as GAL
except Exception as exc:                                    # pragma: no cover
    print("ENV 无法导入 gen_audio_levels.py：%s" % exc)
    sys.exit(3)

EXTS = (".ogg", ".mp3", ".wav", ".flac")


def disk_paths(game_dir):
    """磁盘上实际存在的 bgm/sfx 音频 → 播放路径集合（与生成器同口径）。"""
    found = set()
    for sub in ("bgm", "sfx"):
        d = os.path.join(game_dir, "audio", sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if os.path.splitext(fn)[1].lower() in EXTS:
                found.add("audio/%s/%s" % (sub, fn))
    return found


def main():
    ap = argparse.ArgumentParser(description="音量系数表覆盖门禁")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="项目根目录")
    args = ap.parse_args()

    game = os.path.join(args.root, "YYZA", "game")
    table_file = os.path.join(game, "data", "audio_levels.rpy")

    if not os.path.exists(table_file):
        print("ENV 系数表不存在：%s" % table_file)
        print("    先跑：python tools/gen_audio_levels.py --apply")
        return 3

    keys = GAL.parse_table(table_file)
    if not keys:
        print("FAIL 系数表解析为空（文件存在但读不到任何 \"audio/...\" 键）：%s" % table_file)
        return 1

    disk = disk_paths(game)
    missing = sorted(disk - keys)
    # 过期项按**真实文件是否存在**判（⛔ 不用 keys - disk：voice 不在 disk_paths 口径里，
    # 那样会把 120 条合法的 voice 守卫全误报成「过期」）
    stale = sorted(
        k for k in keys
        if not os.path.exists(os.path.join(game, k.replace("/", os.sep))))
    guard = sorted(k for k in keys if GAL.family(k) == "voice")

    print("系数表：%s（%d 条，其中 voice 峰值守卫 %d 条）"
          % (os.path.relpath(table_file, args.root), len(keys), len(guard)))
    print("磁盘音频：%d 个（bgm/环境音/SFX，须全覆盖；voice 按守卫口径不要求覆盖）" % len(disk))

    if missing:
        print("FAIL 有 %d 个音频没有系数表项 ⇒ 播放时按原音量 1.0，同族响度会不齐：" % len(missing))
        for k in missing[:20]:
            print("    %s" % k)
        if len(missing) > 20:
            print("    ……共 %d 个" % len(missing))
        print("    修法：python tools/gen_audio_levels.py --apply（重跑生成器）")
    if stale:
        print("FAIL 表里有 %d 条指向已不存在的文件（系数表过期）：" % len(stale))
        for k in stale[:20]:
            print("    %s" % k)
        if len(stale) > 20:
            print("    ……共 %d 个" % len(stale))
        print("    修法：python tools/gen_audio_levels.py --apply（重跑生成器）")
    if missing or stale:
        return 1

    print("PASS 覆盖完整（磁盘 %d 个 ↔ 表 %d 条 一一对应；voice 峰值守卫 %d 条全部有效）"
          % (len(disk), len(keys), len(guard)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
