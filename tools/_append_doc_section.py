# -*- coding: utf-8 -*-
"""把一段 Markdown 章节插入目标文档（默认落在文末自动索引块**之前**），并保持目标文件的行尾风格。

用途：项目铁律「每完成一个任务必须追加看板章节」——看板用 CRLF，而工具
写出的文本多为 LF，直接用编辑器追加会造成混合行尾。本脚本统一处理。

🔴 并行会话防撞号（2026-09-17 加）：本项目常有多个会话同时追加看板，
   双方各自「看末尾取下一个号」会撞成重号（实测发生过：四十/四十一 各两份）。
   故本脚本：
     · 追加前先扫目标文档全部 `## <中文数字>、` 标题，打印号段与重号告警；
     · `--auto-number` 时，若待追加文本的首行章节号已被占用，自动改成下一个空号
       （并打印改动），从根上避免撞号。

🔴 落点＝自动索引块之前（2026-10-09 加 · 红线 30b）：看板这类文档文末是
   `<!-- AUTO-INDEX-FULL-BEGIN --> … END -->` 自动索引块。若追加到文末，新章节会排到索引
   **之后** ⇒ 违反 30b（「插新章落点须在 AUTO-INDEX-FULL-BEGIN 前，插完必须再跑 --write」）。
   故默认插在锚点之前；确需文末追加（目标无索引块、或有意为之）加 `--append-end`。

用法：
    python tools/_append_doc_section.py <要追加的 .md> <目标文档> [--check] [--auto-number] [--append-end] [--no-index]
    python tools/_append_doc_section.py <正文.md> <目标文档> --title "章标题" [--num N] [--check]

🔴 `--title`（2026-10-25 加 · 判据 35tu）：显式给章标题 ⇒ 脚本自己拼
   `## <号>、<标题>` 并置顶，**正文里所有 `##` 一律原样保留、不再改号**。
   背景：不加 `--title` 时脚本把源 md 的**第一个 `##`** 当章标题去改号 ——
   若源文首个 `##` 是内容小节（如 `## 一、起因`），会被改写成
   `## 八百六十二、起因`（连续踩两次：看板 §844、§862）。
   ⚠️ 与旧行为的关系：不给 `--title` 时行为**完全不变**（向后兼容）。
"""
import os
import re
import sys

# 🔴 2026-10-10 修：Windows 控制台默认 GBK，打印 `×`／⛔ 等字符会
#   `UnicodeEncodeError: 'gbk' codec can't encode …` 崩溃（工具已算完却报错）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

CN = "零一二三四五六七八九"
# 🔴 2026-10-29（裁定 C）：章号字符集统一为 `〇零一二三四五六七八九十百千两`。
#    旧集 `[零一二三四五六七八九十百]` 缺 `千/〇/两` ⇒ 两类真实漏检：
#      ① `## 一千、`（节号已过千）→ 认不出 ⇒ --auto-number 再算一次 1000，与既有章撞号；
#      ② `## 二百〇一、`（看板实有 14 条，`〇`＝零的异体）→ 这些章号从未进过撞号自检集。
#    ⚠️ `cn_to_int` 已在入口把 `〇/两` 归一，⛔ 别只改正则不改它（会抛 ValueError）。
_CN_NUM = "零一二三四五六七八九十百千〇两"
NUM_RE = re.compile(r"^##\s*§?([" + _CN_NUM + r"]+)、", re.M)
# 🔴 宽松检测用（2026-09-18 加）：严格 NUM_RE 只认「## + 中文数字 + 、」，
#    若待追加节标题写成 `# 七十 ·` / `## 七十一 ·`（单 # 或 · 分隔）则**漏检**，
#    脚本误判为空号 → 与既有章节真撞号（09-18 实测发生一次，事后手工改号）。
#    本正则容忍 #{1,3} 与 、·．,.:： 等分隔变体，专用于撞号自检与标题规范化。
# 🔴 2026-10-09 修：`·` 后面若跟中文数字＝**子编号**（如 `二百零九·一、`），
#    不是章节分隔符；否则 11 个子编号会被全读成 209 → 假「重号告警」。
#    负向前瞻保住原意图：`## 七十 ·` 这类真 `·` 分隔标题仍被识别。
NUM_ANY_RE = re.compile(
    r"^#{1,3}[ \t]*§?([" + _CN_NUM + r"]+)(?:[ \t]*(?:[、．,.:：]|·(?![零一二三四五六七八九十百千〇两]))[ \t]*|[ \t]+|$)", re.M)
# 🔴 二级标题专用（2026-09-22 加）：章节号只认 `## `。
#    用 NUM_ANY_RE 数章节会把 `### 一、…` 子标题也算进来 → 看板里大量「## X、...」
#    下嵌套「### 一、二、三」小节，报出 283 节 / 号段 1–178 / 重号 一~九 的**假告警**。
#    严格 `^## `（恰好两个 #）只匹配真正的章节标题。
NUM_LEVEL2_RE = re.compile(
    r"^##[ \t]+§?([" + _CN_NUM + r"]+)[ \t]*(?:[、．,.:：]|·(?![零一二三四五六七八九十百千〇两]))", re.M)


def cn_to_int(s):
    """中文数字 → int（支持 一~九千九百九十九；2026-10-29 补千位）。

    🔴 2026-10-29 补（本轮 · 主人裁定 C）：`〇`/`两` 归一后再解析。
       看板实有 `## 二百〇一、` 一类 14 条章节（`〇` 是零的异体），
       旧字符集不含 `〇` ⇒ 它们**从来没被算进章号集**，撞号自检一直是漏的；
       直接把 `〇` 加进正则而不在这里归一，会抛 `ValueError: substring not found`。
    """
    s = s.replace("〇", "零").replace("两", "二")
    # 🔴 2026-10-29 加：看板节号已达 999，须支持千位（主人裁定用「一千、」而非阿拉伯数字）。
    if "千" in s:
        a, rest = s.split("千", 1)
        t = CN.index(a) if a else 1
        val = t * 1000
        rest = rest.lstrip("零")
        if not rest:
            return val
        return val + cn_to_int(rest)
    if "百" in s:
        a, rest = s.split("百", 1)
        h = CN.index(a) if a else 1
        val = h * 100
        rest = rest.lstrip("零")
        if not rest:
            return val
        if "十" in rest or "百" in rest:
            return val + cn_to_int(rest)
        return val + CN.index(rest)
    if s == "十":
        return 10
    if "十" in s:
        a, b = s.split("十")
        tens = CN.index(a) if a else 1
        ones = CN.index(b) if b else 0
        return tens * 10 + ones
    return CN.index(s)


def int_to_cn(n):
    """int → 中文数字（支持 1~9999；2026-10-29 补千位）。"""
    # 🔴 2026-10-29 加：原上限 999，实测 `--num 1200` 抛 IndexError（本文件 :309 既有注记）。
    if n >= 1000:
        t, r = n // 1000, n % 1000
        head = "一千" if t == 1 else CN[t] + "千"
        if r == 0:
            return head
        # 补"零"的位置：百位为空时（一千零一／一千零一十／一千零二十三）
        if r < 100:
            body = int_to_cn(r)
            # r 在 10~19 时 int_to_cn 给"十几"，按惯例应写"零一十X"
            if 10 <= r < 20:
                body = "一" + body
            return head + "零" + body
        return head + int_to_cn(r)
    if n < 10:
        return CN[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + CN[n % 10]
    if n < 100:
        return CN[n // 10] + "十" + (CN[n % 10] if n % 10 else "")
    h, r = n // 100, n % 100
    s = "一百" if h == 1 else CN[h] + "百"
    if r == 0:
        return s
    if r < 10:
        return s + "零" + CN[r]
    if r < 20:
        return s + "一" + int_to_cn(r)
    return s + int_to_cn(r)


# 🔴 红线 30b 锚点：文末自动索引块起点（tools/gen_kanban_index.py 生成）
INDEX_ANCHOR = "<!-- AUTO-INDEX-FULL-BEGIN -->"


def detect_newline(path):
    """探测文件主行尾风格：返回 '\\r\\n' 或 '\\n'。"""
    crlf = lf = 0
    with open(path, "rb") as f:
        for line in f:
            if line.endswith(b"\r\n"):
                crlf += 1
            elif line.endswith(b"\n"):
                lf += 1
    return "\r\n" if crlf >= lf and crlf else "\n"


def report_numbers(text, label):
    # 🔴 只数二级标题：### 子标题不是章节，混进来会造出「共 283 节」的假象。
    nums = [cn_to_int(m) for m in NUM_LEVEL2_RE.findall(text)]
    if not nums:
        return nums
    dup = sorted({n for n in nums if nums.count(n) > 1})
    print("{}：共 {} 节，号段 {}–{}".format(label, len(nums), min(nums), max(nums)))
    if dup:
        print("  🔴 重号告警：{}（请改号后再追加）".format(
            "、".join(int_to_cn(d) for d in dup)))
    return nums


def _blocks_of(text):
    """把文本切成「标题块」：每个 `## ` 标题到下一个标题之前为一块。

    返回 [(heading_without_number, block_text_norm)] —— 归一化＝去首尾空白 +
    压缩内部空白，⛔ 保留中文标点与文字本身（md5 比对要的是内容指纹）。
    """
    out = []
    cur_h, cur = None, []
    for l in text.replace("\r\n", "\n").split("\n"):
        if l.startswith("## "):
            if cur_h is not None:
                out.append((cur_h, "\n".join(cur).strip()))
            cur_h = re.sub(r"^##\s*[零〇一二三四五六七八九十百千两]*[、·]?\s*", "## ", l).strip()
            cur = [l]
        elif cur_h is not None:
            cur.append(l)
    if cur_h is not None:
        out.append((cur_h, "\n".join(cur).strip()))
    return [(h, b) for h, b in out if b]


def detect_replay(add, old_text, min_body_lines=2):
    """🔴 防重放（2026-10-18 加 · 主人 m01288 批准 ③）：源节与目标文档内容重叠检测。

    形态：把**同一份源节**二次（或多次）追加进同一文档 —— 历史上靠人眼发现，
    看板里已出现「批 A·鸦 DLC…」「会话成本专项…」等**整节重复**（§六百三十五
    与 L20665、§六百四十七 与 L20749 内容同源不同号）。

    判据：源里每个**非平凡块**（正文 ≥ `min_body_lines` 行）归一化后取 md5，
    若目标文档里存在同 md5 的块 ⇒ 判「重放」。
    ⭐ 标题号不参与比对（重放时号已被自动改过）⇒ 不会因号不同而漏判。
    """
    def dig(b):
        import hashlib
        return hashlib.md5(re.sub(r"\s+", "", b).encode("utf-8")).hexdigest()

    dst_digs = {dig(b) for _, b in _blocks_of(old_text)}
    dup = []
    for h, b in _blocks_of(add):
        n_body = len([x for x in b.split("\n")[1:] if x.strip()])
        if n_body < min_body_lines:
            continue                       # 一句话小节不算（ legit 的短记）
        if dig(b) in dst_digs:
            dup.append((h, n_body))
    return dup


_FENCE_RE = re.compile(r"^`{3,}\s*[A-Za-z0-9_+-]*\s*$")
_CN_H2 = "〇零一二三四五六七八九十百千两"


def _is_numbered_h2(h):
    """与 tools/check_lessons_compliance.py::check_kanban_numbered 同口径（判据 35vh·A）。"""
    if re.match(r"^[📑📜🔴✅⚠️]", h):
        return True
    if re.match(r"^[" + _CN_H2 + r"]+[\u3001\u00b7]", h):
        return True
    if re.match(r"^§[" + _CN_H2 + r"]+[\u3001\u00b7]", h):
        return True
    return bool(re.match(r"^(〇|附录|索引)", h))


def _demote_loose_h2(text):
    """把「无编号 `## `」标题降为 `###`（⛔ 只改层级，不动正文、不改号）。

    判据 35vh·A：这类标题落盘后同时撞两道门禁 ——
      ① `gen_kanban_index.py` 编号体检判「章节无编号」rc=3 ⇒ `check_gen_drift.py`
         记成「💥 生成器崩溃」（**假红**，看起来像工具坏了）；
      ② `check_lessons_compliance.py` 的 35bc 报「无编号标题 N 处」。
    ⛔ 代码块内（fence 内）的 `## ` 一律不动，且 fence 行须是「纯 fence」。
    """
    out, demoted, in_fence = [], [], False
    for line in text.split("\n"):
        if _FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            out.append(line)
            continue
        if (not in_fence) and line.startswith("## ") and not _is_numbered_h2(line[3:].strip()):
            demoted.append(line[3:].strip()[:44])
            out.append("#" + line)
        else:
            out.append(line)
    return "\n".join(out), demoted


# 🔴 2026-10-29（裁定 C）：原注释「千/两不在章号体系内 ⇒ 不纳入抽取」已作废——
#   节号现已过千（`## 一千、`／`## 一千零一、` 实存），`〇`（`二百〇一`）实存 14 条。
#   射程随 `cn_to_int` 一并扩到 9999；`〇/两` 由它入口归一。
# ⚠️ 别把分隔符写成 raw 串里的 \u3001：raw 串不解码 \u，正则永远匹配不到（本轮实测踩到）。
# 分隔符直接写字面量，⛔ 不用转义。
_CH_H2 = re.compile("(?m)^## ([" + _CN_NUM + "]+)、")


def _chapter_nums(text):
    """抽「## <中文数字>、」章号集合（判据 35ub·补）。

    ⚠️ cn_to_int 对超射程写法会抛 ValueError（实测「千」）⇒ 逐条容错跳过，
    ⛔ 不让「护栏自己崩」变成新的假红。
    """
    out = set()
    for m in _CH_H2.finditer(text):
        try:
            v = cn_to_int(m.group(1))
        except (ValueError, IndexError):
            continue
        if v is not None:
            out.add(v)
    return out


def _integrity_problems(old_text, new_text, tail_locked):
    """判据 35ub·补：落盘前完整性护栏。

    实证（2026-10-27 02:18）：看板被并行会话写成半截（1,770,872 → 1,017,221 字符、561 章），
    我据半截文件生成过一次乱序基线（11 处 vs 真值 27 处），复跑才发现 30 处行号越界。
    ⇒ 写入工具必须自己保证「只增不减／章号不丢／索引块不裂」，⛔ 不靠事后肉眼复查。
    """
    probs = []
    if len(new_text) <= len(old_text):
        probs.append("字符数没有增加（%d → %d）" % (len(old_text), len(new_text)))
    old_nums, new_nums = _chapter_nums(old_text), _chapter_nums(new_text)
    missing = sorted(old_nums - new_nums)
    if missing:
        probs.append("原有章号丢失 %d 个：%s" % (
            len(missing),
            "、".join(str(x) for x in missing[:8]) + (" …" if len(missing) > 8 else "")))
    if tail_locked is not None and not new_text.endswith(tail_locked):
        probs.append("自动索引块尾部被改动（应为本文件末尾 %d 字符）" % len(tail_locked))
    return probs


def take_opt(argv, name):
    """取出 `--name <值>`（值可含空格），返回 (值, 去掉这两个 token 的 argv)。"""
    if name not in argv:
        return None, argv
    i = argv.index(name)
    if i + 1 >= len(argv):
        return None, argv
    return argv[i + 1], argv[:i] + argv[i + 2:]


def main(argv):
    if "--help" in argv or "-h" in argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    title, argv = take_opt(argv, "--title")
    num_ov, argv = take_opt(argv, "--num")
    if len(argv) < 3:
        print(__doc__)
        return 2

    src, dst = argv[1], argv[2]
    check = "--check" in argv
    auto = "--auto-number" in argv
    append_end = "--append-end" in argv

    for p in (src, dst):
        if not os.path.isfile(p):
            print("找不到文件：{}".format(p))
            return 2

    add = open(src, "r", encoding="utf-8").read()
    old_text = open(dst, "rb").read().decode("utf-8")

    # 🔴 占位符支持（2026-09-22 加）：`## <auto>、...` 表示「号留给脚本填」。
    #    必须放在下面 NUM_ANY_RE 规范化**之前**——否则 `<auto>` 不含中文数字，
    #    严格 NUM_RE 匹配不到，整节会以字面量 `## <auto>、` 写盘。
    _used = [cn_to_int(m) for m in NUM_LEVEL2_RE.findall(old_text)]
    heading = ""
    if title is not None:
        # 🔴 --title（判据 35tu）：标题由调用方显式给出 ⇒ 脚本自己拼 `## <号>、<标题>`，
        #    正文的 `##` 全部原样保留、**不再改号**（不改号，就不可能把「起因」改成本章号）。
        try:
            n = int(num_ov) if num_ov else ((max(_used) + 1) if _used else 1)
        except ValueError:
            print("  ⛔ --num 需要整数，收到「{}」".format(num_ov))
            return 2
        if not 1 <= n <= 9999:
            # 🔴 2026-10-29 放宽 999→9999：int_to_cn 已补千位分支（主人裁定看板用「一千、」编号）。
            #   原注记「中文数字表上限是 999（实测 --num 1200 ⇒ IndexError）」已由该分支解决。
            print("  ⛔ --num 只支持 1–9999，收到 {}".format(n))
            return 2
        heading = "## {}、{}".format(int_to_cn(n), title)
        lines = add.split("\n")
        dropped = 0
        while lines and (not lines[0].strip() or re.match(r"^#[ \t]+\S", lines[0])):
            if lines[0].strip():
                dropped += 1
            lines.pop(0)
        add = "\n".join(lines)
        print("  📝 --title：章标题 = 「{}」".format(heading)
              + ("（丢弃源文一级标题 {} 行）".format(dropped) if dropped else ""))
    elif "<auto>" in add:
        _nxt = (max(_used) + 1) if _used else 1
        _cn = int_to_cn(_nxt)
        add = add.replace("<auto>", _cn, 1)
        # 🔴 2026-10-15 加固（判据 35bc **第四次**连犯）：`<auto>` 后必须紧跟「、」。
        #    待追加文本若写成 `## <auto>标题`（丢顿号），替号后落盘就是
        #    `## 五百五十三批 6 首章…` —— 该行不被 NUM_ANY_RE／NUM_LEVEL2_RE 认作编号节
        #    ⇒ 撞号统计与 `gen_kanban_index` 的「编号体检」**双双看不见**（还会打印「无撞号」），
        #    下一次追加又算出同一个号（实测 §547／§553 各重号一次，2026-10-15）。
        #    ⇒ 就地在数字后补分隔符：只动紧跟该数字的那一处，正文其余内容不受影响。
        add = re.sub(r"(##\s*" + re.escape(_cn) + r")(?=[^\s、])", r"\1、", add, count=1)
        print("  📝 首行含 <auto> 占位 → 填入下一个空号 {}（{}）".format(_cn, _nxt))

    # 🔴 先规范化待追加节的标题为「## <中文数字>、」——防 #/·/./: 变体逃过撞号检测
    if title is None and NUM_ANY_RE.search(add):
        add = NUM_ANY_RE.sub(lambda mm: "## {}、".format(mm.group(1)), add, count=1)

    used = report_numbers(old_text, "目标文档现状")

    # 🔴 防重放门（2026-10-18 · 主人 m01288 批准 ③）：⛔ 在占位符替换与自动改号**之前**判，
    #    因为 `<auto>` 会换掉标题号 —— 若放在改号后，标题号已不同、块 md5 仍相同
    #    （本判据只用正文）所以顺序其实不敏感；但**必须在写盘前**，且 --check 也要报。
    dup = detect_replay(add, old_text)
    if dup:
        print("  🔴 重放检测：源中有 %d 个块与目标文档**已有内容完全相同** ⇒ ⛔ 拒绝追加"
              % len(dup))
        for h, n in dup[:5]:
            print("     · %s（正文 %d 行）" % (h[:56], n))
        print("  若确为「同一事项需要重新记账」⇒ 请改写成不同措辞／新的事实内容，")
        print("  ⛔ 不要整节复制（看板 §六百三十五/L20665、§六百四十七/L20749 即此类）。")
        return 3

    # 号段自检 + 必要时自动改号
    m = None if title is not None else NUM_RE.search(add)
    if m and used:
        want = cn_to_int(m.group(1))
        if want in used:
            nxt = max(used) + 1
            if auto:
                add = NUM_RE.sub("## {}、".format(int_to_cn(nxt)), add, count=1)
                print("  ⚠️ 号 {} 已被占用 → 自动改为 {}（--auto-number）".format(
                    int_to_cn(want), int_to_cn(nxt)))
            else:
                print("  ⚠️ 号 {} 已被占用（加 --auto-number 可自动改号）".format(
                    int_to_cn(want)))

    # 🔴 判据 35vh·A（2026-10-27）：正文里的「无编号 `## `」标题落盘后会撞两道门禁
    #    （`gen_kanban_index.py` rc=3 ⇒ `check_gen_drift.py` 报「生成器崩溃」；35bc 报「无编号标题」）
    #    ⇒ 落盘前就地降为 `###`（只改层级，⛔ 不动正文、不改号）。
    add, _demoted = _demote_loose_h2(add)
    if _demoted:
        print("  🔻 正文含无编号 `## ` 标题 {} 处 ⇒ 已降为 `###`（判据 35vh·A）：{}".format(
            len(_demoted),
            " / ".join(_demoted[:3]) + (" …" if len(_demoted) > 3 else "")))

    nl = detect_newline(dst)
    # 🔴 正文行尾也要归一：早先只统一了「分隔符」，结果追加进来的整节仍是 LF，
    #    与目标文档的 CRLF 混排（2026-09-17 实测量出 1393 CRLF / 115 独立 LF）。
    #    这里把正文先折成 \n 再按目标风格展开。
    body = add.strip("\r\n").replace("\r\n", "\n").replace("\n", nl)
    # 🔴 --title：章标题拼在正文之前（正文自身的第一节从此不会再被当成章标题）
    if heading:
        body = heading.replace("\n", nl) + nl + nl + body
    norm = old_text.replace("\r\n", "\n").replace("\n", nl)
    # 🔴 默认落点＝自动索引块之前（红线 30b）；--append-end 才回到文末追加
    # 🔴 2026-10-09 自审修正：⛔ 不能用 norm.find(第一个) —— 正文里内联提到
    #    `<!-- AUTO-INDEX-FULL-BEGIN -->` 的句子会被当成落点，构造用例实测新章
    #    插到了**正文中间**。只认**整行**锚点，并取**最后一个**（真索引块恒在文末）。
    hits = [mm.start() for mm in re.finditer(r"(?m)^" + re.escape(INDEX_ANCHOR), norm)]
    if len(hits) > 1:
        print("  ⚠️ 整行锚点出现 %d 次 → 取最后一个（索引块在文末）" % len(hits))
    pos = hits[-1] if hits else -1

    # 🔴 判据 35ub·补3（2026-10-27）：落点自动判据。
    #    实证：我用默认落点（索引块之前）追加 §925，而并行会话用 --append-end 把 §924
    #    追加在索引块**之后** ⇒ 章序变成 925→924，门禁立刻报「新增乱序」。
    #    ⇒ 先看「索引块之后还有没有章节」，有就跟着落到文末。
    if pos >= 0 and not append_end and "--before-index" not in argv:
        _after = [l for l in norm[pos:].split(nl) if l.startswith("## ")]
        if _after:
            append_end = True
            print("  🔀 落点自动切换：索引块之后已有 %d 个章节 ⇒ 改追加到文末"
                  "（判据 35ub·补3；--before-index 可强制旧落点）" % len(_after))

    if pos >= 0 and not append_end:
        head = norm[:pos].rstrip("\r\n")
        new_text = head + nl + nl + body + nl + nl + norm[pos:]
        landing = "自动索引块之前（红线 30b ✅）"
    else:
        new_text = norm.rstrip(nl) + nl + nl + body + nl
        landing = ("文档末尾（⚠️ --append-end：新章节会落在自动索引之后）"
                   if pos >= 0 else "文档末尾（目标文档无自动索引块）")

    print("目标：{}".format(dst))
    print("行尾风格：{}".format("CRLF" if nl == "\r\n" else "LF"))
    print("原字符数：{} → 新字符数：{}（+{}）".format(
        len(old_text), len(new_text), len(new_text) - len(old_text)))
    print("追加首行：{}".format(body.splitlines()[0] if body else "(空)"))
    print("落点：{}".format(landing))

    # 🔴 判据 35ub·补（2026-10-27）：落盘前完整性护栏。⛔ 拒绝写盘 ＝ 天然回滚
    #    （文件一个字节都没动），比「写完再回滚」可靠得多。
    _tail_locked = norm[pos:] if (pos >= 0 and not append_end) else None
    _probs = _integrity_problems(old_text, new_text, _tail_locked)
    if _probs:
        print("  🔴 完整性护栏：本次写入会破坏目标文档 ⇒ ⛔ 拒绝写盘（判据 35ub·补）")
        for _p in _probs:
            print("     · %s" % _p)
        print("  处置：先看目标文档是否被并行会话改写过（git status／git diff），恢复后重试。")
        return 4
    print("  ✅ 完整性护栏：字符 %+d ｜ 章号 %d→%d ｜ %s" % (
        len(new_text) - len(old_text),
        len(_chapter_nums(old_text)), len(_chapter_nums(new_text)),
        "索引块末尾原样" if _tail_locked is not None else "文末追加（索引块位置不变，另有存在性校验）"))

    if check:
        print("--check：未写盘。")
        return 0

    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    print("已写入。")
    return _refresh_index(dst, "--no-index" in argv)


# 🔴 判据 35vo（2026-10-27 主人 m02454 第②条）：**追加完自动回填自动索引**。
#    动机：新章节一律落在「自动索引块之后」⇒ 只要不重跑 gen_kanban_index.py，
#    就必然产生「正文有·索引无」的漏收（35vn 的 WARN 分支就是它，且**必然发生**）。
#    ⇒ 把「靠人记得重跑」改成「结构上不可能忘」。
#    ⛔ 不改 gen_kanban_index.py 的口径、不改索引格式，只多跑一次它自己的 --write；
#    ⛔ `--check`（不写盘）与 `--no-index` 都不跑；⛔ 目标文档没有索引块 ⇒ 不动。
def _refresh_index(dst, skip):
    if skip:
        print("（--no-index：跳过索引回填）")
        return 0
    try:
        raw = open(dst, "rb").read().decode("utf-8", "replace")
    except OSError:
        raw = ""
    if "<!-- AUTO-INDEX-BEGIN -->" not in raw and "<!-- AUTO-INDEX-FULL-BEGIN -->" not in raw:
        return 0  # 目标文档不参与自动索引
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gen = os.path.join(root, "tools", "gen_kanban_index.py")
    if not os.path.isfile(gen):
        print("  ⚠️ 找不到 tools/gen_kanban_index.py ⇒ 索引未回填（请手动刷新）")
        return 0
    print("  ↻ 回填自动索引：python tools/gen_kanban_index.py --write（判据 35vo）")
    try:
        import subprocess
        r = subprocess.run([sys.executable, gen, "--write"], cwd=root,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=180)
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("  🔴 索引回填异常：%r ⇒ 章节已写入，但索引可能漏收（判据 35vo）" % (e,))
        return 5
    tail = [l for l in out.strip().splitlines() if l.strip()][-3:]
    for l in tail:
        print("     %s" % l.strip()[:140])
    if r.returncode != 0:
        print("  🔴 索引回填失败（rc=%d）⇒ 章节已写入，请手动跑 "
              "`python tools/gen_kanban_index.py --write` 后复核（判据 35vo）" % r.returncode)
        return 5
    print("  ✅ 索引已同步（正文有·索引无 的漏收不再产生）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
