# -*- coding: utf-8 -*-
"""
wb_io.py —— 《有翼之暗》项目常驻「安全写盘」模块（2026-10-14 · EVA）

为什么存在：2026-10-14 一轮之内，我自己的落盘脚本连出三个 bug，两个真落了盘：
  A. 写盘函数对**已含 \\r\\n 的文本**又做 replace("\\n","\\r\\n") ⇒ 每个 \\r\\n 变 \\r\\r\\n，
     `git diff` 报整文件假改动（1712 insertions / 1702 deletions）。
  B. `for i, ln in enumerate(lines)` 遍历中同时插行 ⇒ 索引漂移、内存炸到 9886 万行。
  C. 多行注释块第二行漏 `#` ⇒ Python 语法错误（lint 才抓住）。
  D. `git show HEAD:<路径>` 给的是索引原始字节（LF），不是 checkout 后的内容。
  ⇒ 判据 35hz / 35ia / 35ib。

本模块把防线做进机制（⛔ 不再靠「我记得」）：
  ① read_norm：读出即 normalize 成 \\n（修 A）
  ② write_checked：写前快照 → 自动 .bak → 原子写 → **写后强制校验** → 失败自动回滚（修 A）
      校验项：行尾纯净（eol=CRLF 时裸 LF 必须为 0）／行数增量等于 expect_delta／内容非空
  ③ 每次写盘自动打印「行数 + CRLF/裸LF + git diff --numstat」（自检三件套自动化）
  ④ ⛔ 本模块不提供「边遍历边插行」的 API；插行请用 splice_lines()（先收集再倒序，修 B）
  ⑤ 控制符化石断言（2026-10-17 · 判据 35gs；35mf 批 0x08 连撞两次、wb_io 批又撞第三次的治本位）：
     写入文本含 0x00–0x08/0x0B/0x0C/0x0E–0x1F（⛔ 不含 TAB）⇒ 当场拒绝写盘——
     反斜杠转义序列（\\b／\\35 等）被 Python 字符串字面量解释成真值控制符的「转义腐蚀」，
     若落盘须事后多轮返工清理；写盘点拦截＝零返工成本（断言在写盘前，不产生 .bak 噪声）。

用法：
    from wb_io import read_norm, write_checked, splice_lines
    text, eol, raw = read_norm(path)          # text 已是 \\n
    ... 改 text ...
    write_checked(path, text, eol, expect_delta=9)   # 声称新增 9 行，不符即回滚并 raise

    # 需要插行时（⛔ 别自己 for enumerate + insert）：
    lines = text.split("\\n")
    lines = splice_lines(lines, [(idx, block), ...])   # 内部倒序插入

本文件自身即 check_write_guard.py 的白名单（它是安全 IO 的实现者，不是消费者）。
"""
import io
import os
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---------------------------------------------------------------- 读
def read_norm(path):
    """读出并 normalize 成 \\n。返回 (text_lf, eol, raw_bytes)。

    🔴 修 bug A：调用方拿到的 text **只含 \\n**，全程不必再判断行尾；
       写回时才由 write_checked 统一转 eol。
    """
    raw = io.open(path, "rb").read()
    crlf = raw.count(b"\r\n")
    bare = raw.count(b"\n") - crlf
    eol = "\r\n" if crlf > bare else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), eol, raw


def counts(raw_bytes):
    """返回 (crlf, bare_lf, lines)"""
    crlf = raw_bytes.count(b"\r\n")
    bare = raw_bytes.count(b"\n") - crlf
    return crlf, bare, crlf + bare + (0 if raw_bytes.endswith(b"\n") else 1)


# ---------------------------------------------------------------- 备份
def _rotate_tag_backup(bak):
    """把已存在的 `.bak_<tag>` 轮转归档，腾出「最近一次」孔名（🔴 2026-10-18 · 判据 35ms 附带）。

    · 正常：`.bak_<tag>` → `.bak_<tag>_<YYYYMMDD>`（一天最多一份归档）
    · 同日已有归档且内容**不同**：`.bak_<tag>_<YYYYMMDD>_<HHMMSS>`（⛔ 不覆盖已有归档 ⇒ 不丢内容）
    · 同日已有归档且内容**相同**：丢弃重复件（内容已在，⛔ 不留两份）

    🔴 **本轮加固（2026-10-24 · 判据 35rb）——整条链「⛔ 永不抛」**：
       并发/双跑时另一进程可能正持有 `bak` 句柄，此时
         · `os.remove(bak)` ⇒ 删除 shim 走回收站失败 ⇒ `OSError: SHFileOperationW 失败: 0x2`
         · `os.replace(bak, tgt)` ⇒ `WinError 32 另一个程序正在使用此文件`
       **两者都会让整个生成器崩、`check_gen_drift` 报假红**（单跑连绿、全量偶红，35ra）。
       ⛔ 「归档/清理没成功」从来不是写盘失败的理由——真正的写盘价值在**新备份**，
       不在「把上一代挪到哪儿」。⇒ 所有搬迁/删除一律 best-effort：
       失败就**原地不动**，返回值仍指向可用的备份路径，决不让清理动作反噬主流程。
    """
    import datetime
    day = datetime.date.today().strftime("%Y%m%d")
    dayarc = "%s_%s" % (bak, day)
    if not os.path.exists(dayarc):
        try:
            os.replace(bak, dayarc)
            return dayarc
        except OSError:
            # 占用 ⇒ 不轮转，就用当前 `.bak_<tag>` 孔名（下一轮再试）
            return bak
    try:
        same = io.open(bak, "rb").read() == io.open(dayarc, "rb").read()
    except Exception:
        same = False
    if same:
        # 归档件已在 dayarc，bak 只是**重复**内容 ⇒ 删不掉也无所谓（下一轮再试）
        try:
            os.remove(bak)
        except OSError:
            pass
        return dayarc
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    tgt = "%s_%s" % (bak, ts)
    n = 2
    while os.path.exists(tgt):
        tgt = "%s_%s_%d" % (bak, ts, n)
        n += 1
    try:
        os.replace(bak, tgt)
        return tgt
    except OSError:
        # 占用 ⇒ 留在原地（内容仍是最新一份的前一代），⛔ 不抛
        return bak


def backup(path, tag):
    """改动前备份；返回备份路径（＝承载**最近一次**快照的那个孔名）。

    🔴 2026-10-18 改（判据 35ms 附带 · 事故治本）：
      旧实现「已存在即不覆盖」⇒ `.bak_<tag>` 会**永远停在第一次**；而回滚/取证都按这个
      孔名找文件 ⇒ 任何一次校验失败都会把文件换成**数天前**的版本（实测
      `.workbuddy/memory/MEMORY_DETAIL.md` 12,576 行 → 10,498 行，−2,078 行）。
      现行为：写盘前都刷新 `.bak_<tag>` ＝最近一次；**上一代先轮转归档**（`_rotate_tag_backup`）。
      与收尾规范一致：**同一文件同一 tag 只留最近一次**（`.bak_<tag>` 恒为最近一代）；
      跨 tag 的旧批次按 `docs/00_看板与总览/文件存放规范_20261015.md` §六.2 ——
      **同原文件留最新 3 份**，第 4 份起由 `tools/archive_baks_keep3.py` 归档。
    """
    bak = "%s.bak_%s" % (path, tag)
    if os.path.exists(bak):
        _rotate_tag_backup(bak)
    shutil.copy2(path, bak)
    return bak


# ---------------------------------------------------------------- 插行（修 bug B）
def splice_lines(lines, todos):
    """按 (index, block) 列表插入行。block 为 str（可含 \\n）或 list。

    🔴 修 bug B：⛔ 不许调用方边遍历边插。本函数**先排序、再倒序插入**，
       保证先插后面的不影响前面的索引。
    """
    out = list(lines)
    for idx, block in sorted(todos, key=lambda t: -t[0]):
        blk = block.split("\n") if isinstance(block, str) else list(block)
        out[idx:idx] = blk
    return out


# ---------------------------------------------------------------- 写（核心）
def write_checked(path, text, eol, expect_delta=None, backup_tag=None,
                  must_contain=(), must_not_contain=(), allow_ctl=False):
    """安全写盘：快照 → 备份 → 原子写 → 强制校验 → 失败回滚。

    参数：
      path           目标文件
      text           待写内容（**必须只含 \\n**；内部负责转 eol）
      eol            目标行尾（"\\r\\n" 或 "\\n"）
      expect_delta   期望的行数增量（int）；给了就强校验，不符即回滚
      backup_tag     备份标签（默认 "wb"）
      must_contain   写后必须出现的子串（tuple）
      must_not_contain 写后必须**不**出现的子串（tuple）
      allow_ctl      显式放行控制符（默认 False；仅确需真控制符的场景）

    校验失败行为：从**本次写盘前快照**回滚（⛔ 不用 tag 名备份——见下方 2026-10-18 事故注），
    然后 raise RuntimeError（⛔ 不静默）。
    ⚠️ 控制符断言失败发生在写盘**前**（不产生备份、无残留）。
    """
    # 🔴 治本修 bug A（判据 35hz）：⛔ 不信任调用方传来的 text 是否已 normalize。
    #   若调用方误把含 \r\n 的文本传进来，直接 replace("\n", eol) 会产出 \r\r\n
    #   ——而那种行尾在「裸 LF 计数」里是 0（抓不到！）。故这里**先 normalize**。
    text = text.replace("\r\n", "\n")

    # 🔴 控制符化石断言（2026-10-17 · 判据 35gs）：口径与 check_md_control_chars.CTL
    #   完全一致（⛔ 不含 0x09 TAB——代码块里合法）。`\b`→0x08／`\35h`→0x1D 的
    #   「转义腐蚀」在写盘点拦截（35mf 批两次＋本批一次实证）。
    if not allow_ctl:
        import re as _re
        _ctl = _re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")
        m = _ctl.search(text)
        if m:
            pos = m.start()
            seg = text[max(0, pos - 26):pos + 26]
            raise ValueError(
                "[wb_io] ⛔ 控制符化石断言（判据 35gs）：待写文本含 0x%02X"
                "（转义腐蚀？`\\b`→0x08／`\\35h`→0x1D 同族）\n"
                "  上下文: %r\n"
                "  正解: 文档里的正则串用 raw string（r\"...\"）或双反斜杠；"
                "确需写真控制符加 allow_ctl=True。"
                % (ord(m.group()), seg))

    existed = os.path.exists(path)
    raw_before = io.open(path, "rb").read() if existed else b""
    c0, b0, n0 = counts(raw_before)

    tag = backup_tag or "wb"
    bak = backup(path, tag) if os.path.exists(path) else None

    # ---- 原子写（🔴 2026-10-18 加固 · 判据 35ms 附带：失败**不许留残件**）
    #   旧的裸写法在 `os.replace` 失败（权限/占用/跨设备）时会把 `.tmp_wb` 留在原地——
    #   半成品残件会污染目录、被后续扫描误当产物。现在：失败即清 tmp 再抛，内容零改动。
    tmp = path + ".tmp_wb"
    try:
        with io.open(tmp, "wb") as f:
            f.write(text.replace("\n", eol).encode("utf-8"))
        os.replace(tmp, path)
    except OSError as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        # 备份失败（backup() 抛错）不经过这里——它在原子写**之前**，目标同样零改动
        raise RuntimeError(
            "[wb_io] ⛔ 原子写失败（%s 未改动，⛔ 无 .tmp_wb 残留）：%s" % (path, e)) from e

    # ---- 写后校验
    raw_after = io.open(path, "rb").read()
    c1, b1, n1 = counts(raw_after)
    problems = []

    # ① 行尾纯净：eol=CRLF 时不允许裸 LF，也不允许 \r\r（双 CR）
    if eol == "\r\n" and b1:
        problems.append("行尾污染：裸 LF %d 个（疑似双重 CRLF 转换，判据 35hz）" % b1)
    if b"\r\r" in raw_after:
        problems.append("行尾污染：出现 \\r\\r（双 CR，典型的双重 CRLF 转换，判据 35hz）")
    if eol == "\n" and c1:
        problems.append("行尾污染：出现 CRLF %d 个（目标应为 LF）" % c1)

    # ② 行数增量
    delta = n1 - n0
    if expect_delta is not None and delta != expect_delta:
        problems.append("行数增量 %d ≠ 期望 %d" % (delta, expect_delta))

    # ③ 内容非空
    if not text.strip():
        problems.append("写入了空内容")

    # ④ 子串断言
    t = raw_after.decode("utf-8")
    for s in must_contain:
        if s not in t:
            problems.append("缺少期望子串：%r" % (s[:60],))
    for s in must_not_contain:
        if s in t:
            problems.append("出现禁止子串：%r" % (s[:60],))

    # ---- git diff 自检（信息性，不参与判定）
    numstat = ""
    try:
        pr = subprocess.run(["git", "diff", "--numstat", "--", path],
                            capture_output=True, timeout=60,
                            cwd=os.path.dirname(os.path.abspath(__file__)) + "/..")
        numstat = pr.stdout.decode("utf-8", "replace").strip()
    except Exception:
        pass

    print("  [wb_io] %s" % os.path.basename(path))
    print("     行数 %d -> %d（%+d）｜CRLF %d -> %d｜裸LF %d -> %d" % (n0, n1, delta, c0, c1, b0, b1))
    print("     git diff --numstat: %s" % (numstat or "(无变化/非 git 文件)"))

    if problems:
        # ---- 回滚（🔴 2026-10-18 修「陈旧同名备份回滚」事故 · 判据 35ms 附带教训）
        #   事故实证：backup() 有意**不覆盖**同名备份（保历史）⇒ `.bak_wb` 可能停在数天前；
        #   旧代码却拿它当回滚源 ⇒ 任何一次校验失败都会把文件整份换成**古代版本**
        #   （实测 `.workbuddy/memory/MEMORY_DETAIL.md` 12,576 行 → 10,498 行，−2,078 行）。
        #   正解：回滚源＝**本次写盘前快照** raw_before（与 tag 名、备份新旧完全无关）。
        if existed:
            rb = path + ".tmp_rb"
            with io.open(rb, "wb") as f:
                f.write(raw_before)
            os.replace(rb, path)
            print("  [wb_io] ⚠️ 校验失败，已从「本次写盘前快照」回滚"
                  "（%d 字节；⛔ 未用 .bak_%s）" % (len(raw_before), tag))
        elif os.path.exists(path):
            # 判据 35rb：删除降级为 best-effort（并发句柄占用时 shim 会抛，⛔ 不许
            # 把「清理不掉」升级成「覆盖了原始异常」——真正要报的是上面的校验失败）。
            try:
                os.remove(path)
                print("  [wb_io] ⚠️ 校验失败，已删除本次新建的文件"
                      "（写盘前该文件不存在）")
            except OSError:
                print("  [wb_io] ⚠️ 校验失败；本次新建的文件删除失败（占用），"
                      "请手工清理：%s" % path)
        raise RuntimeError("write_checked 校验失败（已回滚）：%s"
                           % "；".join(problems))

    print("  [wb_io] ✅ 校验通过")
    return dict(delta=delta, crlf=c1, bare_lf=b1, lines=n1, numstat=numstat)


def eol_of(path, default="\n"):
    """探测文件现存行尾：有 CRLF 就返回 "\\r\\n"，否则 "\\n"；文件不存在返回 default。

    🔴 用途（判据 35we）：生成器改写**已有产物**时，先探原行尾再按原样写回，
    ⛔ 不要让 `Path.write_text` 的平台默认值（Windows ⇒ CRLF）把 LF 产物翻成 CRLF——
    那会同时点亮 `check_eol_drift`（说行尾违规）与 `check_gen_drift`（说产物过期），
    两个器互指、无从下手（实证：`tools/gen_truth_bible_json.py`，2026-10-27 已修）。
    """
    try:
        raw = io.open(path, "rb").read()
    except OSError:
        return default
    return "\r\n" if b"\r\n" in raw else "\n"


def write_auto(path, text, backup_tag=None, **kw):
    """行尾自适应的安全写盘：eol＝`eol_of(path)`，其余全走 `write_checked`。

    适用于「生成器改写已有产物」的场景：产物原本是 CRLF 就继续 CRLF、原本是 LF 就 LF，
    行尾零漂移；同时白拿 write_checked 的快照／备份／原子写／写后校验／失败回滚。
    新文件（写盘前不存在）默认 LF。
    """
    return write_checked(path, text, eol_of(path), backup_tag=backup_tag, **kw)
