# -*- coding: utf-8 -*-
"""
probe_scaffold.py —— 真机探针脚手架（2026-10-14 · 一次付清）
# 配套范式：`tools/label_trace_probe.py`（动态派发接线真机验收 · label_callbacks 轨迹取证，
#   看板 §七百六十三）——动态派发/分流类接线的新批次直接用它，⛔ 别再手写一次性驱动。

为什么存在（2026-10-14 实测账，见 MEMORY §G / 判据 35as）：
  · 每探针 `shutil.copytree(YYZA)` 实测 = **5,503 文件 / 1.41 GB / 5.7 s**（同卷、暖缓存）。
    ⚠️ 两个旧驱动里写的「(1.4GB, 约 1-3 分钟)」是复制粘贴的估值，⛔ 与实测不符。
  · 但 1.41 GB 是**每次**的瞬时占用（清场走回收站再翻一倍），而其中 **97.7% 体积**
    是探针**从不写**的资产（images 898.7 + audio 378.8 + fonts 66.9 + movie 65.9 MB）。
  · ⇒ 资产 4 目录走**硬链接**（4,118 文件 / 1,410 MB），只读写侧真拷贝（1,385 文件 / 33 MB）。
    实测：链接副本 3.2 s、额外磁盘 ≈33 MB。

🔴 硬链接铁律（本机实测，⛔ 不是推理）：硬链接共享 inode ⇒ **写副本 = 写真项目**。
   实测：`orig.rpy` 链接成 `copy.rpy`，写 `copy.rpy` 后 `orig` 内容变成 `'WRITTEN_VIA_COPY'`。
   ⇒ ① 只链接 `READONLY_DIRS`（资产目录）；
      ② `.rpy/.rpyc/.py/.pyc` **一律真拷贝**（哪怕它落在资产目录里）；
      ③ 跑前/跑后各取一次资产指纹，**不一致即 FAIL**（fail-closed，⛔ 不靠「Ren'Py 不会写资产」的推理）。

固化 35as 五坑：
   ① `label start` 不自动执行 ⇒ `inject_gate()` 在 `label start:` 下注入门控跳转（env + flag 双通道）。
   ② Ren'Py 无 `__file__` ⇒ 探针里用 `renpy.config.basedir`。
   ③ `basedir` = `…/YYZA`（脚本在 `game/` 下）⇒ 拼项目路径必须补 `game/`；本脚手架改为**生成时写入绝对路径**。
   ④ `renpy.get_registered_image_names` 不存在 ⇒ 用 `renpy.display.image.images`，key 是元组，须取 `[0]`。
   ⑤ 验证后必须删 `.rpy` + `.rpyc` + 移除 `main.rpy` 门控 ⇒ `clean()` 连副本一起删（副本本身即隔离）。

用法（新探针驱动）：
    from probe_scaffold import ProbeSandbox
    sb = ProbeSandbox("act14amb")
    sb.link_copy()                      # 链接副本
    sb.inject_probe(PROBE_RPY)          # 写 _act14amb_probe.rpy 并删 .rpyc（判据 7.20）
    sb.inject_gate(MAIN_GATE)           # label start: 后注入门控
    sb.lint()                           # 副本 lint（探针语法错会静默堵死启动）
    sb.run(env={"YYZA_ACT14AMB_PROBE": "1"})   # 真机 + 超时 + **自动关窗**（17j）
    sb.clean()                          # 清副本（硬链接删除安全）
    print(sb.report())                  # ≤30 行结论块（⛔ 不整读 Ren'Py stdout）

CLI：
    python tools/probe_scaffold.py selftest   # 沙箱自检（%TEMP% 迷你树，⛔ 不碰项目、不启动游戏）
    python tools/probe_scaffold.py bench      # 只测副本耗时/磁盘，不启动游戏
    python tools/probe_scaffold.py smoke      # 真机端到端（链接副本 + 资产可加载/可解码 + 自动关窗）
"""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
REAL = os.path.join(ROOT, "YYZA")

sys.path.insert(0, HERE)
import wb_io          # ★ 安全写盘（同时满足 tools/check_write_guard.py 的写后自检要求）

# 探针 lint 也必须进入全仓同一把 Ren'Py lint 互斥量：check_lint.py /
# check_char_dialogue_baseline.py 并行时，多个 renpy.exe 抢缓存会让 lint 统计区为空。
try:
    from check_lint import renpy_lint_mutex
except Exception:
    from contextlib import contextmanager

    @contextmanager
    def renpy_lint_mutex(timeout_ms=180000):
        yield

# 只读资产目录（相对 YYZA/game）：探针**绝不写** ⇒ 唯一允许硬链接的射程
READONLY_DIRS = ("images", "audio", "fonts", "movie")
# 代码类扩展名：哪怕落在资产目录里也**一律真拷贝**（Ren'Py 会写 .rpyc）
CODE_EXT = (".rpy", ".rpyc", ".py", ".pyc", ".rpym", ".rpymc")
# 副本里必须清掉的重编译/日志残留
SKIP_IN_COPY = (os.path.join("game", "bytecode"),)
SKIP_FILES = ("log.txt", "errors.txt", "traceback.txt")
# lint 坏关键字（探针语法错会**阻断启动**，必须先看这条）
LINT_BAD = ("Traceback", "SyntaxError", "IndentationError", "FATAL",
            "NameError", "expected statement", "duplicate")


def _raw_literal(path):
    """把 Windows 路径安全嵌进生成代码的 `r"…"` 里。
    ⚠️ 原始字符串里反斜杠**不做转义** ⇒ ⛔ 不能把 `\\` 变成 `\\\\`（旧写法会把路径弄坏）；
    只需保证无引号、结尾无反斜杠。"""
    assert '"' not in path and not path.endswith("\\"), "路径不可直接嵌入 raw 字面量：%s" % path
    return path


class ProbeSandbox(object):
    """一个探针沙箱：链接副本 → 注入 → lint → 真机 → 关窗 → 清场 → 结论块。"""

    def __init__(self, name, mode="link", real=None, sandbox_root=None,
                 timeout=420, keep=False):
        self.name = name
        self.mode = mode                      # "link" | "real"
        self.real = real or REAL
        self.game = os.path.join(self.real, "game")
        self.sandbox_root = sandbox_root or os.environ.get("TEMP", ROOT)
        self.copy = os.path.join(self.sandbox_root, "_st_" + name)
        self.timeout = timeout
        self.keep = keep
        self.log_path = os.path.join(HERE, "_%s_probe.log" % name)
        self.result = os.path.join(HERE, "_%s_probe_result.txt" % name)
        self.flag = os.path.join(HERE, "_%s_probe.flag" % name)
        self.report_path = os.path.join(HERE, "_%s_scaffold_report.txt" % name)
        # 运行账
        self.t_copy = None
        self.n_link = self.n_copy = self.n_fallback = 0
        self.bytes = 0
        self.fp_before = None
        self.fp_after = None
        self.fp_diff = []
        self.lint_ok = None
        self.lint_rc = None
        self.run_rc = None
        self.run_seconds = None
        self.killed = []
        self.cleaned = False
        self.notes = []

    # ------------------------------------------------------------ 基础
    def log(self, msg):
        line = "%s %s\n" % (time.strftime("%H:%M:%S"), msg)
        try:
            with io.open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass
        sys.stdout.write(line)

    def _is_readonly_asset(self, rel):
        """rel 形如 game\\images\\cg\\x.png —— 只读资产且非代码 ⇒ 可硬链接。"""
        parts = rel.replace("/", os.sep).split(os.sep)
        if len(parts) < 3 or parts[0] != "game" or parts[1] not in READONLY_DIRS:
            return False
        return not parts[-1].lower().endswith(CODE_EXT)

    def _hardlink_retry(self, src, dst, tries=5):
        """硬链接：瞬时、不占空间、不需管理员（判据同 test_check_glyph_surfaces.py:61）。
        ⚠️ 本机已实测 `shutil.copy2` 偶发 WinError 32（AV/索引瞬时持锁，见
        tools/ctrl_passage_blocks.py:67-70）⇒ 退避重试；仍失败由调用方**降级为真拷贝**。"""
        for i in range(tries):
            try:
                os.link(src, dst)
                return True
            except OSError:
                if os.path.exists(dst):
                    try:
                        os.remove(dst)
                    except OSError:
                        pass
                time.sleep(0.05 * (2 ** i))
        return False

    def _copy_retry(self, src, dst, tries=5):
        for i in range(tries):
            try:
                shutil.copy2(src, dst)
                return True
            except OSError:
                time.sleep(0.1 * (2 ** i))
        return False

    # ------------------------------------------------------------ 副本
    def _same_volume(self):
        """real 与 copy 是否同一逻辑卷（⛔ 否则硬链接不可用，须降级真拷贝）。

        ⚠️ 2026-10-15 体检修（selftest ⑨ 假绿）：原实现用
        os.path.splitdrive(os.path.abspath(p)) 取盘符——但 os.path.abspath 对
        **不存在的盘符**（如 Z:\\，本机无 Z:）会**丢盘符**、把路径当当前驱动相对路径处理
        （实测 abspath('Z:\\_st_x') = 'C:\\...\\Z\\_st_x'）⇒ splitdrive 恒得 'C:'，
        跨卷判定**永远 False 不出来**（selftest ⑨ 声称 Z: ≠ 项目卷却仍读 True＝假绿，
        真机降级分支实际从不触发）。⛔ 正解：直接对**原始字符串**做 splitdrive
        （splitdrive 对带 'X:\\' 头的字面量直接返 'X:'，不经 abspath），
        再与「盘符是否实存」结合判：目标盘符不存在 ⇒ 非同卷（降级 real）。
        """
        # ⚠️ splitdrive 对 'Z:\\_st_x'（无引号 Windows 反斜杠字面量）实测返 ('', 'Z\\_st_x')
        #    —— 它**不认**裸 `X:\` 头（只有 `X:/` 或 UNC 才认盘符）⇒ 须先补 `:\` 头再判。
        # ⚠️ 无盘符的相对路径 ⇒ 归当前系统卷（C:），⛔ 不得把「空串」当盘符比。
        rd = self.real[:1] + (":" if len(self.real) > 1 and self.real[1] == os.sep else "")
        cd = self.copy[:1] + (":" if len(self.copy) > 1 and self.copy[1] == os.sep else "")
        if not rd:
            rd = os.environ.get("SystemDrive", "C")
        if not cd:
            cd = os.environ.get("SystemDrive", "C")
        rd, cd = rd.strip(":").lower(), cd.strip(":").lower()
        # 目标盘符不存在（如 Z: 未挂载）⇒ 必非同卷，⛔ 不得走 link
        # （os.path.abspath 会对不存在盘符**丢盘符** ⇒ 旧实现假绿；GetDriveType 口径判存在性，
        #   ⛔ 不用 os.path.isdir：Windows 上它对外置/未挂载盘可能恒 True）。
        if cd and not self._drive_exists(cd):
            return False
        return rd == cd

    @staticmethod
    def _drive_exists(letter):
        """盘符（如 'z'／'c'）是否实存。Windows 用 GetDriveTypeW('X:')：
        3＝本地盘、4＝可移盘、5＝光驱 ⇒ 实存；1（UNKNOWN）／2（NETWORK）判不存在。
        ⚠️ 本机 ctypes 实测口径（2026-10-15 体检踩坑三连，⛔ 别用网上的写法）：
          · 必须声明 `argtypes=[c_wchar_p]`＋`restype=c_int`（不声明 ⇒ 默认按
            `c_int` 传参，Python 字符串被截断成 4 字节指针 ⇒ **恒返 1（UNKNOWN）假阴**）；
          · 入参必须是**带冒号**的 `'X:'`（本机实测：`'C'`⇒1、`b'C:'`⇒1，只有
            `'C:'`⇒3＝本地盘 对）。裸字母或 `X:\\` 头在本机 Python 3.14 下都返 1；
          · 跨卷判等时两边都做同样的 `letter.upper()`（⛔ 别只对一边做，
            否则 `c` vs `C:` 字符串永远比不等）。"""
        import ctypes
        if os.name != "nt" or not letter:
            return True
        fn = ctypes.windll.kernel32.GetDriveTypeW
        fn.argtypes = [ctypes.c_wchar_p]
        fn.restype = ctypes.c_int
        return fn(letter.upper() + ":") in (3, 4, 5)

    def link_copy(self):
        """建副本。mode=link：资产硬链接 + 只读写侧真拷贝；mode=real：全量 copytree（对账基线）。"""
        if os.path.isdir(self.copy):
            # ⚠️ 复用残留副本（崩溃残留 / `--keep` 留下）时**必须清易变文件**：
            #    否则副本里的旧 log.txt / errors.txt 会冒充本轮证据（log_tail 把它们打进结论块）。
            self.notes.append("复用残留副本（未重新建链，硬链接/真拷贝计数为 0）：%s" % self.copy)
            self.log("副本已存在 ⇒ 复用并清易变文件：%s" % self.copy)
            self._purge_volatile(include_persistent=True)
            return
        mode = self.mode
        if mode == "link" and not self._same_volume():
            mode = "real"
            self.mode = mode          # ⚠️ 结论块必须报「生效值」，⛔ 不是请求值
            self.notes.append("跨卷 ⇒ 硬链接不可用，已降级为真拷贝")
        t0 = time.time()
        if mode == "real":
            shutil.copytree(self.real, self.copy)
            self.n_copy = sum(len(fs) for _, _, fs in os.walk(self.real))
        else:
            for r, ds, fs in os.walk(self.real):
                rel = os.path.relpath(r, self.real)
                d = self.copy if rel == "." else os.path.join(self.copy, rel)
                if not os.path.isdir(d):
                    os.makedirs(d)
                for f in fs:
                    s = os.path.join(r, f)
                    relf = f if rel == "." else os.path.join(rel, f)
                    t = os.path.join(d, f)
                    if self._is_readonly_asset(relf):
                        if self._hardlink_retry(s, t):
                            self.n_link += 1
                        else:
                            self._copy_retry(s, t)
                            self.n_fallback += 1
                    else:
                        if not self._copy_retry(s, t):
                            raise RuntimeError("复制失败（重试 5 次）：%s" % s)
                        self.n_copy += 1
                    self.bytes += os.path.getsize(s)
        self.t_copy = time.time() - t0
        self._purge_volatile()
        self.log("副本就绪 mode=%s %.1fs 硬链接=%d 真拷贝=%d 降级=%d 体积=%.1fMB" % (
            mode, self.t_copy, self.n_link, self.n_copy, self.n_fallback,
            self.bytes / 2 ** 20))

    def _purge_volatile(self, include_persistent=False):
        """清副本里的易变残留：重编译缓存 ＋ Ren'Py 日志（⛔ 否则旧 log 冒充本轮证据）。
        include_persistent=True（＝**复用残留副本**的路径）额外清 `game/saves/persistent`：
        它带着上一轮（乃至真项目）的进度状态，⛔ 会把上一轮前提当本轮前提（2026-10-15 体检发现）。
        """
        for sub in SKIP_IN_COPY:
            p = os.path.join(self.copy, sub)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
        for f in SKIP_FILES:
            p = os.path.join(self.copy, f)
            if os.path.exists(p):
                os.remove(p)
        if include_persistent:
            p = os.path.join(self.copy, "game", "saves", "persistent")
            if os.path.exists(p):
                try:
                    os.remove(p)
                    self.notes.append("复用副本 ⇒ 已清旧 game/saves/persistent")
                except OSError as ex:
                    self.notes.append("旧 persistent 清除失败：%r" % (ex,))

    # ------------------------------------------------------------ 资产指纹（硬链接安全网）
    def fingerprint(self):
        """对 READONLY_DIRS 取 (相对路径 → size, mtime_ns) 指纹，返回 (dict, sha256[:12])。"""
        snap = {}
        for d in READONLY_DIRS:
            base = os.path.join(self.game, d)
            for r, _, fs in os.walk(base):
                for f in fs:
                    p = os.path.join(r, f)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    snap[os.path.relpath(p, self.game)] = (st.st_size, st.st_mtime_ns)
        h = hashlib.sha256()
        for k in sorted(snap):
            h.update(("%s|%d|%d\n" % (k, snap[k][0], snap[k][1])).encode("utf-8"))
        return snap, h.hexdigest()[:12]

    def fp_snapshot(self, tag):
        snap, digest = self.fingerprint()
        if tag == "before":
            self.fp_before = (snap, digest)
        else:
            self.fp_after = (snap, digest)
        return digest

    def fp_compare(self):
        """跑后比对：任何资产被改/删/增 ⇒ 记进 fp_diff（fail-closed）。"""
        if not (self.fp_before and self.fp_after):
            return []
        b, a = self.fp_before[0], self.fp_after[0]
        diff = []
        for k in sorted(set(b) | set(a)):
            if b.get(k) != a.get(k):
                diff.append(k)
        self.fp_diff = diff
        return diff

    # ------------------------------------------------------------ 注入
    def inject_probe(self, text, filename=None):
        """写探针 .rpy（**写后自检**：文件真存在且非空）＋删同名 .rpyc（判据 7.20）。"""
        fn = filename or ("_%s_probe.rpy" % self.name)
        p = os.path.join(self.copy, "game", fn)
        with io.open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\r\n", "\n").replace("\n", "\r\n"))
        assert os.path.exists(p) and os.path.getsize(p) > 0, "探针写盘自检失败：%s" % p
        pc = os.path.splitext(p)[0] + ".rpyc"     # ⚠️ 必须是 x.rpyc，⛔ 不是 x.rpy.rpyc
        if os.path.exists(pc):
            os.remove(pc)
        self.log("已写探针 %s（%d 字节，已删同名 .rpyc）" % (p, os.path.getsize(p)))
        return p

    def inject_gate(self, gate_text, anchor="label start:"):
        """在 `label start:` 下注入门控跳转（按原行尾 1:1 插入，⛔ 不改动其余行）。"""
        p = os.path.join(self.copy, "game", "main.rpy")
        if not os.path.exists(p):
            raise RuntimeError("副本里找不到 game/main.rpy：%s" % p)
        raw = io.open(p, "rb").read()
        eol = b"\r\n" if raw.count(b"\r\n") >= raw.count(b"\n") - raw.count(b"\r\n") else b"\n"
        text = raw.decode("utf-8")
        marker = gate_text.split("\n")[1].strip() if "\n" in gate_text else gate_text.strip()
        if marker and marker in text:
            self.log("main.rpy 门控已存在，跳过")
            return p
        a = anchor + eol.decode("ascii")
        if a not in text:
            raise RuntimeError("main.rpy 找不到 %r" % anchor)
        text = text.replace(a, a + gate_text.replace("\n", eol.decode("ascii")), 1)
        with io.open(p, "wb") as f:
            f.write(text.encode("utf-8"))
        pc = os.path.splitext(p)[0] + ".rpyc"      # ⚠️ main.rpyc；⛔ 不是 main.rpy.rpyc
        if os.path.exists(pc):
            os.remove(pc)
        self.log("已在 main.rpy 注入 %s 门控（并删同名 .rpyc）" % anchor)
        return p

    @staticmethod
    def make_gate(name, env_var, flag_path):
        """生成门控文本（env + flag 双通道，⛔ 单通道在 env 被清洗时会静默不触发）。"""
        return ('    if os.environ.get("%s") == "1" or os.path.exists(r"%s"):\n'
                '        jump _%s_probe_entry\n' % (env_var, flag_path, name))

    # ------------------------------------------------------------ lint
    def lint(self):
        self.log("副本 lint …")
        t0 = time.time()
        with renpy_lint_mutex():
            pr = subprocess.run([SDK, self.copy, "lint"], capture_output=True, timeout=900)
        out = pr.stdout.decode("utf-8", "replace") + pr.stderr.decode("utf-8", "replace")
        with io.open(os.path.join(self.copy, "_lint_probe.log"), "w",
                     encoding="utf-8", newline="") as f:
            f.write(out)
        bad = [k for k in LINT_BAD if k in out]
        rep = "lint report" in out.lower()
        self.lint_rc, self.lint_ok = pr.returncode, bool(rep and not bad)
        self.log("lint rc=%s %.1fs report=%s 坏关键字=%s" % (
            pr.returncode, time.time() - t0, rep, bad or "无"))
        return self.lint_ok

    # ------------------------------------------------------------ 真机 + 自动关窗（17j）
    def _kill_pids(self, pids):
        for pid in pids:
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                               capture_output=True, timeout=60)
            except Exception:
                pass

    @staticmethod
    def _cmdline_tokens(cmd):
        """按引号切词（⛔ 不用 PowerShell `-like` 通配：前缀相撞会误杀并发探针）。"""
        toks, cur, q = [], "", False
        for ch in cmd:
            if ch == '"':
                q = not q
                continue
            if ch.isspace() and not q:
                if cur:
                    toks.append(cur)
                    cur = ""
                continue
            cur += ch
        if cur:
            toks.append(cur)
        return toks

    def _cmdline_is_ours(self, cmd):
        """命令行里是否**恰好**以本副本目录为项目参数（等值比较，大小写不敏感）。"""
        target = os.path.normcase(os.path.normpath(self.copy))
        for t in self._cmdline_tokens(cmd):
            if os.path.normcase(os.path.normpath(t)) == target:
                return True
        return False

    def kill_leftovers(self):
        """扫命令行含副本路径的 renpy.exe 并强杀 ⇒ 「跑完必须自己关掉游戏窗口」（17j）。

        ⚠️ 2026-10-15 修：原实现用 PowerShell `-like '*<copy>*'`，**前缀相撞会误杀并发探针**
        （实测 `'...\\_st_p15music' -like '*...\\_st_p15*'` ⇒ True，会把 `_st_p15music` 的
        renpy.exe 当 `_st_p15` 的残留杀掉）⇒ 改为取回 `(pid, CommandLine)` 后在本进程里按
        「项目参数**等值**」判定，⛔ 不再依赖子串匹配。
        """
        if os.name != "nt":
            return []
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='renpy.exe'\" | "
              "ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }")
        try:
            pr = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                capture_output=True, timeout=90)
            out = pr.stdout.decode("utf-8", "replace")
        except Exception as ex:
            self.notes.append("关窗兜底查询异常 %r" % (ex,))
            return []
        pids = []
        for line in out.splitlines():
            line = line.strip()
            if "|" not in line:
                continue
            pid, _, cmd = line.partition("|")
            if pid.strip().isdigit() and self._cmdline_is_ours(cmd):
                pids.append(pid.strip())
        if pids:
            self._kill_pids(pids)
        return pids

    def run(self, env=None, timeout=None):
        """启动真机（⛔ 不 capture stdout——Ren'Py 全量日志会把上下文吃光）。
        超时/异常后：先按进程树 kill，再全库兜底扫副本路径并强杀。"""
        if not os.path.exists(self.flag):
            with io.open(self.flag, "w", encoding="utf-8", newline="") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        e = dict(os.environ)
        e["RENPY_SKIP_MAIN_MENU"] = "1"
        if env:
            e.update(env)
        t = timeout or self.timeout
        self.log("启动真机 renpy.exe %s run（超时 %ss；stdout 不 capture）" % (self.copy, t))
        t0 = time.time()
        p = subprocess.Popen([SDK, self.copy, "run"], env=e,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.run_rc = p.wait(timeout=t)
        except subprocess.TimeoutExpired:
            self.run_rc = "TIMEOUT(%ss)" % t
            self._kill_pids([p.pid])
            self.notes.append("超时被杀（探针未自杀退出）")
        self.run_seconds = time.time() - t0
        self.killed = self.kill_leftovers()
        self.log("真机退出 rc=%s %.1fs 自动关窗残留=%s" % (
            self.run_rc, self.run_seconds, self.killed or "无"))
        return self.run_rc

    def read_result(self, max_lines=40):
        if not os.path.exists(self.result):
            return None
        lines = io.open(self.result, encoding="utf-8", errors="replace").read().splitlines()
        return lines[:max_lines]

    def log_tail(self, n=6):
        for p in (os.path.join(self.copy, "log.txt"),
                  os.path.join(self.copy, "game", "log.txt")):
            if os.path.exists(p):
                try:
                    lines = io.open(p, encoding="utf-8", errors="replace").read().splitlines()
                    return lines[-n:]
                except Exception:
                    return None
        return None

    # ------------------------------------------------------------ 清场
    def clean(self):
        """删副本（硬链接删除安全：只减 inode 引用计数，⛔ 不动真实项目）。"""
        if os.path.isdir(self.copy):
            for _ in range(3):
                shutil.rmtree(self.copy, ignore_errors=True)
                if not os.path.isdir(self.copy):
                    break
                time.sleep(0.4)
            if os.path.isdir(self.copy):
                stale = self.copy + "_stale_%s" % time.strftime("%Y%m%d%H%M%S")
                try:
                    os.rename(self.copy, stale)
                    self.notes.append("rmtree 失败 ⇒ 改名让路：%s" % stale)
                except OSError as ex:
                    # ⚠️ 2026-10-15 修：原实现让 PermissionError 穿出 clean()，导致 smoke()
                    #    在 run() 之后崩掉 ⇒ 无 report / 无 verdict / 无 save_report，只剩 traceback
                    #    ＋ 带硬链接的残留副本。清场失败必须**记 note 返回**，⛔ 不许抛。
                    self.notes.append("rmtree 与改名均失败（副本残留，请手工清）：%r：%s" % (ex, self.copy))
        self.cleaned = not os.path.isdir(self.copy)
        self.log("清场完成 cleaned=%s" % self.cleaned)
        return self.cleaned

    def purge(self):
        for p in (self.log_path, self.result, self.flag):
            if os.path.exists(p) and not self.keep:
                os.remove(p)

    # ------------------------------------------------------------ 结论块（≤30 行）
    def report(self):
        L = []
        L.append("=== [%s] 探针脚手架结论块 ===" % self.name)
        L.append("副本      : mode=%s %.1fs｜硬链接 %d ＋ 真拷贝 %d（降级 %d）｜体积 %.1fMB" % (
            self.mode, self.t_copy or 0, self.n_link, self.n_copy, self.n_fallback,
            self.bytes / 2 ** 20))
        if self.fp_before and self.fp_after:
            L.append("资产指纹  : %s(%d 项) → %s  %s" % (
                self.fp_before[1], len(self.fp_before[0]), self.fp_after[1],
                "一致 ✅" if not self.fp_diff else "❌ 变了 %d 个：%s" % (
                    len(self.fp_diff), self.fp_diff[:3])))
        else:
            L.append("资产指纹  : 未取（⚠️ 硬链接模式下必须取）")
        if self.lint_ok is not None:
            L.append("lint      : rc=%s report=%s %s" % (
                self.lint_rc, self.lint_ok, "✅" if self.lint_ok else "❌"))
        if self.run_rc is not None:
            L.append("真机      : rc=%s %.1fs｜自动关窗残留=%s" % (
                self.run_rc, self.run_seconds or 0, self.killed or "无 ✅"))
        res = self.read_result(30)
        if res is None:
            L.append("探针结果  : ❌ 无结果文件 %s" % os.path.basename(self.result))
        else:
            for ln in res[:14]:
                L.append("  " + ln)
            if len(res) > 14:
                L.append("  …另 %d 行（完整见 %s）" % (len(res) - 14,
                                                      os.path.basename(self.result)))
        tail = self.log_tail(4)
        if tail:
            L.append("Ren'Py 日志末 4 行:")
            for ln in tail:
                L.append("  " + ln[:120])
        L.append("清场      : %s%s" % (
            "已删除 ✅" if self.cleaned else "⚠️ 保留在 " + self.copy,
            "（--keep）" if self.keep else ""))
        for n in self.notes:
            L.append("备注      : " + n)
        if len(L) > 30:
            L = L[:29] + ["…（结论块超 30 行已截断）"]
        return "\n".join(L)

    def save_report(self, text):
        wb_io.write_checked(self.report_path, text + "\n", "\n",
                            backup_tag="scaffold", must_contain=("探针脚手架结论块",))
        return self.report_path

    # ------------------------------------------------------------ 总判定
    def verdict(self):
        if not self.cleaned and not self.keep:
            return False
        if self.mode == "link" and not (self.fp_before and self.fp_after):
            # ⚠️ 2026-10-15 修（fail-closed）：硬链接模式下资产与真项目**共享 inode**，
            #    没有跑前/跑后指纹 ⇒ 「写副本＝写真项目」这条护栏完全缺席 ⇒ ⛔ 不许判 PASS。
            return False
        if self.lint_ok is False:
            return False
        if self.run_rc != 0:
            return False
        if self.fp_diff:
            return False
        res = self.read_result(60)
        if not res or not any("VERDICT: PASS" in x for x in res):
            return False
        return True

    def reset(self):
        """跑前清场：副本 ＋ 上次的 log/result/flag。
        ⚠️ 残留是「17 假红」一类事故的源头（旧副本/旧结果会让本轮结论串味）。"""
        self.clean()
        for p in (self.log_path, self.result, self.flag):
            if os.path.exists(p):
                os.remove(p)


# ================================================================== smoke 探针模板
# ⛔ 生成时写入**绝对路径**（规避 35as ③「basedir 下还要补 game/」的拼路径坑）
SMOKE_PROBE = '''# -*- coding: utf-8 -*-
# _smoke_probe.rpy —— 由 tools/probe_scaffold.py 生成 · 真机端到端自检
# 跑完由 clean() 连同副本一起删除（⛔ 不在真实项目留 .rpy/.rpyc，合 35as ⑤）
init python:
    import os
    import time

init python:
    _smk_result = r"__RESULT__"
    _smk_assets = __ASSETS__
    _smk_images = __IMAGES__
    _smk_armed = os.environ.get("YYZA_PROBE_SMOKE") == "1" or os.path.exists(r"__FLAG__")

    def _smk_w(msg):
        try:
            with open(_smk_result, "a", encoding="utf-8") as f:
                f.write(msg + "\\n")
                f.flush()
        except Exception:
            pass

    def _smk_go():
        _smk_w("# PROBE_SMOKE 真机结果 %s armed=%s" % (time.strftime("%H:%M:%S"), _smk_armed))
        ok = True
        for rel in _smk_assets:
            try:
                r = renpy.loadable(rel)
            except Exception as e:
                r = "EXC %r" % (e,)
            if r is not True:
                ok = False
            _smk_w("loadable %s = %s" % (rel, r))
        for rel in _smk_images:
            try:
                try:
                    d = renpy.displayable(rel)
                    how = "displayable"
                except Exception:
                    d = renpy.display.im.Image(rel)
                    how = "im.Image"
                rend = renpy.render(d, 64, 64, 0.0, 0.0)
                sz = rend.get_size()
                _smk_w("render %s = %s via %s" % (rel, sz, how))
                if not (sz and sz[0] > 0 and sz[1] > 0):
                    ok = False
            except Exception as e:
                ok = False
                _smk_w("render %s EXC %r" % (rel, e))
        try:
            keys = list(renpy.display.image.images.keys())
            names = sorted(str(k[0]) for k in keys if isinstance(k, tuple))
            _smk_w("images_registry = %d 项 例=%s" % (len(keys), names[:3]))
        except Exception as e:
            _smk_w("images_registry EXC %r" % (e,))
        _smk_w("basedir = %s" % renpy.config.basedir)
        _smk_w("=== VERDICT: %s ===" % ("PASS" if ok else "FAIL"))
        try:
            renpy.quit()
            renpy.quit()
        except Exception:
            pass

label _smoke_probe_entry:
    $ _smk_go()
    return
'''


def _sample(subdirs, exts, n, prefer=()):
    """从真实项目抽样若干资产（相对 game/ 的 POSIX 相对路径，供 renpy.loadable 用）。"""
    base = os.path.join(REAL, "game")
    found = []
    for d in subdirs:
        root = os.path.join(base, d)
        if not os.path.isdir(root):
            continue
        for r, _, fs in os.walk(root):
            for f in sorted(fs):
                if f.lower().endswith(tuple(exts)):
                    rel = os.path.join(d, os.path.relpath(os.path.join(r, f), root))
                    found.append(rel.replace(os.sep, "/"))
    out = []
    for key in prefer:                       # 先满足偏好（如 cg / bg 各一）
        for p in found:
            if key in p.replace("\\", "/") and p not in out:
                out.append(p)
                break
    for p in found:
        if p not in out:
            out.append(p)
    return out[:n]


# ================================================================== selftest（⛔ 不碰项目、不启动游戏）
def _w(path, data):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(path, "wb") as f:
        f.write(data)


def _r(path):
    return io.open(path, "rb").read()


def selftest():
    """在 %TEMP% 的**迷你树**上验证脚手架自身：硬链接语义／穿透防护道／指纹阳性对照／降级路径／清场不伤真项目。"""
    tmp = os.path.join(os.environ.get("TEMP", ROOT), "_probe_scaffold_st_%d" % os.getpid())
    mini = os.path.join(tmp, "YYZA")
    shutil.rmtree(tmp, ignore_errors=True)
    # 迷你树：4 个只读资产目录 + 代码侧；并故意在资产目录里塞一个 .rpy（必须真拷贝）
    _w(os.path.join(mini, "game", "images", "cg", "a.png"), b"\x89PNG\r\n\x1a\n" + b"a" * 64)
    _w(os.path.join(mini, "game", "images", "trap.rpy"), b"label trap_probe:\n    return\n")
    _w(os.path.join(mini, "game", "audio", "bgm", "b.ogg"), b"OggS" + b"b" * 128)
    _w(os.path.join(mini, "game", "fonts", "f.ttf"), b"\x00\x01\x00\x00" + b"f" * 32)
    _w(os.path.join(mini, "game", "movie", "m.webm"), b"\x1a\x45\xdf\xa3" + b"m" * 32)
    _w(os.path.join(mini, "game", "script", "s.rpy"), b"label s_zz:\n    return\n")
    _w(os.path.join(mini, "game", "main.rpy"), b"label start:\r\n    pass\r\n")
    n_mini = sum(len(fs) for _, _, fs in os.walk(mini))

    C = []                        # (名称, 通过?, 证据)
    sb = ProbeSandbox("selftest", mode="link", real=mini, sandbox_root=tmp)
    sb.fp_snapshot("before")
    sb.link_copy()
    sb.fp_snapshot("after")
    cp = sb.copy

    def rel(*p):
        return os.path.join(cp, *p)

    # ① 硬链接语义：资产共享 inode（nlink=2）
    s1, s2 = os.stat(os.path.join(mini, "game", "images", "cg", "a.png")), \
        os.stat(rel("game", "images", "cg", "a.png"))
    C.append(("① 资产=硬链接（同 inode / nlink=2）",
              s1.st_ino == s2.st_ino and s2.st_nlink == 2,
              "ino %s==%s nlink=%s" % (s1.st_ino, s2.st_ino, s2.st_nlink)))

    # ② 防护道：资产目录里的 .rpy **不得**被硬链接
    t = os.stat(rel("game", "images", "trap.rpy"))
    C.append(("② 资产目录内的 .rpy 强制真拷贝（nlink=1）", t.st_nlink == 1,
              "nlink=%s" % t.st_nlink))

    # ③ 写副本代码文件**不**穿透真项目（真拷贝）
    with io.open(rel("game", "script", "s.rpy"), "ab") as f:
        f.write(b"# touched\n")
    C.append(("③ 写副本 .rpy 不穿透源文件",
              _r(os.path.join(mini, "game", "script", "s.rpy")).endswith(b"return\n"),
              "源文件仍以 return\\n 结尾"))

    # ④+⑤ 指纹阳性对照：写**硬链接**资产必然穿透 ⇒ 指纹必须变红（证明护栏真的能报警）
    with io.open(rel("game", "images", "cg", "a.png"), "ab") as f:
        f.write(b"PENETRATED")
    sb.fp_snapshot("after")              # ⚠️ 必须**写后**重新取指纹，否则比的是写之前（假绿）
    diff = sb.fp_compare()
    C.append(("④ 硬链接写副本确实穿透源文件（护栏存在的前提）",
              _r(os.path.join(mini, "game", "images", "cg", "a.png")).endswith(b"PENETRATED"),
              "源 a.png 已被改写"))
    C.append(("⑤ 资产指纹阳性对照：跑后必须变红", bool(diff),
              ("检出 %d 项：%s" % (len(diff), diff[:2])) if diff else "⛔ 未检出（护栏失效）"))

    # ⑥ 注入：写探针 + 删同名 .rpyc（判据 7.20；⛔ 命名必须是 x.rpyc，不是 x.rpy.rpyc）
    _w(rel("game", "_selftest_probe.rpyc"), b"stale")
    sb.inject_probe("label _selftest_probe_entry:\n    return\n", "_selftest_probe.rpy")
    C.append(("⑥ 注入探针并删除同名 .rpyc（x.rpyc 命名）",
              os.path.exists(rel("game", "_selftest_probe.rpy"))
              and not os.path.exists(rel("game", "_selftest_probe.rpyc")),
              "探针 %d 字节；.rpyc 存在=%s（必须 False）" % (
                  os.path.getsize(rel("game", "_selftest_probe.rpy")),
                  os.path.exists(rel("game", "_selftest_probe.rpyc")))))

    # ⑦ 门控注入：只在 label start: 之后加行，行尾保持 CRLF，行数增量=门控行数，并删掉的 stale main.rpyc
    _w(rel("game", "main.rpyc"), b"stale-bytecode")
    raw0 = _r(rel("game", "main.rpy"))
    gate = ProbeSandbox.make_gate("selftest", "YYZA_PROBE_SELFTEST", sb.flag)
    sb.inject_gate(gate)
    raw1 = _r(rel("game", "main.rpy"))
    C.append(("⑦ 门控注入保持 CRLF＋删 stale main.rpyc",
              b"\r\n    if os.environ.get(\"YYZA_PROBE_SELFTEST\")" in raw1
              and raw1.count(b"\r\n") == raw0.count(b"\r\n") + gate.count("\n")
              and b"\r\n\r\n" not in raw1 and b"\n\n" not in raw1
              and not os.path.exists(rel("game", "main.rpyc")),
              "CRLF %d→%d，裸 LF 增量 0，main.rpyc 存在=%s" % (
                  raw0.count(b"\r\n"), raw1.count(b"\r\n"),
                  os.path.exists(rel("game", "main.rpyc")))))

    # ⑧ 降级路径：os.link 全失败 ⇒ 回落真拷贝，不劣化（内容相同、nlink=1）
    sb2 = ProbeSandbox("selftest2", mode="link", real=mini, sandbox_root=tmp)
    sb2._hardlink_retry = lambda s, d, tries=5: False
    sb2.link_copy()
    p2 = os.path.join(sb2.copy, "game", "audio", "bgm", "b.ogg")
    C.append(("⑧ 硬链接失败 ⇒ 降级真拷贝（内容一致 nlink=1）",
              sb2.n_fallback >= 1 and os.stat(p2).st_nlink == 1
              and _r(p2) == _r(os.path.join(mini, "game", "audio", "bgm", "b.ogg")),
              "降级 %d 个文件" % sb2.n_fallback))
    C.append(("⑨ 跨卷判定（Z: 目标盘符不存在 ⇒ 应降级 real；⛔ 旧实现 abspath 丢盘符假绿）",
              not ProbeSandbox("x", real=mini, sandbox_root="Z:\\_st_x")._same_volume(),
              "GetDriveTypeW('Z:') 实存口径＋盘符字面比对"))

    # ⑩ 清场：删副本不伤真项目
    before_n = sum(len(fs) for _, _, fs in os.walk(mini))
    sb.clean()
    sb2.clean()
    after_n = sum(len(fs) for _, _, fs in os.walk(mini))
    C.append(("⑩ 删硬链接副本不伤真项目（迷你树文件数不变）",
              not os.path.isdir(cp) and before_n == after_n == n_mini,
              "迷你树 %d 文件，清场后仍 %d" % (n_mini, after_n)))

    # ⑪ 体检修（2026-10-15 · fail-closed）：硬链接模式**没取过资产指纹** ⇒ ⛔ 不许判 PASS
    sb3 = ProbeSandbox("selftest3", mode="link", real=mini, sandbox_root=tmp)
    sb3.link_copy()
    sb3.cleaned, sb3.lint_ok, sb3.lint_rc, sb3.run_rc = True, True, 0, 0
    _w(sb3.result, b"=== VERDICT: PASS ===\n")
    v_no_fp = sb3.verdict()
    sb3.fp_snapshot("before")
    sb3.fp_snapshot("after")
    v_with_fp = sb3.verdict()
    C.append(("⑪ 硬链接模式无指纹 ⇒ verdict False（fail-closed）", v_no_fp is False,
              "无指纹 verdict=%s（必须 False）" % v_no_fp))
    C.append(("⑪ 补上跑前/跑后指纹 ⇒ 同一谓词转 True（阳性对照：确实以指纹为条件）",
              v_with_fp is True, "补指纹后 verdict=%s（必须 True）" % v_with_fp))

    # ⑫ 体检修：复用残留副本时必须清易变文件（旧 log.txt/saves ⛔ 不得被当本轮证据）
    sb4 = ProbeSandbox("selftest4", mode="link", real=mini, sandbox_root=tmp)
    sb4.link_copy()
    _w(os.path.join(sb4.copy, "log.txt"), b"OLD LOG FROM PREVIOUS RUN\n")
    _w(os.path.join(sb4.copy, "game", "saves", "persistent"), b"OLD-PERSISTENT")
    sb4.link_copy()
    C.append(("⑫ 复用残留副本时清掉旧 log.txt / saves/persistent", 
              not os.path.exists(os.path.join(sb4.copy, "log.txt"))
              and not os.path.exists(os.path.join(sb4.copy, "game", "saves", "persistent")),
              "log.txt 存在=%s；persistent 存在=%s；notes=%s" % (
                  os.path.exists(os.path.join(sb4.copy, "log.txt")),
                  os.path.exists(os.path.join(sb4.copy, "game", "saves", "persistent")),
                  sb4.notes[:1])))

    # ⑬ 体检修：副本被占用时 clean() ⛔ 不得抛异常（原实现让 WinError 5 穿出 ⇒ smoke 崩在 run 之后）
    sb5 = ProbeSandbox("selftest5", mode="link", real=mini, sandbox_root=tmp)
    sb5.link_copy()
    fh = io.open(os.path.join(sb5.copy, "game", "images", "cg", "a.png"), "rb")
    raised = None
    try:
        try:
            sb5.clean()
        except Exception as ex:      # noqa: BLE001 —— 本断言就是「⛔ 不许抛」
            raised = ex
    finally:
        fh.close()
    C.append(("⑬ 副本被占用时 clean() 不抛异常（记 note、cleaned=False）",
              raised is None and sb5.cleaned is False and bool(sb5.notes),
              "异常=%r；cleaned=%s；notes=%s" % (raised, sb5.cleaned, sb5.notes[:1])))
    sb3.clean()
    sb4.clean()
    sb5.clean()                       # 放开句柄后再清一次（收尾）

    print("=== probe_scaffold selftest（迷你树 @ %s）===" % tmp)
    bad = 0
    for name, ok, ev in C:
        print("  %s %s —— %s" % ("✅" if ok else "❌", name, ev))
        bad += 0 if ok else 1
    print("  —— %d/%d 通过 ⇒ %s" % (len(C) - bad, len(C), "SELFTEST PASS" if not bad else "SELFTEST FAIL"))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if not bad else 1


# ================================================================== bench（只测副本成本，不启动游戏）
def bench(mode=None, keep=False):
    modes = ["link", "real"] if mode is None else [mode]
    print("=== probe_scaffold bench（⛔ 不启动游戏）===")
    results = {}
    for m in modes:
        sb = ProbeSandbox("bench_" + m, mode=m, keep=keep)
        sb.clean()
        sb.fp_snapshot("before")
        t0 = time.time()
        sb.link_copy()
        wall = time.time() - t0
        sb.fp_snapshot("after")
        diff = sb.fp_compare()
        extra = nlink_files = 0
        total = 0
        for r, _, fs in os.walk(sb.copy):
            for f in fs:
                p = os.path.join(r, f)
                st = os.stat(p)
                total += st.st_size
                if st.st_nlink > 1:
                    nlink_files += 1
                else:
                    extra += st.st_size
        results[m] = (sb.t_copy, total / 2 ** 20, extra / 2 ** 20, nlink_files, sb.n_copy,
                      sb.n_fallback, diff, wall)
        print("  %-5s 复制 %.1fs｜逻辑体积 %.1fMB｜**真实额外磁盘 %.1fMB**｜硬链接 %d ＋ 真拷贝 %d"
              "（降级 %d）｜指纹差异 %d" % (m, sb.t_copy, total / 2 ** 20, extra / 2 ** 20,
                                        nlink_files, sb.n_copy, sb.n_fallback, len(diff)))
        if not keep:
            sb.clean()
    if len(modes) == 2:
        a, b = results["real"], results["link"]
        print("  对账：时间 %.1fs → %.1fs｜额外磁盘 %.1fMB → %.1fMB（降 %.0f%%）" % (
            a[0], b[0], a[2], b[2], (1 - b[2] / a[2]) * 100 if a[2] else 0))
    return 0


# ================================================================== smoke（真机端到端）
def smoke(mode="link", keep=False, timeout=420):
    sb = ProbeSandbox("smoke", mode=mode, timeout=timeout, keep=keep)
    sb.reset()
    imgs = _sample(("images",), (".png", ".jpg", ".jpeg", ".webp"), 2, prefer=("/cg/", "/bg/"))
    auds = _sample(("audio",), (".ogg", ".mp3", ".flac", ".wav"), 1)
    movs = _sample(("movie",), (".webm", ".mp4"), 1)
    fnts = _sample(("fonts",), (".ttf", ".otf"), 1)
    assets = imgs + auds + movs + fnts
    print("=== probe_scaffold smoke（真机端到端；抽样资产 %d 个）===" % len(assets))
    sb.fp_snapshot("before")
    sb.link_copy()
    probe = (SMOKE_PROBE
             .replace("__RESULT__", _raw_literal(sb.result))
             .replace("__FLAG__", _raw_literal(sb.flag))
             .replace("__ASSETS__", repr(assets))
             .replace("__IMAGES__", repr(imgs)))
    sb.inject_probe(probe, "_smoke_probe.rpy")
    sb.inject_gate(ProbeSandbox.make_gate("smoke", "YYZA_PROBE_SMOKE", sb.flag))
    if sb.lint():
        sb.run(env={"YYZA_PROBE_SMOKE": "1"})
    else:
        sb.notes.append("lint 未通过 ⇒ 不启动真机（探针语法错会静默堵死启动）")
    sb.fp_snapshot("after")
    sb.fp_compare()
    sb.clean()
    text = sb.report()
    print(text)
    ok = sb.verdict()
    print("  —— 总判定：%s" % ("PASS ✅" if ok else "FAIL ❌"))
    sb.save_report(text + "\n总判定: %s" % ("PASS" if ok else "FAIL"))
    print("  报告落盘：%s" % sb.report_path)
    sb.purge()
    return 0 if ok else 1


# ================================================================== CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="真机探针脚手架：链接副本 + 资产指纹护栏 + 自动关窗（17j）")
    ap.add_argument("cmd", choices=["selftest", "bench", "smoke"])
    ap.add_argument("--real", action="store_true",
                    help="用全量 copytree 作对账基线（⛔ 慢、占 1.4GB；仅 bench 有意义）")
    ap.add_argument("--keep", action="store_true", help="保留副本与产物（默认全清）")
    ap.add_argument("--timeout", type=int, default=420, help="真机超时秒数（默认 420）")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "bench":
        return bench("real" if a.real else None, a.keep)
    return smoke("real" if a.real else "link", a.keep, a.timeout)


if __name__ == "__main__":
    sys.exit(main())
