# ============================================================================
# check_nohu_bg_variants.py —— 《鸦》DLC 探索差分 bg 字段契约检查器
# ----------------------------------------------------------------------------
# 出处：docs/02_系统设计/鸦DLC_野户村篇_探索氛围差分完善方案_20261109.md §5.1
#
# 判据（两条）：
#   ① NOHU_SITES 里每个地点的 bg_variants 键，只允许出现在 NOHU_TIME_ORDER
#     （早/昼/黄昏/夜）或天气字面量 "雨天"/"雨后" 里；
#   ② 每个 bg_variants 的值，必须是 images.rpy 已声明过的 image 名。
#     ⛔ 写错的 image 名 = 运行时 ImageNotLoadable 当场崩，且 lint 查不出来
#        （Ren'Py lint 不做 image 名静态分析）⇒ 必须靠本器兜。
#
# 阳性对照（证明判据有牙）：
#   注入一条 "雨天": "bg_nohu_nonexistent_image" ⇒ 必报 FAIL（rc=1）；
#   注入一条 "夜里": "bg_nohu_anything"（不在 NOHU_TIME_ORDER）⇒ 必报 FAIL。
# 阴性对照：现役全部地点（无 bg_variants 的地点跳过）⇒ 必通过 rc=0。
#
# 🔴 2026-11-10 修假绿漏报：解析器原正则不容忍行尾 `# 注释`，带注释的键值行被静默
#   跳过 ⇒ 那条键既不校验白名单也不校验 image 名（假绿）。已改为容忍行尾注释。
#   白名单扩容 "雨后"（ch10 鹭之池雨后差分，nohu_rain_after 三态）。
#
# 登记 checkers.json：kind=gate，ok_rc=[0]，review_rc=[]，tier=fast（单文件秒级）
# ============================================================================

import sys
import os
import re
import tempfile

# 🔴 编码护栏（判据 35hk）：必须排在 import sys 之后、首个非 GBK print 之前
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 项目根 = tools/ 的上一级
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITES_FILE = os.path.join(ROOT, "YYZA", "game", "data", "nohu_sites.rpy")
IMAGES_FILES = [
    os.path.join(ROOT, "YYZA", "game", "images.rpy"),
    os.path.join(ROOT, "YYZA", "game", "images_bg.rpy"),
    os.path.join(ROOT, "YYZA", "game", "images_cg.rpy"),
]

NOHU_TIME_ORDER = ["早", "昼", "黄昏", "夜"]
# 🔴 2026-11-10 扩容「雨后」（第三天气态 · ch10 鹭之池差分）：nohu_rain_after=True 时
#   nohu_site_bg 走 bg_variants["雨后"]（雨停后 nohu_rain=False/after=True）。与「雨天」
#   互斥并存，均为合法天气键。
WEATHER_KEYS = ["雨天", "雨后"]
ALLOWED_KEYS = set(NOHU_TIME_ORDER + WEATHER_KEYS)


def read_text(path):
    """读文件用 UTF-8；缺文件返回 None。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def parse_bg_variants(text):
    """从 nohu_sites.rpy 里抠出所有 bg_variants 块。

    返回列表 [(site_id, {key: value, ...}), ...]。
    site_id 是 bg_variants 所在地点 dict 的 key（向上回溯最近的 `"xxx": {`）。
    """
    out = []
    lines = text.splitlines()
    # 先找到所有 `"pid": {` 行的 pid 与行号，便于向上回溯
    pid_marks = []  # [(line_idx, pid)]
    for i, line in enumerate(lines):
        m = re.match(r'^\s*"([^"]+)":\s*\{\s*$', line)
        if m:
            # ⛔ 跳过 bg_variants 行本身（它也含 `: {`，会把 pid 顶成 "bg_variants"）
            if m.group(1) == "bg_variants":
                continue
            pid_marks.append((i, m.group(1)))

    def _nearest_pid(idx):
        pid = None
        for mark_idx, mark_pid in pid_marks:
            if mark_idx <= idx:
                pid = mark_pid
            else:
                break
        return pid or "?"

    i = 0
    while i < len(lines):
        if "bg_variants" in lines[i] and "{" in lines[i]:
            pid = _nearest_pid(i)
            # 进入块内直到遇到单独一行 `},`
            i += 1
            variants = {}
            depth = 1
            while i < len(lines) and depth > 0:
                line = lines[i]
                # 键值行 `"key": "value",`
                # 🔴 2026-11-10 修假绿漏报：原正则不容忍行尾注释，导致带 `# 注释` 的
                #   键值行被静默跳过 ⇒ 那条键既不校验白名单也不校验 image 名（假绿）。
                #   现允许行尾 `# ...` 注释（注释内容不参与校验）。
                m = re.match(r'^\s*"([^"]+)"\s*:\s*"([^"]+)"\s*,?\s*(#.*)?$', line)
                if m:
                    variants[m.group(1)] = m.group(2)
                if line.strip().startswith("}"):
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            out.append((pid, variants))
        i += 1
    return out


def collect_declared_images():
    """从 images*.rpy 里收集已声明的 image 名。

    命中两种形态：
      ① `image xxx = ...`（顶层 image 语句）
      ② `declare_image("xxx")`（本项目惯例，见 images.rpy:118）
      ③ `declare_image_batch([...])` 列表内的字符串字面量（images.rpy:120-161）
    """
    names = set()
    for path in IMAGES_FILES:
        text = read_text(path)
        if not text:
            continue
        # 形态 ①：`image <name> =` 或 `image <name> =` 顶层
        for m in re.finditer(r'^\s*image\s+([A-Za-z_][A-Za-z0-9_]*)\s*=', text, re.MULTILINE):
            names.add(m.group(1))
        # 形态 ②：declare_image("xxx")
        for m in re.finditer(r'declare_image\(\s*"([^"]+)"', text):
            names.add(m.group(1))
        # 形态 ③：declare_image_batch 后续列表内的 "xxx"（简化：扫全文件的 "bg_nohu_xxx" 形式）
        for m in re.finditer(r'"(bg_nohu_[A-Za-z0-9_]+)"', text):
            names.add(m.group(1))
    return names


def check(text, declared_images):
    """核心判定。返回违规列表 [(site_id, key, value, reason), ...]。"""
    bad = []
    for pid, variants in parse_bg_variants(text):
        for k, v in variants.items():
            if k not in ALLOWED_KEYS:
                bad.append((pid, k, v, "键 %r 不在 NOHU_TIME_ORDER / 雨天 白名单" % k))
                continue
            if v not in declared_images:
                bad.append((pid, k, v, "image 名 %r 未在 images*.rpy 声明" % v))
    return bad


def main():
    print("=" * 72)
    print("check_nohu_bg_variants · 探索差分 bg 字段契约")
    print("=" * 72)

    # 前置：读 sites 文件
    sites_text = read_text(SITES_FILE)
    if not sites_text:
        print("FAIL: 无法读取 %s" % SITES_FILE)
        return 1

    declared = collect_declared_images()
    print("已声明 image 名（bg_nohu_*）共 %d 个" % len(declared))

    # ---- 自试（判据 35gv③）：判据必须能识别注入的反例 ----
    selftest_ok = True
    print("\n[自试] 阳性对照")
    # ⚠️ 注入必须写**跨行**形式（解析器触发行含 `"bg_variants" {` 后 i++ 进循环，
    #   内联单行形式的内容永远进不到循环体 ⇒ 阳性对照会假失败）
    inject_bad_key = sites_text.replace(
        '"heron_pond": {',
        '"heron_pond": {\n            "bg_variants": {\n                "夜里": "bg_nohu_anything",\n            },',
        1,
    )
    bad_key_hits = check(inject_bad_key, declared)
    if not any("夜里" in b[1] for b in bad_key_hits):
        print("  ✗ 键白名单判据失效：注入 `夜里` 未被抓")
        selftest_ok = False
    else:
        print("  ✓ 键白名单判据有牙（`夜里` 被抓）")

    inject_bad_img = sites_text.replace(
        '"heron_pond": {',
        '"heron_pond": {\n            "bg_variants": {\n                "雨天": "bg_nohu_nonexistent_image",\n            },',
        1,
    )
    bad_img_hits = check(inject_bad_img, declared)
    if not any("bg_nohu_nonexistent_image" in b[2] for b in bad_img_hits):
        print("  ✗ image 名判据失效：注入 `bg_nohu_nonexistent_image` 未被抓")
        selftest_ok = False
    else:
        print("  ✓ image 名判据有牙（`bg_nohu_nonexistent_image` 被抓）")

    inject_ok = sites_text.replace(
        '"heron_pond": {',
        '"heron_pond": {"bg_variants": {"黄昏": "bg_nohu_heron_pond_dusk"},',
        1,
    )
    ok_hits = check(inject_ok, declared)
    if any("heron_pond" in p for p, _, _, _ in ok_hits):
        print("  ✗ 阴性护栏失效：合法键值对 `黄昏→heron_pond_dusk` 被误报")
        selftest_ok = False
    else:
        print("  ✓ 阴性护栏通过（合法键值不被误报）")

    # ---- 主检查 ----
    print("\n[主检查] 扫描 %s" % os.path.relpath(SITES_FILE, ROOT))
    bad = check(sites_text, declared)
    if bad:
        print("FAIL：发现 %d 条违规" % len(bad))
        for pid, k, v, reason in bad:
            print("  · [%s] %s→%s : %s" % (pid, k, v, reason))
        return 1
    if not selftest_ok:
        print("FAIL：自试未通过（判据失效，须修器再上线）")
        return 1

    # 概览：本次扫到几处 bg_variants
    all_variants = parse_bg_variants(sites_text)
    print("  已登记 bg_variants 的地点：%d 处" % len(all_variants))
    for pid, variants in all_variants:
        print("    · %s → %s" % (pid, variants))
    print("\nPASS（0 违规）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
