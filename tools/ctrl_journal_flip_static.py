# -*- coding: utf-8 -*-
"""
ctrl_check_journal_flip_static.py —— check_journal_flip_static.py 的阳性对照
（判据 35u：门禁必须能判红，否则是假绿）

场景（临时目录，⛔ 不碰真实 YYZA/）：
  A. 把 notebook_3d.rpy 里的 `0 <= journal_current < len(pages)` 换成
     `journal_current < len(pages)`（去掉下界）→ 判据 1 应 rc=1
  B. 把 _journal_force_close 里的 `store.journal_dir = 1` 行删掉
     → 判据 2 应 rc=1
  C. 把 screens.rpy 里 `journal_current=0` 归零保留，但额外加回
     `journal_sel_clue=None` 归零 → 判据 3 应 rc=1
  D. 目标文件全删 → rc=2
"""
import io, os, re, json, shutil, subprocess, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = os.path.join(HERE, "check_journal_flip_static.py")
REAL_NNB = os.path.join(ROOT, "YYZA", "game", "systems", "notebook_3d.rpy")
REAL_SS  = os.path.join(ROOT, "YYZA", "game", "screens.rpy")


# 判据 35mi（候选语义门的基线三态）：本 gate 在 checkers.json 登记 review_rc=[2]
# ⇒ **基线态不保证 rc=0**（缺文件即 2），⛔ 不能假设「基线干净」。故显式声明
# base_rc=None，且每例期望集中在本表、由 _ck() 的 expect= 参数判定。
base_rc=None
CASES = {"A": 1, "B": 1, "C": 1, "D": 2, "E": 1, "F": 1, "G": 1, "H": 1, "I": 1}


def _ck(tag, rc, expect=None):
    """单例判定：期望默认取 CASES[tag]；显式给 expect= 则以其为准。"""
    want = CASES[tag] if expect is None else expect
    if rc == want:
        return True
    print(f"    (对照 {tag} 期望 rc={want}，实得 {rc})")
    return False


def run_gate(root_dir):
    """把 check_journal_flip_static.py 临时拷进 root_dir/tools/，把 ROOT 改到 root_dir 后跑。"""
    tmp = tempfile.mkdtemp(prefix="jjfs_")
    try:
        with io.open(GATE, "r", encoding="utf-8") as f:
            g = f.read()
        # 关键：把 `ROOT = os.path.dirname(HERE)` 一行换成指向 root_dir 的赋值
        # 用 \r\n 兼容（源文件可能是 CRLF）
        g = re.sub(
            r"ROOT\s*=\s*os\.path\.dirname\(HERE\)",
            "ROOT = " + json.dumps(root_dir, ensure_ascii=True).replace("\\", "\\\\"),
            g, count=1)
        # 让子脚本用 sys.executable 自跑（避免 HERE 被写死）
        tools_dir = os.path.join(root_dir, "tools")
        os.makedirs(tools_dir, exist_ok=True)
        with io.open(os.path.join(tools_dir, "check_journal_flip_static.py"),
                     "w", encoding="utf-8", newline="") as f:
            f.write(g)
        # 造 YYZA/game 树（如果尚未被 mutate 造过，这里兜底）
        os.makedirs(os.path.join(root_dir, "YYZA", "game", "systems"), exist_ok=True)
        if not os.path.exists(os.path.join(root_dir, "YYZA", "game", "systems",
                                           "notebook_3d.rpy")):
            shutil.copyfile(REAL_NNB,
                            os.path.join(root_dir, "YYZA", "game", "systems",
                                        "notebook_3d.rpy"))
        if not os.path.exists(os.path.join(root_dir, "YYZA", "game", "screens.rpy")):
            shutil.copyfile(REAL_SS,
                            os.path.join(root_dir, "YYZA", "game", "screens.rpy"))
        p = subprocess.run([sys.executable,
                            os.path.join(tools_dir, "check_journal_flip_static.py")],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return p.returncode, p.stdout, p.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def mutate(files_map):
    """在临时 root 里做注入变异。files_map: {rel: mutator_str}
    rel 相对 YYZA/game/，如 "systems/notebook_3d.rpy" 或 "screens.rpy"。"""
    root = tempfile.mkdtemp(prefix="jjfs_mut_")
    try:
        os.makedirs(os.path.join(root, "YYZA", "game", "systems"), exist_ok=True)
        # 先把两个源文件原样放到 root
        files_to_mutate = set(files_map.keys())
        for rel in ("systems/notebook_3d.rpy", "screens.rpy"):
            src = REAL_NNB if rel.endswith("notebook_3d.rpy") else REAL_SS
            dst = os.path.join(root, "YYZA", "game", rel)
            with io.open(src, "r", encoding="utf-8", newline="") as fs, \
                 io.open(dst, "w", encoding="utf-8", newline="") as fd:
                c = fs.read()
                if rel in files_to_mutate:
                    c = files_map[rel](c)
                fd.write(c)
        rc, out, err = run_gate(root)
        return rc, out, err
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    ok_all = True

    # A. 去掉下界（判据 1 判据回退）
    def mut_a(c):
        # ⚠️ 2026-12-10：判据 1 现接受「钳位式」_journal_safe_page()（35gt 允许形态），
        #   盘上已无字面式 ⇒ 旧注入是空操作、A 场景假绿（实测 rc=0）。
        #   两种形态都要能注入，且必须真的改到一处，否则大声失败（⛔ 不许静默空跑）。
        c2 = c.replace("0 <= journal_current < len(pages)",
                       "journal_current < len(pages)", 1)
        if c2 == c:
            c2 = c.replace("return min(max(page, 0), page_count - 1)",
                           "return min(page, page_count - 1)", 1)
        if c2 == c:
            raise SystemExit("CTRL-A 注入落空：字面式与钳位式都没找到")
        return c2
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_a})
    print(f"[A] 去掉 0<= 下界 -> rc={rc} (expect 1)")
    if not _ck("A", rc):
        print(out); print(err); ok_all = False

    # B. 删除 journal_dir = 1（判据 2 判据回退）
    def mut_b(c):
        lines = c.splitlines(keepends=True)
        out2 = []
        for ln in lines:
            if "store.journal_dir = 1" in ln and "2026-10-21" not in ln:
                # 只删 L803 的强制关闭归零行（_journal_force_close 里），
                # 保留 L770 _journal_open 里的默认值行
                # 判据通过正则识别 try 块上下文即可
                if any("def _journal_force_close" in prev for prev in lines[-5:]):
                    continue
            out2.append(ln)
        return "".join(out2)
    # B 用简单直接删法：把 L803 那行替换成注释
    def mut_b_simple(c):
        return c.replace(
            "store.journal_dir = 1",
            "store.journal_dir = 1  # (BUG7-CTRL: removed)", 1)
    # 更好的做法：直接把整段 try 块内的 dir 归零行**换成 False 值**，触发判据 2 挂
    def mut_b_remove(c):
        # 找 _journal_force_close 定义
        m = re.search(r"def _journal_force_close\(.*?\n(.*?)\n(?=    def |\n\ndef )",
                      c, re.S)
        if not m:
            return c
        body = m.group(1)
        new_body = body.replace("store.journal_dir = 1", "pass")
        return c[:m.start(1)] + new_body + c[m.end(1):]
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_b_remove})
    print(f"[B] 删 journal_dir 归零 -> rc={rc} (expect 1)")
    if not _ck("B", rc):
        print(out); print(err); ok_all = False

    # C. 主菜单入口加回 sel_clue 归零（判据 3 判据回退）
    def mut_c(c):
        return c.replace(
            'SetVariable("journal_current", 0)',
            'SetVariable("journal_current", 0), SetVariable("journal_sel_clue", None)', 1)
    rc, out, err = mutate({"screens.rpy": mut_c})
    print(f"[C] 加回 sel_clue 归零 -> rc={rc} (expect 1)")
    if not _ck("C", rc):
        print(out); print(err); ok_all = False

    # D. 目标文件全删（应 rc=2）
    # 手工构造 root，故意不拷 screens.rpy
    root = tempfile.mkdtemp(prefix="jjfs_del_")
    try:
        os.makedirs(os.path.join(root, "YYZA", "game", "systems"), exist_ok=True)
        shutil.copyfile(REAL_NNB,
                        os.path.join(root, "YYZA", "game", "systems", "notebook_3d.rpy"))
        # 故意不造 screens.rpy
        tools_dir = os.path.join(root, "tools")
        os.makedirs(tools_dir, exist_ok=True)
        with io.open(GATE, "r", encoding="utf-8") as f:
            g = f.read()
        # 只替换 ROOT 行为指向 root 的 json 字面量
        g = re.sub(r"ROOT\s*=\s*os\.path\.dirname\(HERE\)",
                   "ROOT = " + json.dumps(root).replace("\\", "\\\\"),
                   g, count=1)
        with io.open(os.path.join(tools_dir, "check_journal_flip_static.py"),
                     "w", encoding="utf-8", newline="") as f:
            f.write(g)
        p = subprocess.run([sys.executable,
                           os.path.join(tools_dir, "check_journal_flip_static.py")],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        print(f"[D] 删 screens.rpy -> rc={p.returncode} (expect 2)")
        if not _ck("D", p.returncode):
            print(p.stdout); print(p.stderr); ok_all = False
    finally:
        shutil.rmtree(root, ignore_errors=True)

    # E. 主菜单入口去掉 journal_dir 归零（Bug#8 判据回退，应 rc=1）
    # 用正则匹配跨 CRLF/LF，避免换行符差异导致删除不命中
    import re as _re
    def mut_e(c):
        return _re.sub(r'[ \t]*SetVariable\("journal_dir", 1\),[ \t]*\r?\n',
                       '', c, count=1)
    rc, out, err = mutate({"screens.rpy": mut_e})
    print(f"[E] 主菜单入口删 journal_dir=1 -> rc={rc} (expect 1)")
    if not _ck("E", rc):
        print(out); print(err); ok_all = False

    # F. on "show" 块去掉 journal_dir 归零（Bug#9 判据回退，应 rc=1）
    # 只删 notebook_3d.rpy 里 on "show" action 列表内的那一处（正则锁定 on show 上下文）
    def mut_f(c):
        # 匹配 on "show":\n action [ ... SetVariable("journal_dir", 1), ... ] 结构，
        # 把其中的 SetVariable("journal_dir", 1), 行删掉
        import re as _re2
        m = _re2.search(
            r'(on\s+"show":\s*\n\s*action\s*\[)(.*?)(\])', c, _re2.S)
        if not m:
            return c
        head, mid, tail = m.group(1), m.group(2), m.group(3)
        # 从 mid 里删掉 SetVariable("journal_dir", 1), 那行（跨 CRLF）
        mid2 = _re2.sub(
            r'[ \t]*SetVariable\("journal_dir", 1\),[ \t]*\r?\n',
            '', mid, count=1)
        return c[:m.start(2)] + mid2 + c[m.end(2):]
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_f})
    print(f"[F] on show 删 journal_dir=1 -> rc={rc} (expect 1)")
    if not _ck("F", rc):
        print(out); print(err); ok_all = False

    # G. 翻页 timer 去掉 repeat True（2026-11-03 真因回退，应 rc=1）
    #    Ren'Py 8.5.3 `class Timer.event()`：`if not self.repeat: state.next_event = None`
    #    ⇒ 无 repeat 的 timer 只触发一次 ⇒ 第二次起永不复位 ⇒ 玩家翻页后卡死。
    def mut_g(c):
        # ⛔ 必须改**真实语句行**，不能直接 str.replace——docstring 里也有一份
        #    `timer 0.45 repeat True action [...]` 的引用文本（第 774 行），
        #    str.replace 会先改到文档里那一份 ⇒ 真实语句没变 ⇒ 门禁假绿。
        lines = c.splitlines(keepends=True)
        for i, ln in enumerate(lines):
            s = ln.strip()
            # ⚠️ 2026-12-10：原锚点写死 `timer 0.45`，实际语句已改为 0.10
            #   ⇒ 注入永远落空、G 场景假绿（实测 rc=0）。改为「任意数值延时」。
            m_t = re.match(r"(\s*timer\s+[\d.]+)\s+repeat\s+True\b", ln)
            if (m_t and "_journal_flip_timer_callback" in s
                    and not ln.strip().startswith("#")):
                lines[i] = ln.replace(m_t.group(0),
                                      m_t.group(1) + " (CTRL: repeat removed)", 1)
                break
        return "".join(lines)
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_g})
    print(f"[G] 翻页 timer 去掉 repeat True -> rc={rc} (expect 1)")
    if not _ck("G", rc):
        print(out); print(err); ok_all = False

    # H. 删掉 _journal_start_flip 入口的惰性自愈调用（判据 6 回退，应 rc=1）
    def mut_h(c):
        import re as _re3
        m = _re3.search(r"def _journal_start_flip\((.*?)\n(.*?)\n(?=    def |\n\ndef )",
                        c, _re3.S)
        if not m:
            return c
        body = m.group(2)
        new_body = body.replace("_journal_flip_selfheal()", "pass  # (CTRL: removed)")
        return c[:m.start(2)] + new_body + c[m.end(2):]
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_h})
    print(f"[H] start_flip 删惰性自愈 -> rc={rc} (expect 1)")
    if not _ck("H", rc):
        print(out); print(err); ok_all = False

    # I. 加回 threading.Timer 复位路径（判据 5 回退，应 rc=1）
    #    ⛔ 必须插成**可执行代码**（不是注释），否则 _code_only 会剥掉。
    def mut_i(c):
        anchor = "    def _journal_flip_timer_callback():"
        inject = ("    def _journal_ctrl_thread_reset():\n"
                  "        import threading as _ct\n"
                  "        _ct.Timer(0.45, lambda: None).start()\n\n")
        if anchor not in c:
            return c
        return c.replace(anchor, inject + anchor, 1)
    rc, out, err = mutate({"systems/notebook_3d.rpy": mut_i})
    print(f"[I] 加回 threading.Timer 路径 -> rc={rc} (expect 1)")
    if not _ck("I", rc):
        print(out); print(err); ok_all = False

    if ok_all:
        print()
        print("=== 对照件 9 场景全 PASS ===")
        sys.exit(0)
    else:
        print()
        print("=== 对照件有场景 FAIL，本器假绿风险 ===")
        sys.exit(1)


if __name__ == "__main__":
    main()
