"""原创 BGM 目录完整性检查：目录条目 ↔ 磁盘文件 ↔ 音量表 ↔ 画廊解锁点。

Run: python tools/check_yyza_bgm_catalog.py
"""

import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass

ROOT = Path(__file__).resolve().parents[1]
if "--root" in sys.argv:
    ROOT = Path(sys.argv[sys.argv.index("--root") + 1]).resolve()
GAME = ROOT / "YYZA" / "game"
CATALOG = GAME / "systems" / "music_extra.rpy"
GALLERY = GAME / "systems" / "gallery.rpy"
LEVELS = GAME / "data" / "audio_levels.rpy"


def main():
    if not CATALOG.exists():
        print("ENV: 找不到 %s" % CATALOG, file=sys.stderr)
        return 3

    text = CATALOG.read_text(encoding="utf-8-sig")
    if GALLERY.exists():
        text += "\n" + GALLERY.read_text(encoding="utf-8-sig")
    ids = []
    for line in text.splitlines():
        m = re.match(r'\s*"(bgm_yyza_[a-z0-9_]+)"\s*:\s*\(', line)
        if m and m.group(1) not in ids:
            ids.append(m.group(1))

    if not ids:
        print("FAIL: 目录里没有解析到原创 BGM 条目", file=sys.stderr)
        return 1

    levels = LEVELS.read_text(encoding="utf-8-sig") if LEVELS.exists() else ""
    all_rpy = "\n".join(
        p.read_text(encoding="utf-8-sig", errors="replace")
        for p in GAME.rglob("*.rpy")
    )

    fails = []
    for bid in ids:
        rel = "YYZA/game/audio/bgm/%s.ogg" % bid
        if not (ROOT / rel).exists():
            fails.append("%s：磁盘缺文件 %s" % (bid, rel))
        if '"audio/bgm/%s.ogg"' % bid not in levels:
            fails.append("%s：audio_levels.rpy 缺表项" % bid)
        if not re.search(r'unlock_music\(\s*"%s"' % re.escape(bid), all_rpy):
            fails.append("%s：找不到 unlock_music 调用" % bid)

    if fails:
        print("FAIL %d/%d 条原创 BGM 目录不完整：" % (len(fails), len(ids)))
        for item in fails:
            print("  - " + item)
        return 1

    print("PASS %d/%d 条原创 BGM：文件、音量表、画廊解锁点均完整" % (len(ids), len(ids)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())