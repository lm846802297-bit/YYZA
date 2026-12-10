# -*- coding: utf-8 -*-
"""触发词撞车审计（只读，带阳性对照）——判据 35lp 延伸。
抽取 7 份现役 SKILL.md 的 description 触发词，做三档比对：
  档1 逐字相同短语（归一化后）  档2 共享 >=5 字符串（非整短语）  档3 已显式声明边界的 skill
阳性对照：人工植入两条应命中的已知撞车（若已修则不应命中）＋ 一条已知不撞的对照。
"""
import io, os, re, itertools, sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK = os.path.join(ROOT, ".dsh", "skills")

def desc_of(path):
    t = io.open(path, "rb").read().decode("utf-8", "replace")
    m = re.search(r"^---\s*\n(.*?)\n---\s*\n", t, re.S | re.M)
    fm = m.group(1) if m else t[:2000]
    d = re.search(r"^description:\s*(.*?)(?=^[a-z_]+:\s|\Z)", fm, re.S | re.M)
    return re.sub(r"\s+", " ", d.group(1)).strip() if d else ""

def triggers(desc):
    """抽触发短语：中文引号段 / 英文引号段 / 「触发词：」簇（按 、／｜ 切）。
    ⚠️ 先切掉「⛔ 触发词边界」之后的部分——边界条款是**路由元文本**，它会**引用**邻接 skill
    的关键词来声明归属（如「⇒ 走 X」），把它算进来会**自造假撞车**（实测：加了边界条款后
    档1 反而多出 3 条假命中）。"""
    desc = desc.split('触发词边界')[0]
    out = []
    for m in re.finditer(r"[「\"'‘]([^」\"'’]{2,60})[」\"'’]", desc):
        out.append(m.group(1).strip())
    m = re.search(r"触发词[：:]\s*(.+)$", desc)
    if m:
        tail = m.group(1)
        for p in re.split(r"[、／/｜|]", tail):
            p = p.strip().rstrip("。；; ")
            if 1 < len(p) <= 40:
                out.append(p)
    return out

def norm(s):
    return re.sub(r"[\s（）()【】\[\]，,。.、／/｜|·\-—:]", "", s.lower())

skills = sorted(d for d in os.listdir(SK)
                if os.path.isfile(os.path.join(SK, d, "SKILL.md")))
data = {}
for s in skills:
    d = desc_of(os.path.join(SK, s, "SKILL.md"))
    data[s] = {"desc": d, "trig": triggers(d)}

print("=== 7 份 skill 触发短语数 ===")
for s in skills:
    print("  %-32s desc=%5d 字符  触发短语 %2d 个" % (s, len(data[s]["desc"]), len(data[s]["trig"])))

print()
print("=== 档1：归一化后「逐字相同」的触发短语（两两）===")
hits1 = 0
for a, b in itertools.combinations(skills, 2):
    A = {norm(x): x for x in data[a]["trig"]}
    B = {norm(x): x for x in data[b]["trig"]}
    dup = sorted(set(A) & set(B))
    if dup:
        hits1 += len(dup)
        print("  ⚠ %s  ∩  %s" % (a, b))
        for k in dup:
            print("       「%s」(norm=%s)" % (A[k], k))
print("  ⇒ 逐字撞车短语共 %d 条" % hits1)

print()
print("=== 档2：共享 >=5 字符串（非整短语、非同一 skill）===")
def grams(trigs, n):
    g = {}
    for t in trigs:
        z = norm(t)
        for i in range(len(z) - n + 1):
            g.setdefault(z[i:i+n], set()).add(t)
    return g
seen = set()
for n in (10, 8, 6):
    for a, b in itertools.combinations(skills, 2):
        ga, gb = grams(data[a]["trig"], n), grams(data[b]["trig"], n)
        for k in sorted(set(ga) & set(gb)):
            if any(k in s for s in seen):
                continue
            seen.add(k)
            print("  n=%d 「%s」  %s{%s}  ∩  %s{%s}" % (n, k, a, "/".join(sorted(ga[k]))[:40], b, "/".join(sorted(gb[k]))[:40]))
print("  ⇒ 共享片段（已按包含去重）%d 条" % len(seen))

print()
print("=== 档3：已显式声明触发词边界的 skill ===")
for s in skills:
    d = data[s]["desc"]
    if "触发词边界" in d or "⛔ 触发词" in d or "边界" in d:
        print("  ✅ %s" % s)
    else:
        print("  ⛔ %s（无边界声明）" % s)

print()
print("=== 阳性对照 ===")
def probe(desc, phrase):
    return norm(phrase) in norm(desc)
cases = [
    ("已知撞车·已被 game-bug-hunt 让出", "这个功能真的能触发吗", "reachability-audit", True),
    ("已知撞车·同词换序（应仍撞）", "验证体系为什么没发现", "reachability-audit", True),
    ("game-bug-hunt 已收窄（不应再含）", "这个功能真的能触发吗", "game-bug-hunt", False),
    ("已知不撞·toast 对照（两 skill 都不含）", "熔断器退避抖动补偿", "game-bug-hunt", False),
]
ok = True
for label, ph, sk, want in cases:
    got = probe(data[sk]["desc"], ph)
    flag = "✅" if got == want else "❌"
    ok = ok and got == want
    print("  %s %-38s 期望命中=%-5s 实测=%-5s" % (flag, label, want, got))
print("  ⇒ 阳性对照 %s" % ("全部符合 ✅" if ok else "有偏差 ⛔"))
