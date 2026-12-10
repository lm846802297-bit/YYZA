#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_clue_title_drift.py —— 「线索编号对、名称内容错」静态检查（判据 36ae）

🔴 为什么有它（2026-10-30 实录）：
    复核 `data/clue_visibility.rpy` 时发现，它 9 条**全部**与主库冲突：
        H01 写「蜡烛突然自己熄灭」，主库是「伊都的无头尸」
        R01 写「密室手法 = 丝线锁门」，主库是「藏尸于尸」
        …
    文件头只写了「编号与主库对不上」，后来者很容易以为"改改编号就行"，
    实际是**整张表的内容都是别的东西**。这类「编号对、内容错」最危险：
    编号让人以为权威、内容全是假的。

━━ 判据 ━━
  主库 = `data/clues.rpy` 的 `CLUES_H/R/U` 的 `title` 字段（唯一权威语义）。
  扫 `data/` 与 `systems/` 里所有 `"Hxx": { ... "name": "..." }` 形态，逐条比对。

  ⚠️ 三档判定（否则全是假阳性——实测 15 处命中里 6 处是合理的）：
    ✅ 一致      ：name == title
    ✅ 简称      ：name 是 title 的子串，或 title 含 name
                   （卡片显示名更短是常态，如 H16「断头台」vs「断头台无痕」）
    ✅ 文本对应  ：name ≠ title 但同一条目的 `front_text` 与主库 `text` 有实质重叠
                   （如 H18「门上的小孔」vs「门扉上的小孔」，front_text 逐字对应）
                   ⇒ 显示名口语化不算漂移
    🔴 冲突      ：以上都不成立

  另加一条硬判据：**同一编号在同一文件里被赋两个不同 name** ⇒ 必冲突。

━━ 「已封版」档（2026-11-01 补 · 判据 36al）━━
  🔴 为什么补：原器第 239 行印着修法①「若该文件已退役 ⇒ 文件头补「已封版」并列出对照表」，
  **但器里根本没有封版分支**。`data/clue_visibility.rpy` 2026-10-02 就写了「已封版」、
  2026-10-30 又补了 9 行逐条对照表、全仓零引用 —— 按器自己的指示做完了全部动作，
  rc 仍恒为 1。**器给了一条自己做不到的修法 ⇒ 永远清不掉的假红。** 本档把修法① 变成真的。

  ⚠️ 但「已封版」是**豁免**，只加档不加对账＝绕红灯后门（36al）⇒ 四条牙缺一不放行：
    牙① 标记在场：「已封版」必须出现在**文件头注释块**（首条非注释行之前），
         ⛔ 文件末尾随便一行注释不算。
    牙② 逐条对账：每个冲突编号的对照表行里，必须**含它在主库的 title 原文**。
         只写编号、「🔴 冲突」四字都不算 —— 那只是「我承认错了」，没证明对的是哪一条。
         主库 title 日后被改 ⇒ 对照表自动过期 ⇒ 该条**重新变红**（豁免不会烂在原地）。
    牙③ 零引用：文件里 `define`/`default` 的符号，在整个 `YYZA/game` 的其它 `.rpy`
         的**非注释行**中零命中。一旦被复活引用 ⇒ 封版失效，全条红。
    牙④ 读数可见：放行时必须打「对照表 N/N ｜ 引用 0」，让读数能被推翻。

  ⇒ 三态：`none`（没有标记，照旧全红）｜`ok`（四牙全过，转 ℹ）｜
     `referenced`（有标记但被引用，全红并点名引用点）。

━━ 自证 ━━
  `--selftest`：6 夹具（一致性 3 例 + 冲突 1 例 + 同号两名 1 例 + 无主库号 1 例）。
  封版档的牙由 `ctrl_check_clue_title_drift.py` 覆盖（D1 全过／D2 对照表缺行／
  D3 无标记／D4 被引用／D5 对照表过期）。

退出码：0＝无冲突（含封版档放行）｜1＝有冲突｜2＝扫描面不成立

⛔ 射程：只扫 data/ 与 systems/ 的 `"Hxx": {..."name"...}` 形态；
   `CLUES_*` 本身（主库）不参与比对。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
MAIN = os.path.join(GAME, "data", "clues.rpy")
SCAN_DIRS = ["data", "systems"]

ID_RE = re.compile(r'"([RHU]\d{1,3})"')
# "Hxx": { ... "name": "..." ... }  —— 允许中间有其他键
BLOCK_RE = re.compile(
    r'"([RHU]\d{1,3})"\s*:\s*\{([^{}]*)\}', re.S)
NAME_RE = re.compile(r'"name"\s*:\s*"([^"]*)"')
FRONT_RE = re.compile(r'"(?:front_text|text)"\s*:\s*"([^"]*)"')

# ══ 封版档（判据 36al）══════════════════════════════════════════════════════
SEAL_MARKER = "已封版"
# 对照表行形态：`#   H01  │ 蜡烛突然自己熄灭 │ 伊都的无头尸 │ 🔴 冲突`
# ⚠️ 只认「编号 + 竖线/制表符/空白 + 其它内容」，⛔ 不认正文里偶然出现的编号
TABLE_RE = re.compile(r"^\s*#\s*([RHU]\d{1,3})(?:\s*[│|\t]|\s{2,})")
# 文件名里定义的可被外部消费的符号
DEFINE_RE = re.compile(r"^\s*(?:define|default)\s+([A-Za-z_]\w*)\s*=", re.M)


def load_main(path):
    """{cid: {'title':…, 'text':…}}

    ⚠️ 原用跨行正则 `"Hxx": dict\\((.*?)\\),?\\s*$`（re.M|re.S）只匹配到 **158/192** 条
    —— 漏的 34 条里若有冲突就会静默漏判。改为**行内**取 title/text：
    主库每条都是单行 `"H01": dict(title="…", text="…", …)`，
    行内正则实测 192/192 全中。
    """
    if not os.path.exists(path):
        return None
    t = open(path, encoding="utf-8", errors="replace").read()
    out = {}
    for m in re.finditer(r'"([RHU]\d{1,3})"\s*:\s*dict\(([^\n]*)\)', t):
        cid, body = m.group(1), m.group(2)
        ti = re.search(r'title="([^"]*)"', body)
        tx = re.search(r'text="([^"]*)"', body)
        if ti:
            out[cid] = {"title": ti.group(1),
                        "text": tx.group(1) if tx else ""}
    return out


def _norm(s):
    return re.sub(r"[\s，。、；：！？「」（）()]", "", s or "")


def _text_overlap(a, b):
    """两个描述是否有实质重叠（任一方是另一方子串，或共同 4 字片段足够多）。"""
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    # 共同 4-gram 数
    ga = {a[i:i + 4] for i in range(max(1, len(a) - 3))}
    gb = {b[i:i + 4] for i in range(max(1, len(b) - 3))}
    inter = len(ga & gb)
    # ⚠️ 原门槛 `inter >= min(...)//3` 太严：实测「门扉上部有一个赤豆大小的孔，贯穿门板」
    #    vs「门扉上部有赤豆大的贯穿小孔」只有 **2 个**共同 4-gram，被漏判成冲突。
    #    中文 4 字已很有辨识度 ⇒ 只要 ≥2 个共同 4-gram 就算实质重叠。
    return inter >= 2


def classify(cid, name, main, front_text=None):
    """返回 (状态, 说明)；状态 ∈ ok / alias / text / conflict / unknown。"""
    e = main.get(cid)
    if not e:
        return "unknown", "主库无此号"
    title = e.get("title", "")
    if not title:
        return "unknown", "主库无 title"
    if name == title:
        return "ok", ""
    if name and (name in title or title in name):
        return "alias", "简称（含于主库名）"
    if front_text and _text_overlap(front_text, e.get("text", "")):
        return "text", "front_text 与主库 text 对应（显示名口语化）"
    return "conflict", "主库为「%s」" % title


# ── 封版档：三个零件 ────────────────────────────────────────────────────────
def header_block(text):
    """文件头注释块＝首行起、到**第一条非空非注释行**为止的所有注释行。

    ⚠️ 必须限定在头部：若全文任一处注释出现「已封版」也算，则文件末尾随手补一行注释
    就能豁免整张表 ⇒ 后门。
    """
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            out.append(ln)
            continue
        break
    return "\n".join(out)


def seal_symbols(text):
    """文件里 define/default 的符号名（可能被别处消费的东西）。"""
    return sorted(set(DEFINE_RE.findall(text)))


def seal_refs(syms, self_path, gamedir):
    """[(sym, relpath, lineno)] —— 别处**非注释行**引用这些符号的位置。

    ⛔ 注释行不计：注释不是消费者。⛔ `.bak` 不计：备份不是运行时。
    """
    hits = []
    if not syms:
        return hits
    pat = re.compile(r"\b(%s)\b" % "|".join(re.escape(s) for s in syms))
    self_abs = os.path.abspath(self_path)
    for dirpath, dirnames, filenames in os.walk(gamedir):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "__pycache__"))
        for fn in sorted(filenames):
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            p = os.path.join(dirpath, fn)
            if os.path.abspath(p) == self_abs:
                continue
            try:
                fh = open(p, encoding="utf-8", errors="replace")
            except OSError:
                continue
            with fh:
                for i, ln in enumerate(fh, 1):
                    if ln.lstrip().startswith("#"):
                        continue
                    m = pat.search(ln)
                    if m:
                        hits.append((m.group(1),
                                     os.path.relpath(p, gamedir).replace("\\", "/"),
                                     i))
                        break
    return hits


def eval_seal(path, text, main, cids):
    """判「已封版」豁免是否成立（四牙）。

    返回 (state, info)：
      state ∈ none / ok / referenced
      info = {'table': {cid: 对照表行}, 'miss': {cid: 理由}, 'refs': [...]}
    """
    info = {"table": {}, "miss": {}, "refs": []}
    if SEAL_MARKER not in header_block(text):
        return "none", info

    for ln in header_block(text).splitlines():
        m = TABLE_RE.match(ln)
        if m:
            info["table"].setdefault(m.group(1), ln)

    for cid in cids:
        title = (main.get(cid) or {}).get("title", "")
        line = info["table"].get(cid)
        if line is None:
            info["miss"][cid] = "封版对照表缺此行（牙②）"
        elif not title:
            info["miss"][cid] = "主库无 title，无法对账（牙②）"
        elif title not in line:
            info["miss"][cid] = ("封版对照表已过期：主库现为「%s」，表里没有（牙②）"
                                 % title)

    info["refs"] = seal_refs(seal_symbols(text), path, GAME)
    return ("referenced" if info["refs"] else "ok"), info


def scan(gamedir, main):
    """返回 (conflicts, stats, sealed)。

    sealed = [(relpath, 放行条数, 该文件冲突总数, 引用数)]
    """
    conflicts = []
    stats = {"ok": 0, "alias": 0, "text": 0, "unknown": 0}
    sealed = []
    per_file = []
    for d in SCAN_DIRS:
        base = os.path.join(gamedir, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if not f.endswith(".rpy"):
                continue
            p = os.path.join(base, f)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            seen = {}
            items = []
            for m in BLOCK_RE.finditer(t):
                cid, body = m.group(1), m.group(2)
                nm = NAME_RE.search(body)
                if not nm:
                    continue
                name = nm.group(1)
                # 同号两名 ⇒ 直接冲突
                if cid in seen and seen[cid] != name:
                    items.append((cid, name,
                                  "同文件内同号两名：%s / %s" % (seen[cid], name)))
                    continue
                seen[cid] = name
                ft = FRONT_RE.search(body)
                st, why = classify(cid, name, main, ft.group(1) if ft else None)
                if st == "conflict":
                    items.append((cid, name, why))
                else:
                    stats[st] = stats.get(st, 0) + 1
            if items:
                per_file.append((os.path.join(d, f), p, t, items))

    for rel, abspath, text, items in per_file:
        cids = sorted({c for c, _, _ in items})
        state, info = eval_seal(abspath, text, main, cids)
        if state == "none":
            for cid, name, why in items:
                conflicts.append((rel, cid, name, why))
            continue
        if state == "referenced":
            sym, where, ln = info["refs"][0]
            more = "" if len(info["refs"]) == 1 else " 等 %d 处" % len(info["refs"])
            tag = "封版失效（牙③）：符号 %s 仍被 %s:%d 使用%s" % (sym, where, ln, more)
            for cid, name, why in items:
                conflicts.append((rel, cid, name, why + "｜" + tag))
            continue
        # state == ok：只放行「对照表对得上」的那些，缺的照旧红
        passed = 0
        for cid, name, why in items:
            if cid in info["miss"]:
                conflicts.append((rel, cid, name, info["miss"][cid]))
            else:
                passed += 1
        if passed:
            sealed.append((rel, passed, len(cids), len(info["refs"])))
    return conflicts, stats, sealed


def selftest():
    main = {
        "H01": {"title": "伊都的无头尸", "text": "伊都：无头、双脚自踝切断。"},
        "H16": {"title": "断头台无痕", "text": "断头台无使用痕迹。"},
        "H18": {"title": "门扉上的小孔", "text": "门扉上部有赤豆大的贯穿小孔。"},
    }
    ok = True

    def chk(label, cid, name, ft, want):
        st, why = classify(cid, name, main, ft)
        good = (st == want)
        print("  %-44s %-9s %s" % (label, st, "✅" if good else "🔴 期望 " + want))
        return good

    print("分类判据：")
    ok &= chk("完全一致", "H01", "伊都的无头尸", None, "ok")
    ok &= chk("简称（含于主库名）", "H16", "断头台", None, "alias")
    ok &= chk("front_text 对应（口语化显示名）", "H18", "门上的小孔",
              "门扉上部有一个赤豆大小的孔，贯穿门板。", "text")
    ok &= chk("真冲突（主库是别的东西）", "H01", "蜡烛突然自己熄灭", None, "conflict")
    ok &= chk("主库无此号", "R99", "随便什么", None, "unknown")

    # 同号两名
    g = os.path.join(ROOT, "_selftest_vis_tmp")
    print()
    print("同号两名检测：")
    dd = os.path.join(g, "data")
    try:
        # ⚠️ scan() 会在 g 下拼 data/ 与 systems/ 子目录再扫；
        #   测试文件必须放进子目录，⛔ 不能直接丢在 g 根（本器 selftest 第一版就栽在这）。
        os.makedirs(dd, exist_ok=True)
        Q = chr(34)
        line1 = Q + "H16" + Q + ": {" + Q + "name" + Q + ": " + Q + "断头台" + Q + "}" + chr(10)
        line2 = Q + "H16" + Q + ": {" + Q + "name" + Q + ": " + Q + "铡刀" + Q + "}" + chr(10)
        with open(os.path.join(dd, "x.rpy"), "w", encoding="utf-8") as f:
            f.write(line1 + line2)
        c, _, sd = scan(g, main)
        good = any("同号两名" in x[3] for x in c)
        print("  %-44s %-9s %s" % ("同文件同号两名 ⇒ 冲突", "conflict",
                                  "✅" if good else "🔴"))
        ok &= good
        good2 = (sd == [])
        print("  %-44s %-9s %s" % ("无「已封版」头 ⇒ 不得进封版档", "none",
                                  "✅" if good2 else "🔴 被误放行"))
        ok &= good2
    finally:
        try:
            os.remove(os.path.join(dd, "x.rpy"))
            os.rmdir(dd)
            os.rmdir(g)
        except OSError:
            pass

    print("SELFTEST: %s" % ("PASS 7/7" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0
    if "--selftest" in sys.argv:
        return selftest()
    if not os.path.isdir(GAME):
        print("扫描面不成立：%s 不存在" % GAME)
        return 2
    m = load_main(MAIN)
    if not m:
        print("扫描面不成立：主库 %s 读不到 title" % MAIN)
        return 2

    conflicts, stats, sealed = scan(GAME, m)
    print("=" * 84)
    print("线索「编号对、名称内容错」检查（判据 36ae）｜主库 %d 条" % len(m))
    print("=" * 84)
    print("分档：一致 %d ｜ 简称 %d ｜ 文本对应 %d ｜ 主库无此号 %d"
          % (stats["ok"], stats["alias"], stats["text"], stats["unknown"]))
    print("（简称与文本对应都**不算**漂移：卡片显示名比主库标题短是常态）")
    print()
    if sealed:
        print("ℹ 「已封版」档放行 %d 个文件（%d 条冲突）—— 四牙全过才放行："
              % (len(sealed), sum(s[1] for s in sealed)))
        print("   ① 头部有标记 ② 对照表逐条含主库 title ③ 符号零引用 ④ 读数可见")
        for rel, passed, total, nref in sealed:
            print("   %-42s 对照表 %d/%d ｜ 引用 %d"
                  % (rel.replace("\\", "/"), passed, total, nref))
        print()
    if not conflicts:
        print("✅ 无未封版的「编号对、内容错」条目")
        return 0
    print("🔴 冲突 %d 处：" % len(conflicts))
    for path, cid, name, why in conflicts:
        print("   %s" % path.replace("\\", "/"))
        print("      %s「%s」 ← %s" % (cid, name, why))
    print()
    print("修法：")
    print("  ① 该文件确已退役 ⇒ 文件头写「已封版」＋ 逐条对照表（每行必须带主库 title 原文），")
    print("     并保证符号零引用；四条牙全过则转 ℹ，⛔ 不是「补个头就免罪」")
    print("  ② 若仍在用 ⇒ 把 name 改成主库 title，或确认 front_text 能对应")
    print("  ③ ⛔ 别只改编号——「编号对、内容错」正是本器要抓的形态")
    print("  ④ 对照表过期（主库 title 已改）会重新变红，改主库后请同步那 9 行")
    return 1


if __name__ == "__main__":
    sys.exit(main())
