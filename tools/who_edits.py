# -*- coding: utf-8 -*-
"""who_edits.py —— 「谁在改什么」查询器（配合 `.workbuddy/locks/` 改动声明）

规范出处：`docs/00_看板与总览/多agent协作规范.md` **第七节**。

用法
----
    python tools/who_edits.py                    # 列出当前所有改动声明
    python tools/who_edits.py <文件1> [文件2…]    # 我要改这些 ⇒ 有没有人正在动

退出码
------
    0 = 无声明，或有声明但**无冲突**
    1 = **有冲突**（我要改的文件已被别人声明）   ← 可用于脚本判断
    2 = locks 目录不存在（机制尚未启用，非错误）
    4 = **列表模式专用**：有「已收工但超期未清理」的声明（⛔ 需人清理，见 EXPIRED_DAYS）

设计要点
--------
⛔ **它不是锁**：不阻塞任何人，只做**可见性**。声明是"我在这里"，不是"你别进来"。
🔴 防假绿（判据 7d／35dr）：locks 目录存在但解析不出任何声明 ⇒ 明确打印「未解析到」并 rc=2，
   ⛔ 绝不假报「没人占用」（否则比没有这个工具更危险——会让人放心地去撞车）。
"""
import io
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCKS = os.path.join(ROOT, ".workbuddy", "locks")
SKIP = ("README.md", "_TEMPLATE.md")

RANGE_RE = re.compile(r"^\s*[-*]?\s*范围\s*[:：]\s*(.+)$", re.M)
START_RE = re.compile(r"^\s*[-*]?\s*开始\s*[:：]\s*(.+)$", re.M)

# 🔴 2026-10-29 补：「已收工」识别（本轮实测的真缺陷）
#   案发：`.workbuddy/locks/b3c1c2-scenesem.md` 的「状态」行写着
#         「**本轮已收工（2026-10-29 11:10）**，本文件因对话引用保护无法删除」，
#         而本器仍把它算作「正在改」⇒ `who_edits.py tools/checkers.json` 报
#         「🔴 冲突 1 处」rc=1 —— **误报**，且该锁无法自行删除（对话引用保护）
#         ⇒ 只要不修，所有人查这两个文件都会被永久假冲突挡住。
#   判据：声明正文里出现「收工／已完成／done」且**不是**「未收工」「尚未收工」这类否定 ⇒ 视为已收工。
#   ⚠️ 已收工 ≠ 删掉：仍要在列表里**显性列出**（⛔ 不静默隐藏），只是不参与冲突判定。
#   🔴 2026-10-29 修（我第一版引入的**假绿** bug）：⛔ 不能全文搜「收工」——
#      `_TEMPLATE.md` 末行是「⛔ 收工请删除本文件」，**每个按模板建的锁都带这句**
#      ⇒ 全文搜索会把所有声明判成「已收工」⇒ 冲突检查恒报「无冲突」＝假绿
#      （方向是「该报的冲突没报」，比原来的误报更危险）。实测：模板未填也被判 True。
#      **修法＝只认 `状态：` 字段**（模板无此字段 ⇒ 天然判 False）。
STATUS_RE = re.compile(r"^[ \t]*[-*]?[ \t]*状态[ \t]*[:：][ \t]*(.+)$", re.M)
DONE_RE = re.compile(r"(?:本轮|已经|已)?\s*(?:收工|已完成|已结束)|\bdone\b", re.I)
DONE_NO = re.compile(r"(?:未|尚未|还没|没有)\s*收工", re.I)


def is_done(body):
    """声明是否已自述收工。

    🔴 只读 `状态：` 字段（⛔ 不全文搜——模板的「收工请删除本文件」会造成全员假绿）。
    ⛔ 无 `状态` 字段 ⇒ 判「未收工」（保守：宁可多提醒，不误判为已收工）。
    """
    if not body:
        return False
    m = STATUS_RE.search(body)
    if not m:
        return False
    # 🔴 2026-10-29 修（假绿）：⛔ 不能拿「状态：」整行剩余去模糊匹配——
    #   模板里那句「收工时改成『已收工…』」的说明会让**每份新声明**都被判已收工
    #   ⇒ 冲突检查恒报「无冲突」。改为只认**值里的首个词**。
    raw = m.group(1).strip()
    raw = re.split(r"[\s（(（\[【<←—-]", raw)[0] if raw else ""   # 取首词
    raw = DONE_NO.sub("", raw)
    return DONE_RE.search(raw) is not None


# 🔴 2026-10-29 新增：「已收工但长期不删」的过期检测
#   为什么需要：收工识别只解决"假冲突"，不解决"不消失"。
#   实测 b3c1c2-scenesem.md 收工后 mtime 已 10.7 小时仍躺在目录里。
#   ⛔ 本工具**不自动删**（声明是人的意图记录）；只提醒 + 计入退出码，由人清。
EXPIRED_DAYS = float(os.environ.get("YYZA_LOCK_EXPIRED_DAYS", "1"))


def lock_age_days(fn):
    """声明文件的年龄（天）。读不到 mtime ⇒ None。"""
    try:
        st = os.stat(os.path.join(LOCKS, fn))
    except Exception:
        return None
    import time as _t
    return (_t.time() - st.st_mtime) / 86400.0


def norm(p):
    """路径规范化：去 ./ 前缀、统一分隔符。"""
    p = (p or "").strip().strip("`").strip()
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.rstrip("/")


def overlaps(a, b):
    """两条路径是否互相覆盖（相等，或一方是另一方的目录前缀）。"""
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    if a == b:
        return True
    return a.startswith(b + "/") or b.startswith(a + "/")


def parse_files(body):
    """从声明正文提取『范围』里的文件列表。"""
    out = []
    for m in RANGE_RE.finditer(body):
        for part in re.split(r"[｜|,，;；\s]+", m.group(1)):
            p = norm(part)
            if p and p not in ("-", "（无）", "无"):
                out.append(p)
    return out


def load():
    """返回 [(会话名, 开始时间串, [文件…], 是否已收工)]"""
    items = []
    for fn in sorted(os.listdir(LOCKS)):
        # ⛔ 只排除具体的说明/模板文件，⛔ 不能用 startswith("_")——
        #    那会连「会话名以 _ 开头」的声明一起跳过（实测 _testA.md 被静默忽略）
        if not fn.endswith(".md") or fn in SKIP:
            continue
        try:
            body = io.open(os.path.join(LOCKS, fn), encoding="utf-8",
                           errors="replace").read()
        except Exception:
            continue
        st = START_RE.search(body)
        items.append((fn[:-3], st.group(1).strip() if st else "（未写开始时间）",
                      parse_files(body), is_done(body)))
    return items


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]

    if not os.path.isdir(LOCKS):
        print("[who_edits] ℹ️  尚未启用改动声明机制（无 .workbuddy/locks/）")
        print("             ⇒ 见 docs/00_看板与总览/多agent协作规范.md 第七节")
        return 2

    items = load()
    if not items:
        # 🔴 防假绿：目录在却一条都没解析出来 ⇒ 明确说「未解析到」，⛔ 不说「没人占用」
        print("[who_edits] ⚠️  locks/ 存在但未解析到任何改动声明（格式不对？）")
        print("             ⇒ 声明须含一行「- 范围：<路径｜路径>」，参考 _TEMPLATE.md")
        return 2

    print("=" * 78)
    print("当前改动声明（%d 个会话）" % len(items))
    print("=" * 78)
    for name, start, files, done in items:
        _tag = "  ⏹ 已收工（⛔ 不参与冲突判定；建议删声明）" if done else ""
        print("  · %s（开始 %s）%s" % (name, start, _tag))
        for f in files:
            print("      %s" % f)
        if not files:
            print("      ⚠️ 未解析到「范围」（请按 _TEMPLATE.md 补一行）")

    if not args:
        # 🔴 2026-10-29：已收工的声明若长期不删 ⇒ 显式列出（⛔ 不自动删）
        _expired, _pending = [], []
        for name, start, _files, done in items:
            if not done:
                continue
            age = lock_age_days(name + ".md")
            if age is None:
                continue
            if age > EXPIRED_DAYS:
                _expired.append((name, age))
            else:
                _pending.append((name, age, EXPIRED_DAYS - age))

        if _pending:
            print()
            print("🟡 已收工、尚未到期（≤%.0f 天，⛔ 不拦）：" % EXPIRED_DAYS)
            for name, age, left in _pending:
                print("      %s（已收工 %.1f 天，剩 %.1f 天）" % (name, age, left))

        if _expired:
            print()
            print("🔴 已收工但**超过 %g 天未清理**的声明 %d 份：" % (EXPIRED_DAYS, len(_expired)))
            for name, age in _expired:
                print("      %s（%.1f 天）" % (name, age))
            print("      ⇒ 清理：rm .workbuddy/locks/%s.md（⛔ 本工具不代删）" %
                  _expired[0][0])
            print("      ⇒ 若确需保留（如需长期说明某文件归谁），请把声明改成**未收工**或")
            print("         在「状态」里写明长期保留理由，否则它会一直计龄。")
            print()
            print("ℹ️  传文件路径可检查冲突：python tools/who_edits.py <文件1> [文件2…]")
            return 4

        print()
        print("ℹ️  传文件路径可检查冲突：python tools/who_edits.py <文件1> [文件2…]")
        return 0

    print()
    print("=" * 78)
    print("冲突检查：我要改 %d 个文件" % len(args))
    print("=" * 78)
    hit = []
    skipped_done = []
    for want in args:
        for name, _st, files, done in items:
            for f in files:
                if overlaps(want, f):
                    if done:
                        # 🔴 已收工的声明⛔ 不参与冲突判定（否则永久假冲突，参见文件头注释）
                        skipped_done.append((want, name, f))
                    else:
                        hit.append((want, name, f))
                    break
    if skipped_done:
        print("  ℹ️  已跳过 %d 处「已收工」声明（⛔ 不计冲突）：" % len(skipped_done))
        for want, name, f in skipped_done:
            print("      %s  ← 「%s」自述已收工（建议删其声明文件）" % (want, name))
        print()
    if not hit:
        print("  ✅ 无冲突 —— 这些文件当前无人声明（仍建议改前复核 mtime）")
        return 0
    print("  🔴 冲突 %d 处（对方已声明正在改）：" % len(hit))
    for want, name, f in hit:
        print("      %s  ← 已被「%s」声明（%s）" % (want, name, f))
    print()
    print("  ⚠️ 声明不是锁：不阻止你改，只是提醒。真要改 ⇒ 1:1 行替换 ＋ 改后复验。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
