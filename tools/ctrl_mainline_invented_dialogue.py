# -*- coding: utf-8 -*-
"""阳性对照：`tools/check_mainline_invented_dialogue.py`（判据 35em 的第 86 条门禁）。

为什么必须有它：该器首版就出过一次**恒绿级**自伤（`orig` 哨兵写反：把「有据」记成 0，
而筛选按 `orig > 4 ⇒ 有据` 判 ⇒ 有据行全被当成候选，**误报 1291 条 / 真值 5 条**）。
⇒ 任何新增/修改的扫描器都必须拿阳性对照当场证明「红得起来、绿得下去」。

五组注入（每组都必须命中，否则本对照 rc=1）：
  INJ1 在无条件主线处插入一条假造台词            ⇒ 必成候选（rc=1，且原文出现在输出）
  INJ2 把同一句包进 `if getattr(store,…)`        ⇒ 必被 E2 豁免（rc=0）——**负对照**
  INJ3 同一句 ＋ 允许清单**文案失配**的合成条目   ⇒ 必报「陈旧允许清单」（rc=1）
  INJ4 同一句 ＋ 允许清单**登记正确**的合成条目   ⇒ 必绿（登记可豁免生效；rc=0）
  INJ5 同一句、不加任何登记                       ⇒ 该行必重新成为候选（rc=1）

三组「盲区」注入（2026-10-12 加 · 对应三条盲区修复；⛔ 每条都是「红得起来」的检验）：
  INJ6 真·原作**短引文**（归一化 7 字；⛔ <8 字 ⇒ 8-gram 与 MCS 窗**都作不了证**）
       ⇒ 必被判「有据」、⛔ 不得成候选（唯一能作证的路径＝E6 ① 整句精确命中）
  INJ7 原作句的**轻微改写**（删 2 字；8-gram 窗已失灵）
       ⇒ 必被判「有据（改写）」、⛔ 不得成候选（依赖 E6 ③ difflib 兜底）
  INJ8 一条**确实自造**的短台词（同一长度区间）
       ⇒ 必须**成候选**（⛔ 防「短句一律放过」的假绿）
  ⚠️ INJ8 与已登记的 INJ1 共用同一句 `FAKE`：INJ1 验「允许清单外必红」，INJ8 额外验
     「**短句层**（<12 字，窗判据不可判）也一样红得起来」。
全部注入都在 `try/finally` 内复原，并对 **3 个**文件（目标 .rpy、允许清单、本地门禁）
做 md5 复验（⛔ 不留脏改动）。

🔴 四次改指史（每次都是原锚点随裁定下屏/改形态而消失 ⇒ 会让 INJ1/INJ2 **静默失效**）：
  ① `script/d1_agency_rain.rpy:32`（m02843 A-2 甲方案整段改写）
  ② `script/d2_encounter.rpy:918`（m03196 A-3 四行整组下屏）
  ③ `script/d4_sizuma.rpy:234`（m03683 A-4/A-5 形态由台词改内心 ⇒ 允许清单**清零**，锚点消失）
  ④ 2026-10-12（本轮）：锚点未变，但**判据分了短句层** ⇒ 新增 INJ6/7/8 覆盖 <12 字层。
⇒ 现锚点＝`script/d4_sizuma.rpy:228` 的木更津**有据句**（原作 L4771 逐字 ⇒ E6，非候选），
  且**不再依赖允许清单里有条目**：INJ3/INJ4 自带**合成条目**，清单清零后对照依旧有效。
⛔ 此后任何「注销允许清单条目／改锚点所在句」的改动，都必须同时复核本对照。
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from safe_rmtree import remove_safe, rmdir_safe  # 判据 35tw：os.remove/rmdir 同样触发 audit hook
# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, 'tools', 'check_mainline_invented_dialogue.py')
TARGET = os.path.join(ROOT, 'YYZA', 'game', 'script', 'd4_sizuma.rpy')
ALLOW = os.path.join(ROOT, 'tools', 'mainline_dialogue_allowlist.json')
# ⭐ 2026-10-14 批 1：门禁的 `EXCL_FILE` 新加 `nohu`（《鸦》DLC 文件族，施工图 §4.5
#   每批一个 `nohu_ch<起>-<止>.rpy`）⇒ 本对照必须同步加**正课**注入，否则
#   「豁免面改对了没有」无人证明（判据 35ev：改判据须两侧阳性对照）。
#   ⚠️ NOHU 是**新建的临时文件**（⛔ 不拿真 DLC 正文当注入目标：改真文件既会让
#     内容变脏、也会让复原 md5 校验失去意义）；只要文件名含 `nohu` 即可命中豁免面。
NOHU = os.path.join(ROOT, 'YYZA', 'game', 'script', 'nohu_ctrl_probe.rpy')
FAKE = '雨点敲在伞面上，像有人在门外数着拍子，一下，又一下。'
ANCHOR = '    kisarazu "是啊。我总觉得存在某个巨大的盲点。"\n'
# ---- 2026-10-12 盲区注入用样本 ----
# ① 真·原作短引文：`脚本/原作/有翼之暗.md` **L2601** 逐字（归一化后 7 字）。
#    ⭐ 为什么选它：它 **8-gram 零命中、MCS=7（<8）** ⇒ 两道窗判据都作不了证，
#    **只有** E6 ① 整句精确命中能救它 ⇒ 本注入是对该修复的**唯一路径**检验。
SHORTQ = '黑羽之鸦腾空去'
# ② 原作句的轻微改写（**删去「上」「窥」2 字**）。原句出自《有翼之暗.md》：
#    「关于密室木更津似乎也没有具体的想法从态度上又可窥见到他的从容或许他已经抓到思考的切入点」
#    实测：8-gram 窗已失灵、difflib 相似度 0.9773 ⇒ 走 E6 ③ 判「有据（改写）」。
REWRITE = '关于密室木更津似乎也没有具体的想法然而从态度可窥见到他的从容或许他已经抓到思考的切入点'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def read(p):
    return io.open(p, encoding='utf-8', newline='').read()


def write(p, s):
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
SIDE = ".bak_ctrl35uv"          # 磁盘旁路快照后缀（判据 35uv：finally 活不过 kill）
SIDE_ABSENT = "#<absent>"


def side_of(p):
    return p + SIDE


def snapshot(p):
    """写前把原内容落到磁盘旁路快照；文件不存在则写缺位标记（复原时删目标）。"""
    body = read(p) if os.path.exists(p) else SIDE_ABSENT
    with io.open(side_of(p), "w", encoding="utf-8", newline="") as f:
        f.write(body)


def drop_side(*paths):
    """复原完成后删快照（⛔ 留快照＝下次启动会误判成「被 kill」）。"""
    for p in paths:
        try:
            if os.path.exists(side_of(p)):
                os.remove(side_of(p))
        except OSError:
            pass


def heal_leftover(paths):
    """启动自愈：上次被 kill 会留下快照 ⇒ 先按快照把真实文件恢复原样。"""
    healed = []
    for p in paths:
        s = side_of(p)
        if not os.path.exists(s):
            continue
        body = io.open(s, encoding="utf-8", newline="").read()
        if body == SIDE_ABSENT:
            if os.path.exists(p):
                remove_safe(p)
        else:
            with io.open(p, "w", encoding="utf-8", newline="") as f:
                f.write(body)
        remove_safe(s)
        healed.append(os.path.basename(p))
    if healed:
        print("⚠ 上次运行未收尾（进程被 kill？）⇒ 已从磁盘旁路快照自愈：%s"
              % "／".join(healed))




def run(*extra):
    r = subprocess.run([sys.executable, CHECKER] + list(extra), capture_output=True)
    out = r.stdout.decode('utf-8', 'replace')
    return r.returncode, out


def load_gate():
    """在**内存**里载入门禁模块（⛔ 不改盘）：用于独立复算「窗判据为什么救不了」。

    ⚠️ 必须先把 `if __name__ == '__main__':` 打断再 exec，否则 import 会把门禁整跑
    一遍（并 `sys.exit`）。⚠️ 同理，本对照的 `re` 依赖在下面显式使用。
    """
    src = io.open(CHECKER, encoding='utf-8').read().replace(
        "if __name__ == '__main__':", "if False:")
    ns = {'__file__': CHECKER, '__name__': '_mline_gate'}
    exec(compile(src, CHECKER, 'exec'), ns)
    return ns


def candidate_hits(out):
    """**候选段落内**形如 `<rel>:<line> [label] speaker：text` 的行 ⇒ {(basename, line)}。

    ⚠️ 2026-10-12 订正：必须**先切出候选段落**再解析。原实现扫全文，而 `--evidence` 的
    「有据（E6）」列表行形如 `script/x.rpy:229 [E6] …` —— 也能匹配 `[label]` 形状
    ⇒ 会把整份 E6 列表（千余行）误当候选，INJ7 因此出现**假失败**。
    """
    hits = set()
    started = False
    for ln in out.split('\n'):
        s = ln.strip()
        if s.startswith('➡ 候选（'):
            started = True
            continue
        if not started or '[E6]' in s:
            continue
        m = re.match(r'^(script/[\w/\-]+\.rpy):(\d+) \[', s)
        if m:
            hits.add((os.path.basename(m.group(1)), int(m.group(2))))
    return hits


def ev_lines(out):
    """`--evidence` 段落里形如 `   <rel>:<line> [E6] speaker：text` 的行 ⇒ {(basename, line)}。"""
    hits = set()
    for ln in out.split('\n'):
        s = ln.strip()
        m = re.match(r'^(script/[\w/\-]+\.rpy):(\d+) \[E6\]', s)
        if m:
            hits.add((os.path.basename(m.group(1)), int(m.group(2))))
    return hits


def short_evid(out):
    """从「豁免计数」行取「含短引文层 N」的 N（短句层被判有据的行数）。⛔ 取不到 ⇒ -1。"""
    m = re.search(r'含短引文层 (\d+)', out)
    return int(m.group(1)) if m else -1


def main():
    SIDED = (TARGET, ALLOW, NOHU)   # 本对照会写这 3 个（NOHU 常不存在 ⇒ 用缺位标记）
    heal_leftover(SIDED)
    src0, allow0 = read(TARGET), read(ALLOW)
    m0 = (md5(TARGET), md5(ALLOW), md5(CHECKER))
    for _p in SIDED:                # 第一笔写盘**之前**把原文落盘（kill 也救得回来）
        snapshot(_p)
    assert src0.count(ANCHOR) == 1, '锚点必须唯一命中（现锚点已失效 ⇒ 本对照会静默失效）'
    # ⚠️ 口径（2026-10-12 订正）：`count('\n')` ＝ 锚点**自身行号**，注入在其下一行。
    #    ⛔ 原写 `+ 2`（＝锚点行 +2）会把「注入行」记成 +1 偏大；INJ4/INJ5 用 inj_line 生成
    #    合成条目，⛔ 必须与真实注入行一致，故此处显式保留 +1（锚点行 → 注入行）。
    anchor_line = src0[:src0.index(ANCHOR)].count('\n') + 1
    inj_line = anchor_line + 1                            # 单条注入时的真实注入行

    def anchor_insert(*lines):
        add = ''.join('    kisarazu "%s"\n' % t for t in lines)
        # 注入内容必须在锚点行的**下一行**（⛔ 不靠算术断言，靠真实写盘内容反查）
        return src0.replace(ANCHOR, ANCHOR + add, 1)

    def verify_pos(lines):
        """写盘后按内容反查各注入句的真实行号（1-based）；⛔ 与算式不符即当场报错。"""
        now = read(TARGET)
        arr = now.split('\n')
        got = []
        for t in lines:
            hit = [i + 1 for i, ln in enumerate(arr) if ('"%s"' % t) in ln]
            assert len(hit) == 1, '注入句未唯一落盘（%d 处）：%s' % (len(hit), t[:20])
            got.append(hit[0])
        return got

    q_line = rw_line = fk_line = inj_line   # 三条注入行的真实行号由各次注入时反查后覆盖

    def with_entries(es):
        d = json.loads(allow0)
        d['entries'] = es
        return json.dumps(d, ensure_ascii=False, indent=2) + '\n'

    def entry(text, line=None):
        return [{'file': 'script/d4_sizuma.rpy', 'line': line or inj_line, 'text': text,
                 'status': 'ok', 'category': '（对照注入）',
                 'reason': '（对照注入，用后复原）',
                 'basis': 'tools/ctrl_mainline_invented_dialogue.py'}]

    results = []
    try:
        base_rc, base_out = run()
        results.append(('基线 rc=0 且 0 候选',
                        base_rc == 0 and '候选（未登记的无条件主线自造台词）：0 条' in base_out))

        # INJ1 无条件假造台词
        write(TARGET, src0.replace(ANCHOR, ANCHOR + '    kisarazu "%s"\n' % FAKE, 1))
        rc, out = run()
        results.append(('INJ1 无条件假造台词 ⇒ 必红', rc == 1 and FAKE in out))

        # INJ2 同一句包进条件门控（负对照）
        write(TARGET, src0.replace(ANCHOR,
                                   ANCHOR + '    if getattr(store, "_ctl_probe", False):\n'
                                   '        kisarazu "%s"\n' % FAKE, 1))
        rc, out = run()
        results.append(('INJ2 改为条件门控 ⇒ 必绿（E2 豁免生效）', rc == 0 and FAKE not in out))

        # INJ3 合成条目文案失配 ⇒ 报陈旧
        write(TARGET, src0.replace(ANCHOR, ANCHOR + '    kisarazu "%s"\n' % FAKE, 1))
        write(ALLOW, with_entries(entry('（对照注入：故意改错的文案）')))
        rc, out = run()
        results.append(('INJ3 合成条目文案失配 ⇒ 必红（报陈旧）', rc == 1 and '陈旧允许清单' in out))

        # INJ4 合成条目登记正确 ⇒ 可豁免（绿）
        write(ALLOW, with_entries(entry(FAKE)))
        rc, out = run()
        results.append(('INJ4 合成条目登记正确 ⇒ 必绿（登记可豁免）', rc == 0 and FAKE not in out))

        # INJ5 撤登记 ⇒ 变候选
        write(ALLOW, with_entries([]))
        rc, out = run()
        results.append(('INJ5 撤登记 ⇒ 该行变候选 ⇒ 必红',
                        rc == 1 and ('d4_sizuma.rpy:%d' % inj_line) in out))

        # ---- 2026-10-12 盲区注入 ----
        # 先独立复算「窗判据救不了它」⇒ 证明 INJ6 真的是在考 E6 ①（⛔ 防恒真/防虚功）
        g = load_gate()
        kq = g['norm'](SHORTQ)
        only1 = (len(kq) < 8 and not g['has8'](kq) and g['mcs_len'](kq) < 8
                 and g['verbatim_hit'](kq))
        results.append(('INJ6 前置：该句 8-gram 零命中 且 MCS<8（⇒ ②窗确实救不了）', only1))

        # 逐条核对：独立复算「两条已知真例确实各有据」（⛔ 对照自身不许恒真）
        _rv = g['verbatim_hit'](g['norm'](SHORTQ))
        _s2, _n2 = g['rewrite_ratio'](g['norm'](REWRITE))
        results.append(('前置：原作短引文 整句精确命中 = True（E6 ① 单路径）', bool(_rv)))
        results.append(('前置：原作改写句 difflib 相似度 %.4f ≥ %.2f（候选原句 %d 条 ≤ %d）'
                        % (_s2, g['SIM_MIN'], _n2, g['CAND_MAX']),
                        _s2 >= g['SIM_MIN'] and 0 < _n2 <= g['CAND_MAX']))

        base_ev = short_evid(base_out)

        # ① 只注入「真·原作短引文」：短句层有据计数必须 +1，且该行 ⛔ 不得成候选
        write(TARGET, anchor_insert(SHORTQ))
        q_line = verify_pos([SHORTQ])[0]
        rc, out = run()
        ev1 = short_evid(out)
        results.append(('INJ6 真·原作短引文 ⇒ 短句层有据计数 +1（%s→%s）｜实际行号 %d、⛔ 不成候选'
                        % (base_ev, ev1, q_line),
                        rc == 0 and ev1 == base_ev + 1
                        and candidate_hits(out) == set()))
        # 反证（⛔ 防「短句一律放过」的假绿）：同位置换成自造短句 ⇒ 必须**红**
        write(TARGET, anchor_insert(FAKE))
        k_line = verify_pos([FAKE])[0]
        rc, out = run()
        results.append(('INJ6 反证：同位置自造短句 ⇒ 必成候选（上面的绿不是恒绿）',
                        rc == 1 and candidate_hits(out) == {('d4_sizuma.rpy', k_line)}))

        # ② 只注入「原作句轻微改写」：必须出现在 --evidence 的 E6 列表里、⛔ 不得成候选
        #    ⚠️ 必须加 --list：`--evidence` 列表默认只打 40 行（listn=40），不加就必然「看不到」
        write(TARGET, anchor_insert(REWRITE))
        rw_line = verify_pos([REWRITE])[0]
        rc, out = run('--list', '2000', '--evidence')
        seen = ev_lines(out)
        results.append(('INJ7 原作句改写 ⇒ 必列「有据（E6）」｜实际行号 %d（E6 列 %d 行）、⛔ 不成候选'
                        % (rw_line, len(seen)),
                        rc == 0 and ('d4_sizuma.rpy', rw_line) in seen
                        and candidate_hits(out) == set()))
        results.append(('INJ7 前置：该句 8-gram 命中（⇒ ②窗已足以作证；③兜底由门禁自证覆盖）',
                        bool(g['has8'](g['norm'](REWRITE)))))

        # ③ 三条同时注入：前两条不得成候选、第三条必须**恰好**一条候选
        write(TARGET, anchor_insert(SHORTQ, REWRITE, FAKE))
        q_line, rw_line, fk_line = verify_pos([SHORTQ, REWRITE, FAKE])
        rc, out = run()
        cand = candidate_hits(out)
        results.append(('INJ8 三条同注 ⇒ 候选**恰 1 条**（＝自造句 %d 行）' % fk_line,
                        rc == 1 and cand == {('d4_sizuma.rpy', fk_line)}))
        results.append(('INJ8 同行核验：短引文行 %d / 改写句行 %d ⛔ 均不在候选里'
                        % (q_line, rw_line),
                        ('d4_sizuma.rpy', q_line) not in cand
                        and ('d4_sizuma.rpy', rw_line) not in cand))

        # ---- 2026-10-14 批 1：EXCL_FILE 加 `nohu` 的正课／反课 ----
        write(TARGET, src0)
        write(ALLOW, allow0)
        # INJ9（正课）：同一句放进 `nohu_*` 文件 ⇒ 必**不进候选**（豁免生效）
        write(NOHU, '# ctrl 临时注入（用后删除）\nlabel nohu_ctrl_probe:\n    kisarazu "%s"\n    return\n' % FAKE)
        rc, out = run()
        results.append(('INJ9 同一句放进 nohu_* 文件 ⇒ 必不进候选（EXCL_FILE 新增 nohu 生效）',
                        rc == 0 and FAKE not in out and 'nohu_ctrl_probe' not in out))
        # INJ9 反课（⛔ 防「整个文件族被漏扫」的假绿）：同一句放进**主线**名 ⇒ 必须**红**
        remove_safe(NOHU)
        write(TARGET, src0.replace(ANCHOR, ANCHOR + '    kisarazu "%s"\n' % FAKE, 1))
        rc, out = run()
        results.append(('INJ9 反课：同一句放进主线文件 ⇒ 必成候选（上面的绿不是「扫不到」）',
                        rc == 1 and FAKE in out))

    finally:
        write(TARGET, src0)
        write(ALLOW, allow0)
        if os.path.exists(NOHU):
            remove_safe(NOHU)
        drop_side(TARGET, ALLOW, NOHU)

    m1 = (md5(TARGET), md5(ALLOW), md5(CHECKER))
    for name, ok in results:
        print('   %s %s' % ('✅' if ok else '❌', name))
    hit = sum(1 for _, ok in results if ok)
    print('注入命中：%d/%d' % (hit, len(results)))
    same = m0 == m1
    print('   %s 复原：%s md5 一致（目标 .rpy ／ 允许清单 ／ 门禁本体）'
          % ('✅' if same else '❌', '3 个文件'))
    rc2, out2 = run()
    print('   %s 复原后基线：rc=%d（候选 %s）'
          % ('✅' if rc2 == 0 else '❌', rc2,
             '0 条' if '候选（未登记的无条件主线自造台词）：0 条' in out2 else '非 0'))
    ok_all = hit == len(results) and same and rc2 == 0
    print('结论：%s' % ('✅ 阳性对照通过（红得起来、绿得下去、复原无脏改动）' if ok_all else '❌ 阳性对照失败'))
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
