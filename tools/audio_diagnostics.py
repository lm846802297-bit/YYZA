# -*- coding: utf-8 -*-
"""
《有翼之暗》音频资产诊断 v2.0（2026-10-25 · ffmpeg 全库版）
=============================================================================
v1.0 只能诊断 wav（当时本机无 ffmpeg/vorbis 解码器）。v2.0 起改为**走 ffmpeg 的
全库诊断**：用 EBU R128（ebur128 滤镜）测每个资产的集成响度 LUFS、真峰值 dBTP、
时长，后缀覆盖 .ogg/.mp3/.wav/.flac，并按族（voice/bgm/sfx/ambience/other）统计
min/中位/max/极差；新增 `--loudness-gate` 门禁模式（族内响度落差超阈值 ⇒ rc=1）。

用法：
  python tools/audio_diagnostics.py                      # 全库诊断 + 试听合辑（原默认行为）
  python tools/audio_diagnostics.py --no-bundle           # 全库诊断，不生成合辑（推荐日常）
  python tools/audio_diagnostics.py --loudness-gate       # 只跑「响度落差异常」门禁
  python tools/audio_diagnostics.py --loudness-gate --spread-threshold bgm=10,sfx=25
  python tools/audio_diagnostics.py --verbose --csv outputs/loudness.csv

退出码（全项目统一）：0=通过 / 1=有候选或违规 / 2=没查到或仅提示 / 3=环境不满足
  · --loudness-gate：0=各族极差都在阈值内；1=有族超阈值（逐条点名）；2=没扫到音频；3=找不到 ffmpeg
  · 默认模式：0=无 WARN；1=有 WARN（沿用 v1.0 的 wav 电平/接缝规则）；3=找不到 ffmpeg

ffmpeg 定位顺序（判据 35st：缺依赖 ⛔ 不当违规，一律 rc=3）：
  ① `--ffmpeg <path>` 显式指定（⛔ 不回落）或环境变量 YYZA_FFMPEG
  ② vendor 绝对路径 C:\\yyza_vendor\\ffmpeg-master-latest-win64-gpl\\bin\\ffmpeg.exe
  ③ PATH 查找
  都没有 ⇒ rc=3 并打印补齐提示。

输出：
  · 报告 docs/03_质检与审计/_audio_diagnostics_latest.md（默认模式；--loudness-gate ⛔ 不写）
  · 测量缓存 outputs/_audio_loudness_cache.json（已 gitignore；按 size+mtime+ffmpeg 指纹
    失效；--refresh 强制重测）。冷跑 680 文件约 30~60s，热跑 <1s。

口径说明：v1.0 的「近似 LUFS」（单级 150Hz 高通、误差约 ±2 LU）保留在 wav 明细表里做
横向对照；「全库响度」段的 LUFS 一律是 EBU R128 集成响度（ffmpeg ebur128，带 -10 LU
相对门限），dBTP 为真峰值（4x 过采样）。两者⛔ 不可混用比较。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
import math
import wave
import struct
import datetime
import json
import re
import shutil
import subprocess
import concurrent.futures as _cf

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:                                     # 写盘统一走 wb_io（写盘三段式 + 备份轮转 + 行尾校验）
    import wb_io
except Exception:                        # 兜底：wb_io 缺失时退化为原子写（⛔ 不静默丢报告）
    wb_io = None

ROOT = os.path.dirname(HERE)
AUDIO_ROOT = os.path.join(ROOT, "YYZA", "game", "audio")
SFX_DIR = os.path.join(AUDIO_ROOT, "sfx")
OUT_DIR = os.path.join(ROOT, "outputs")
REPORT = os.path.join(ROOT, "docs", "03_质检与审计", "_audio_diagnostics_latest.md")
CACHE_PATH = os.path.join(OUT_DIR, "_audio_loudness_cache.json")
BACKUP_TAG = "audiodiagffmpeg20261025"

# ---- ffmpeg 定位 ----------------------------------------------------------
FFMPEG_ENV = "YYZA_FFMPEG"
VENDOR_FFMPEG = r"C:\yyza_vendor\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"

# ---- 全库响度扫描 ---------------------------------------------------------
AUDIO_EXTS = (".ogg", ".mp3", ".wav", ".flac")
FAMILIES = ("voice", "bgm", "sfx", "ambience", "other")
UNMEASURABLE_LUFS = -69.0        # 低于此视为「近静音/过短」不可测（ebur128 门限附近）
TP_RED_DBTP = 0.0                # 真峰值 >0 dBTP ＝ 已越满刻度（本轮只报不改）
MEASURE_TIMEOUT_S = 180

# 「响度落差异常」门禁阈值（dB）＝各族「最响 - 最轻」集内极差的上限。
# 依据（2026-10-25 实测基线，680 文件）：
#   voice 577 个中位 -18.0 LUFS、极差 **7.9 dB** ⇒ 阈值 12 dB，留 ~4 dB 余量才报红；
#   bgm   42 个中位 -18.2 LUFS、极差 **24.4 dB** ⇒ 阈值 12 dB（**当前必红，本轮不重修音频
#          ⇒ 这是预期红**，登记表按「已知红/候选」处理；等重混后再收窄）；
#   sfx   53 个中位 -20.2 LUFS、极差 **34.7 dB** ⇒ 阈值 30 dB（只剩 4.7 dB 余量，脚本
#         张力音/UI 弱音本就该拉开，30 dB 是「明显离谱」线；本轮同样已知红）；
#   ambience 5 个中位 -27.1 LUFS（样本太少，30 dB 只防极端，不代表已通过听感）；
#   other  3 个（样张级条目）同样 30 dB。
# ⚠️ 阈值只锁「族内相对落差」，⛔ 不判绝对电平是否好听——绝对目标 LUFS 另见报告建议增益。
DEFAULT_SPREAD_DB = {
    "voice": 12.0,
    "bgm": 12.0,
    "sfx": 30.0,
    "ambience": 30.0,
    "other": 30.0,
}

# ---- 运行时音量系数（门禁判「玩家实际听到」，⛔ 不判原始文件）----------------
AUDIO_LEVEL_PATH = os.path.join(ROOT, "YYZA", "game", "data", "audio_levels.rpy")
_LEVEL_CACHE = {}

# 「设计性近无声」SFX 白名单：故意做得极轻的条目，⛔ 不参与族内极差判定。
# 依据（2026-11-19 实测）：
#   · sfx_bird.wav 124.5s —— 远景鸟鸣长音（床垫，不是点状音效），-45.8 LUFS
#   · sfx_water_drop.ogg 16.8s —— 水珠回声垫底，-44.2 LUFS
#   · sfx_breath_thin.wav —— audio_map.rpy 明注「近不可闻」；MEMORY_DETAIL §35uc
#     明令「近不可闻的参数 ⛔ 不能被同族归一化抬起来」（抬了会盖住台词）
DESIGN_QUIET_SFX = (
    "sfx/sfx_bird.wav",
    "sfx/sfx_water_drop.ogg",
    "sfx/sfx_breath_thin.wav",
)


def load_audio_levels():
    """解析 data/audio_levels.rpy 的 AUDIO_LEVEL（播放时乘的 relative_volume）。"""
    if _LEVEL_CACHE:
        return _LEVEL_CACHE
    try:
        text = open(AUDIO_LEVEL_PATH, encoding="utf-8").read()
    except Exception:                    # 表缺失 ⇒ 全按 1.0（⛔ 不影响门禁可用性）
        return _LEVEL_CACHE
    for m in re.finditer(r'"audio/([^"]+)"\s*:\s*([0-9.]+)', text):
        _LEVEL_CACHE["audio/" + m.group(1)] = float(m.group(2))
    return _LEVEL_CACHE


def effective_lufs(rel, lufs):
    """原始 LUFS → 玩家实际听到的 LUFS（叠加播放系数）。"""
    if lufs is None:
        return None
    coeff = load_audio_levels().get("audio/" + rel.replace("\\", "/"), 1.0) or 1.0
    return lufs + 20.0 * math.log10(coeff)

RE_LUFS = re.compile(r"I:\s+(-?(?:\d+(?:\.\d+)?|inf))\s+LUFS")
RE_TP = re.compile(r"Peak:\s+(-?(?:\d+(?:\.\d+)?|inf))\s+dBFS")
RE_DUR = re.compile(r"Duration:\s+(\d+):(\d\d):(\d\d(?:\.\d+)?)")

# 分类元数据：用于分组展示与合辑排序（v1.0 原样保留）
ORDER = [
    ("UI 音", "sfx_click.wav", "按钮点击"),
    ("UI 音", "sfx_hover.wav", "菜单悬停"),
    ("UI 音", "sfx_chapter_start.wav", "章节开始提示"),
    ("UI 音", "sfx_ending_reveal.wav", "结局揭示"),
    ("剧情 SFX", "sfx_slash.wav", "斩撃"),
    ("剧情 SFX", "sfx_blood.wav", "血液"),
    ("剧情 SFX", "sfx_blood_drop.wav", "血滴"),
    ("剧情 SFX", "sfx_blood_splash.wav", "血溅"),
    ("剧情 SFX", "sfx_chain.wav", "铁链"),
    ("剧情 SFX", "sfx_candle.wav", "蜡烛火苗"),
    ("剧情 SFX", "sfx_lock.wav", "上锁"),
    ("剧情 SFX", "sfx_footsteps_stone.wav", "石阶脚步"),
    ("剧情 SFX", "sfx_doorbell.wav", "门铃"),
    ("环境层", "ambience_wind.wav", "风（30s 循环）"),
    ("环境层", "ambience_rain.wav", "雨（30s 循环）"),
    ("环境层", "ambience_heartbeat.wav", "心跳（4s 循环）"),
    ("环境层", "ambience_footsteps.wav", "脚步（24s 稀疏）"),
]

GAP_S = 0.8      # 合辑中每段之间的静音
AMB_CLIP = 6.0   # 合辑中环境层裁切长度（秒）


# ----------------------------------------------------------------------
# ffmpeg 定位（rc=3 的判据在这里）
# ----------------------------------------------------------------------
def find_ffmpeg(explicit=None):
    """按 ①显式/环境变量 → ②vendor → ③PATH 顺序找 ffmpeg。

    返回 (path 或 None, 来源说明, 尝试过的候选列表)。
    显式 --ffmpeg 找不到时**不回落**（自动化要可预测），直接当环境不满足。
    """
    tried = []
    if explicit:
        tried.append(("--ffmpeg", explicit))
        if os.path.isfile(explicit):
            return explicit, "--ffmpeg 显式指定", tried
        return None, "", tried
    env = (os.environ.get(FFMPEG_ENV) or "").strip().strip('"')
    if env:
        tried.append((FFMPEG_ENV, env))
        if os.path.isfile(env):
            return env, "环境变量 %s" % FFMPEG_ENV, tried
    tried.append(("vendor", VENDOR_FFMPEG))
    if os.path.isfile(VENDOR_FFMPEG):
        return VENDOR_FFMPEG, "vendor 绝对路径", tried
    hit = shutil.which("ffmpeg")
    tried.append(("PATH", "ffmpeg"))
    if hit:
        return hit, "PATH 查找", tried
    return None, "", tried


def print_ffmpeg_missing(tried, prefix="[loudness]"):
    print("%s ⛔ 环境不满足：找不到 ffmpeg（rc=3，⛔ 这不是音频违规，判据 35st）" % prefix)
    print("%s   已尝试：" % prefix)
    for src, val in tried:
        print("%s     - %-12s %s" % (prefix, src, val))
    print("%s   补齐任一即可复跑：" % prefix)
    print("%s     ① 装 ffmpeg 后设环境变量  set %s=<ffmpeg.exe 全路径>" % (prefix, FFMPEG_ENV))
    print("%s     ② 放到 vendor 路径     %s" % (prefix, VENDOR_FFMPEG))
    print("%s     ③ 加进 PATH            ffmpeg -version 能跑即可" % prefix)
    print("%s   或本次显式指定：--ffmpeg <ffmpeg.exe 全路径>" % prefix)


# ----------------------------------------------------------------------
# 族判定（按路径名，⛔ 不依赖音频内容）
# ----------------------------------------------------------------------
def classify(relpath):
    """把相对 audio/ 的路径归到 voice/bgm/sfx/ambience/other。

    实测基线（680 个）：audio/ 下没有独立 ambience 目录——
      · voice/makkato/*.ogg           → voice（577）
      · bgm/*.{ogg,mp3,flac,wav}      → bgm（42）
      · sfx/ambience_*                → ambience（5，按文件名前缀）
      · sfx/sfx_* 与 sfx/pfx_*        → sfx（53，按文件名前缀）
      · sfx/ 下其余（clock_tower 等）  → other（3，剧情环境音但不是 SI 命名族）
    """
    p = relpath.replace("\\", "/").lower()
    parts = [x for x in p.split("/") if x]
    if not parts:
        return "other"
    base = parts[-1]
    dirs = parts[:-1]
    if "voice" in dirs:
        return "voice"
    if "bgm" in dirs:
        return "bgm"
    if base.startswith("ambience"):
        return "ambience"
    if "sfx" in dirs:
        return "sfx" if base.startswith(("sfx_", "pfx_")) else "other"
    return "other"


# ----------------------------------------------------------------------
# 单文件测量（ffmpeg + ebur128）
# ----------------------------------------------------------------------
def _num(tok):
    """'-inf'/'-70.0' → 数值（⛔ 必须保留符号位）；-inf 返回 None。"""
    t = (tok or "").strip().lower()
    if t.lstrip("-") in ("inf", "infinity"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def measure_ff(path, ffmpeg):
    """返回 {'lufs','tp','dur','err'}；测不出时 lufs=None 并给 err 原因。"""
    out = {"lufs": None, "tp": None, "dur": None, "err": None}
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-nostdin", "-i", path,
           "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=MEASURE_TIMEOUT_S)
    except FileNotFoundError:
        out["err"] = "ffmpeg 不可执行"
        return out
    except subprocess.TimeoutExpired:
        out["err"] = "测量超时(>%ds)" % MEASURE_TIMEOUT_S
        return out
    except Exception as e:                                   # noqa: BLE001
        out["err"] = "调用失败: %s" % e
        return out

    err = proc.stderr or ""
    m = RE_DUR.search(err)
    if m:
        h, mi, se = int(m.group(1)), int(m.group(2)), float(m.group(3))
        out["dur"] = h * 3600 + mi * 60 + se
    ml = RE_LUFS.search(err)
    if ml:
        out["lufs"] = _num(ml.group(1))
    mt = RE_TP.search(err)
    if mt:
        out["tp"] = _num(mt.group(1))

    if proc.returncode != 0 and out["lufs"] is None:
        tail = [ln for ln in err.strip().splitlines() if ln.strip()][-1:] or ["(无输出)"]
        out["err"] = "解码失败 rc=%d: %s" % (proc.returncode, tail[0][:120])
    elif out["lufs"] is None:
        out["err"] = "近静音/过短（ebur128 无积分响度）"
    elif out["lufs"] <= UNMEASURABLE_LUFS:
        out["err"] = "响度低于 %.0f LUFS（近静音/过短）" % UNMEASURABLE_LUFS
        out["lufs"] = None
    return out


def iter_audio_files(root):
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for fn in sorted(filenames):
            if fn.startswith("."):
                continue
            if os.path.splitext(fn)[1].lower() in AUDIO_EXTS:
                hits.append(os.path.join(dirpath, fn))
    return hits


# ----------------------------------------------------------------------
# 测量缓存（outputs/ 已 gitignore；按 size+mtime+ffmpeg 指纹失效）
# ----------------------------------------------------------------------
CACHE_VER = 2                      # 解析口径变更时递增 ⇒ 旧缓存自动失效


def _tool_fingerprint(ffmpeg):
    try:
        st = os.stat(ffmpeg)
        return "v%d|%s|%d|%d" % (CACHE_VER, os.path.basename(ffmpeg), st.st_size, int(st.st_mtime))
    except OSError:
        return "v%d|%s" % (CACHE_VER, os.path.basename(ffmpeg or "ffmpeg"))


def load_cache(ffmpeg, cache_path=CACHE_PATH):
    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("tool") == _tool_fingerprint(ffmpeg) and isinstance(data.get("files"), dict):
            return data["files"]
    except Exception:                                        # noqa: BLE001
        pass
    return {}


def save_cache(ffmpeg, files, cache_path=CACHE_PATH):
    try:
        cache_dir = os.path.dirname(cache_path)
        if cache_dir:
            os.makedirs(cache_dir, exist_ok=True)
        tmp = cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"_v": 1, "tool": _tool_fingerprint(ffmpeg), "files": files},
                      fh, ensure_ascii=False, sort_keys=True)
        os.replace(tmp, cache_path)
    except Exception:                                        # noqa: BLE001
        pass                                                 # 缓存失败⛔ 不影响判定


def scan_library(ffmpeg, audio_root, jobs=8, use_cache=True, cache_path=None):
    """扫全库 → {rel: {...}}，并返回 (实测数, 缓存命中数, 文件总数)。"""
    cache_path = cache_path or CACHE_PATH
    paths = iter_audio_files(audio_root)
    cache = load_cache(ffmpeg, cache_path) if use_cache else {}
    results, todo, cached_hits = {}, [], 0
    for p in paths:
        rel = os.path.relpath(p, audio_root).replace("\\", "/")
        try:
            st = os.stat(p)
            size, mtime = st.st_size, int(st.st_mtime)
        except OSError:
            size, mtime = -1, -1
        c = cache.get(rel)
        if use_cache and c and c.get("size") == size and c.get("mtime") == mtime:
            cached_hits += 1
            results[rel] = {"path": p, "family": classify(rel), "lufs": c.get("lufs"),
                            "tp": c.get("tp"), "dur": c.get("dur"), "err": c.get("err")}
            continue
        todo.append((rel, p))
    if todo:
        workers = max(1, min(int(jobs or 8), 16))
        with _cf.ThreadPoolExecutor(max_workers=workers) as ex:
            fut_map = {ex.submit(measure_ff, p, ffmpeg): (rel, p) for rel, p in todo}
            for fut in _cf.as_completed(fut_map):
                rel, p = fut_map[fut]
                try:
                    m = fut.result()
                except Exception as e:                       # noqa: BLE001
                    m = {"lufs": None, "tp": None, "dur": None, "err": "线程异常: %s" % e}
                results[rel] = {"path": p, "family": classify(rel), "lufs": m["lufs"],
                                "tp": m["tp"], "dur": m["dur"], "err": m["err"]}
    if use_cache:
        snap = {}
        for rel, r in results.items():
            try:
                st = os.stat(r["path"])
                snap[rel] = {"size": st.st_size, "mtime": int(st.st_mtime),
                             "lufs": r["lufs"], "tp": r["tp"], "dur": r["dur"], "err": r["err"]}
            except OSError:
                continue
        save_cache(ffmpeg, snap, cache_path)
    return results, len(todo), cached_hits, len(paths)


# ----------------------------------------------------------------------
# 分族统计 + 门禁
# ----------------------------------------------------------------------
def _median(vals):
    s = sorted(vals)
    n = len(s)
    if not n:
        return None
    mid = n // 2
    return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0


def family_stats(results):
    stats = {}
    for fam in FAMILIES:
        rows = [r for r in results.values() if r["family"] == fam]
        vals = [r["lufs"] for r in rows if r["lufs"] is not None]
        tps = [r["tp"] for r in rows if r["tp"] is not None]
        stats[fam] = {
            "n_total": len(rows),
            "n_meas": len(vals),
            "n_unmeas": len(rows) - len(vals),
            "min": min(vals) if vals else None,
            "med": _median(vals),
            "max": max(vals) if vals else None,
            "spread": (max(vals) - min(vals)) if vals else None,
            "tp_over": len([t for t in tps if t > TP_RED_DBTP]),
            "tp_max": max(tps) if tps else None,
        }
    return stats


def parse_spread_thresholds(spec, base=None):
    """--spread-threshold 支持两种写法：
       12                    → 所有族都用 12 dB
       bgm=10,sfx=25,voice=8 → 逐族覆盖（未给出的族沿用默认）
    返回 (dict, 错误信息或 None)。
    """
    th = dict(base or DEFAULT_SPREAD_DB)
    if not spec:
        return th, None
    s = str(spec).strip()
    if "=" not in s:
        try:
            v = float(s)
        except ValueError:
            return th, "--spread-threshold 需要数字或 族=数字 列表，收到 %r" % spec
        if v < 0:
            return th, "--spread-threshold 不能为负：%r" % spec
        return {fam: v for fam in th}, None
    for item in s.split(","):
        item = item.strip()
        if not item:
            continue
        if "=" not in item:
            return th, "--spread-threshold 逐族写法需 族=数字：%r" % item
        fam, _, num = item.partition("=")
        fam = fam.strip().lower()
        if fam not in th:
            return th, "未知族 %r（可选：%s）" % (fam, "/".join(FAMILIES))
        try:
            v = float(num)
        except ValueError:
            return th, "族 %r 的阈值不是数字：%r" % (fam, num)
        if v < 0:
            return th, "族 %r 的阈值不能为负：%r" % (fam, num)
        th[fam] = v
    return th, None


def gate_report(results, stats, thresholds, prefix="[loudness-gate]"):
    """打印各族极差表并给 rc：0=全在阈值内，1=有族超阈值（逐条点名）。"""
    print("%s 各族有效响度极差（EBU R128 ＋ relative_volume；阈值＝族内最响-最轻的上限）" % prefix)
    gate_stats = {}
    exempt = []
    for fam in FAMILIES:
        rows = [(rel, r) for rel, r in results.items() if r["family"] == fam]
        use = []
        for rel, r in rows:
            if fam == "sfx" and rel.replace("\\", "/") in DESIGN_QUIET_SFX:
                exempt.append(rel)
                continue
            use.append((rel, r))
        vals = [effective_lufs(rel, r["lufs"]) for rel, r in use if r["lufs"] is not None]
        tps = [r["tp"] for _rel, r in use if r["tp"] is not None]
        gate_stats[fam] = {
            "n_total": len(rows),
            "n_meas": len(vals),
            "n_unmeas": len(use) - len(vals) + (len(rows) - len(use)),
            "min": min(vals) if vals else None,
            "med": _median(vals),
            "max": max(vals) if vals else None,
            "spread": (max(vals) - min(vals)) if vals else None,
            "tp_over": len([x for x in tps if x > TP_RED_DBTP]),
            "tp_max": max(tps) if tps else None,
        }
    if exempt:
        print("%s   豁免 %d 个设计性近无声 SFX（⛔ 不参与极差）: %s"
              % (prefix, len(exempt), ", ".join(os.path.basename(x) for x in exempt)))
    over = []
    skipped = []
    for fam in FAMILIES:
        s = gate_stats[fam]
        thr = thresholds[fam]
        if s["n_meas"] < 2:
            skipped.append(fam)
            if s["n_total"]:
                print("%s   %-9s n=%-4d 可测 %d —— 样本不足，跳过极差判定"
                      % (prefix, fam, s["n_total"], s["n_meas"]))
            continue
        mark = "OK" if s["spread"] <= thr + 1e-9 else "🔴 超阈值 +%.1f dB" % (s["spread"] - thr)
        print("%s   %-9s n=%-4d 可测=%-4d min %6.1f  中位 %6.1f  max %6.1f  极差 %5.1f dB  (阈值 %4.1f)  %s"
              % (prefix, fam, s["n_total"], s["n_meas"], s["min"], s["med"], s["max"],
                 s["spread"], thr, mark))
        if s["spread"] > thr + 1e-9:
            over.append((fam, s, thr))

    unmeas = sorted([rel for rel, r in results.items() if r["lufs"] is None])
    tp_over = [rel for rel, r in results.items()
               if r["tp"] is not None and r["tp"] > TP_RED_DBTP]
    if unmeas:
        print("%s   不可测 %d 个（时长过短/近静音，⛔ 不计红，只点名）: %s"
              % (prefix, len(unmeas), ", ".join(os.path.basename(u) for u in unmeas[:12]))
              + (" …" if len(unmeas) > 12 else ""))
    if tp_over:
        print("%s   真峰值 >%.0f dBTP 有 %d 个（本轮只报不改，重混时统一拉 -1 dBTP）"
              % (prefix, TP_RED_DBTP, len(tp_over)))
    if skipped:
        print("%s   跳过族（可测 <2）：%s" % (prefix, ", ".join(skipped)))
    if over:
        print("%s 🔴 超阈值族 %d 个：" % (prefix, len(over)))
        for fam, s, thr in over:
            print("%s   - %s：极差 %.1f dB > 阈值 %.1f dB（最轻 %.1f ／ 最响 %.1f LUFS，超 %.1f dB）"
                  % (prefix, fam, s["spread"], thr, s["min"], s["max"], s["spread"] - thr))
        print("%s RESULT: FAIL (rc=1) —— 响度落差超阈值＝候选，需人工判断是否重混" % prefix)
        return 1
    print("%s RESULT: PASS (rc=0) —— 各族极差都在阈值内" % prefix)
    return 0


# ----------------------------------------------------------------------
# v1.0 兼容：wav 电平/响度/接缝分析（纯 python，无 ffmpeg 依赖）
# ----------------------------------------------------------------------
def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        ch = w.getnchannels()
        data = w.readframes(n)
    # 混单声道
    if ch == 1:
        samples = list(struct.unpack("<" + "h" * (n), data))
    else:
        raw = list(struct.unpack("<" + "h" * (n * ch), data))
        samples = [math.fsum(raw[i:i + ch]) / ch for i in range(0, len(raw), ch)]
    return [s / 32768.0 for s in samples], sr


def highpass_150(x, sr):
    """一阶高通，fc≈150Hz（K-weighting 简化）。"""
    a = 2 * math.pi * 150.0 / sr
    r = 1.0 - a
    y = [0.0] * len(x)
    xp = yp = 0.0
    for i, v in enumerate(x):
        y[i] = r * (yp + v - xp)
        xp, yp = v, y[i]
    return y


def measure(path):
    """v1.0 接口原样保留：返回 dur/peak_db/rms_db/lufs(近似)/head_tail 接缝/sr。"""
    samples, sr = read_wav(path)
    n = len(samples)
    dur = n / sr
    peak = max((abs(s) for s in samples), default=0.0)
    rms = math.sqrt(sum(s * s for s in samples) / n) if n else 0.0

    # 近似 LUFS：K-weighting 后 40ms 帧能量积分（未做 -70 门限）
    k = highpass_150(samples, sr)
    frame = max(1, int(0.04 * sr))
    total, frames = 0.0, 0
    for i in range(0, n, frame):
        blk = k[i:i + frame]
        if len(blk) < frame * 0.5:
            continue
        e = math.fsum(v * v for v in blk) / len(blk)
        if e > 1e-12:
            total += e
            frames += 1
    lufs = 10 * math.log10(total / frames) - 0.691 if frames else -120.0

    # 循环接缝检查：首尾 0.5s 的 RMS
    tail = max(1, int(0.5 * sr))
    head_rms = math.sqrt(sum(s * s for s in samples[:tail]) / tail)
    tail_rms = math.sqrt(sum(s * s for s in samples[-tail:]) / tail)

    return {
        "dur": dur,
        "peak_db": 20 * math.log10(peak) if peak > 0 else -120.0,
        "rms_db": 20 * math.log10(rms) if rms > 0 else -120.0,
        "lufs": lufs,
        "head_rms_db": 20 * math.log10(head_rms) if head_rms > 0 else -120.0,
        "tail_rms_db": 20 * math.log10(tail_rms) if tail_rms > 0 else -120.0,
        "sr": sr,
    }


# ----------------------------------------------------------------------
# 写盘（走 wb_io；eol 跟随现有报告）
# ----------------------------------------------------------------------
def write_report(text):
    eol = "\r\n"
    if wb_io is not None and os.path.isfile(REPORT):
        try:
            _, eol, _ = wb_io.read_norm(REPORT)
        except Exception:                                    # noqa: BLE001
            eol = "\r\n"
    body = text.replace("\r\n", "\n")
    if wb_io is not None:
        wb_io.write_checked(REPORT, body, eol, backup_tag=BACKUP_TAG,
                            must_contain=("# 音频资产诊断报告",))
        return
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    tmp = REPORT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(body.replace("\n", eol))
    os.replace(tmp, REPORT)
    print("[loudness] ⚠️ wb_io 不可用，已退化直写报告（未走写盘三段式）")


# ----------------------------------------------------------------------
# 命令行（手写解析：argparse 的参数错误 rc=2 会与「没查到」语义混淆）
# ----------------------------------------------------------------------
def parse_args(argv):
    opts = {
        "no_bundle": False, "loudness_gate": False, "spread_threshold": None,
        "ffmpeg": None, "audio_root": None, "jobs": 8, "refresh": False,
        "verbose": False, "csv": None, "cache_path": None, "help": False,
    }
    err = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            opts["help"] = True
        elif a == "--no-bundle":
            opts["no_bundle"] = True
        elif a == "--loudness-gate":
            opts["loudness_gate"] = True
        elif a == "--refresh":
            opts["refresh"] = True
        elif a == "--verbose":
            opts["verbose"] = True
        elif a in ("--spread-threshold", "--ffmpeg", "--audio-root", "--jobs", "--csv",
                   "--cache-path"):
            if i + 1 >= len(argv):
                err = "%s 需要一个参数" % a
                break
            i += 1
            val = argv[i]
            key = a.lstrip("-").replace("-", "_")
            if key == "jobs":
                try:
                    opts["jobs"] = max(1, int(val))
                except ValueError:
                    err = "--jobs 需要整数，收到 %r" % val
                    break
            else:
                opts[key] = val
        elif a.startswith("-"):
            err = "未知参数 %s（--help 看用法）" % a
            break
        else:
            err = "多余的参数 %r（--help 看用法）" % a
            break
        i += 1
    return opts, err


USAGE = """用法：
  python tools/audio_diagnostics.py                      # 全库诊断 + 试听合辑
  python tools/audio_diagnostics.py --no-bundle           # 全库诊断（不生成合辑）
  python tools/audio_diagnostics.py --loudness-gate       # 只跑响度落差门禁
选项：
  --no-bundle              不生成 outputs/音频试听合辑.wav
  --loudness-gate          只跑「族内响度落差异常」判定（⛔ 不写报告）
  --spread-threshold V     阈值覆盖：单个数字（全族）或 bgm=10,sfx=25（逐族）
  --ffmpeg PATH           显式指定 ffmpeg（找不到即 rc=3，不回落）
  --audio-root DIR        扫描根（默认 YYZA/game/audio；阳性对照用）
  --jobs N                并发 ffmpeg 数（默认 8，上限 16）
  --refresh               忽略测量缓存，全量重测
  --verbose               逐文件打印 LUFS/dBTP/时长
  --csv PATH              把逐文件明细另存为 CSV
  --cache-path PATH       指定测量缓存路径；扫描非默认音频根时默认不读写主缓存
退出码：0=通过 1=有候选/违规 2=没查到或仅提示 3=环境不满足"""


# ----------------------------------------------------------------------
# 逐文件明细输出（--verbose / --csv；门禁模式与默认模式共用）
# ----------------------------------------------------------------------
def _sorted_rels(results):
    return sorted(results, key=lambda x: (FAMILIES.index(results[x]["family"]), x))


def emit_detail(results, opts):
    if opts.get("verbose"):
        for rel in _sorted_rels(results):
            r = results[rel]
            print("  %-9s %-52s %8s  LUFS %7s  dBTP %7s"
                  % (r["family"], rel,
                     "n/a" if r["dur"] is None else "%.2fs" % r["dur"],
                     "n/a" if r["lufs"] is None else "%.1f" % r["lufs"],
                     "n/a" if r["tp"] is None else "%+.1f" % r["tp"]))
    path = opts.get("csv")
    if not path:
        return
    csv_path = os.path.abspath(path)
    parent = os.path.dirname(csv_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write("family,relpath,duration_s,lufs,tp_dbtp,note\n")
        for rel in _sorted_rels(results):
            r = results[rel]
            fh.write("%s,%s,%s,%s,%s,%s\n" % (
                r["family"], rel.replace(",", "，"),
                "" if r["dur"] is None else "%.2f" % r["dur"],
                "" if r["lufs"] is None else "%.1f" % r["lufs"],
                "" if r["tp"] is None else "%.1f" % r["tp"],
                (r.get("err") or "").replace(",", "，")))
    print("[loudness] 逐文件明细 CSV（%d 行）→ %s" % (len(results), csv_path))


# ----------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    opts, err = parse_args(argv)
    if opts["help"]:
        print(USAGE)
        return 0
    if err:
        print("[audio_diagnostics] ⛔ %s" % err)
        print(USAGE)
        return 2

    audio_root = os.path.abspath(opts["audio_root"] or AUDIO_ROOT)
    if opts["cache_path"]:
        cache_path = os.path.abspath(opts["cache_path"])
    elif audio_root == os.path.abspath(AUDIO_ROOT):
        cache_path = CACHE_PATH
    else:
        # 临时阳性对照根使用相对路径；若写主缓存，会用几条夹具覆盖全库缓存，
        # 导致下一次 closeout 对 700+ 音频全部重测。
        cache_path = None
    thresholds, terr = parse_spread_thresholds(opts["spread_threshold"])
    if terr:
        print("[audio_diagnostics] ⛔ %s" % terr)
        return 2

    # ---- ffmpeg 定位（两条路径都先查：缺依赖一律 rc=3）----
    ffmpeg, source, tried = find_ffmpeg(opts["ffmpeg"])
    if not ffmpeg:
        print_ffmpeg_missing(tried, prefix="[loudness-gate]" if opts["loudness_gate"] else "[loudness]")
        if opts["loudness_gate"]:
            print("[loudness-gate] RESULT: ENV-MISSING (rc=3)")
        return 3
    if not os.path.isdir(audio_root):
        print("[audio_diagnostics] ⚠️ 扫描根不存在：%s（rc=2）" % audio_root)
        if opts["loudness_gate"]:
            print("[loudness-gate] RESULT: NO-AUDIO (rc=2)")
        return 2
    print("%s ffmpeg = %s（来源：%s）"
          % ("[loudness-gate]" if opts["loudness_gate"] else "[loudness]", ffmpeg, source))

    # ---- 全库测量 ----
    results, n_measured, n_cached, n_files = scan_library(
        ffmpeg, audio_root, jobs=opts["jobs"],
        use_cache=not opts["refresh"] and cache_path is not None,
        cache_path=cache_path,
    )
    print("%s 扫描根 %s · 音频 %d 个（实测 %d ／ 缓存命中 %d）"
          % ("[loudness-gate]" if opts["loudness_gate"] else "[loudness]",
             os.path.relpath(audio_root, ROOT) if audio_root.startswith(ROOT) else audio_root,
             n_files, n_measured, n_cached))
    if not results:
        print("[audio_diagnostics] ⚠️ 没扫到 %s 音频（rc=2）" % "/".join(AUDIO_EXTS))
        if opts["loudness_gate"]:
            print("[loudness-gate] RESULT: NO-AUDIO (rc=2)")
        return 2

    stats = family_stats(results)

    # ---- 门禁模式：只读，⛔ 不写报告/合辑（--verbose/--csv 仍可用，便于取证）----
    if opts["loudness_gate"]:
        rc = gate_report(results, stats, thresholds)
        emit_detail(results, opts)
        return rc

    # ---- 默认模式：v1.0 报告段 + 全库段 ----
    rows = []
    warn, info = [], []
    for group, fname, desc in ORDER:
        path = os.path.join(SFX_DIR, fname)
        if not os.path.isfile(path):
            warn.append("%s 缺失" % fname)
            continue
        try:
            m = measure(path)
        except Exception as e:                               # noqa: BLE001
            warn.append("%s 无法解析：%s" % (fname, e))
            continue
        rows.append((group, fname, desc, m))
        if m["peak_db"] > -1.0:
            warn.append("%s 峰值 %.1f dBFS 过高（> -1.0，混音有削波风险）"
                        % (fname, m["peak_db"]))
        if m["lufs"] > -12.0 and group != "环境层":
            info.append("%s 近似 LUFS %.1f 偏高（一次性 SFX 建议 -18~-22）"
                        % (fname, m["lufs"]))
        if group == "环境层":
            if m["head_rms_db"] > -30.0 or m["tail_rms_db"] > -30.0:
                warn.append("%s 首尾 %.1f/%.1f dBFS（> -30，循环接缝可能可闻）"
                            % (fname, m["head_rms_db"], m["tail_rms_db"]))

    # ---- 试听合辑（沿用 v1.0）----
    bundle_path = os.path.join(OUT_DIR, "音频试听合辑.wav")
    make_bundle = not opts["no_bundle"]
    frames, total_d = [], 0.0
    if make_bundle:
        os.makedirs(OUT_DIR, exist_ok=True)
        idx = 0
        for group, fname, desc in ORDER:
            path = os.path.join(SFX_DIR, fname)
            if not os.path.isfile(path):
                continue
            try:
                samples, sr = read_wav(path)
            except Exception as e:                           # noqa: BLE001
                warn.append("%s 合辑跳过：%s" % (fname, e))
                continue
            if group == "环境层":
                cut = int(AMB_CLIP * sr)
                samples = samples[:cut]
                desc = desc.replace("（30s 循环）", "（合辑取前 %ds）" % AMB_CLIP) \
                           .replace("（24s 稀疏）", "（合辑取前 %ds）" % AMB_CLIP)
            idx += 1
            frames.append((idx, "%s · %s" % (fname, desc), samples))
            frames.append((0, "静音", [0.0] * int(GAP_S * sr)))
        with wave.open(bundle_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            buf = []
            for _, _, s in frames:
                for v in s:
                    buf.append(int(max(-1.0, min(1.0, v)) * 32767))
            w.writeframes(b"".join(struct.pack("<h", v) for v in buf))
        total_d = sum(len(s) for _, _, s in frames) / 44100.0

    # ---- 报告 ----
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 音频资产诊断报告（自动生成）",
        "",
        "> 生成时间：%s · 工具：tools/audio_diagnostics.py v2.0（ffmpeg 全库）" % now,
        "> 报告路径：`docs/03_质检与审计/_audio_diagnostics_latest.md` · 门禁：`--loudness-gate`",
        "",
        "## 一、wav 明细（v1.0 口径 · 近似 LUFS ±2 LU）",
        "",
        "| 类别 | 文件 | 用途 | 时长 | 峰值 dBFS | RMS dBFS | 近似 LUFS | 首尾接缝 dBFS |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for group, fname, desc, m in rows:
        lines.append("| %s | `%s` | %s | %.2fs | %.1f | %.1f | %.1f | %.1f / %.1f |"
                     % (group, fname, desc, m["dur"], m["peak_db"], m["rms_db"],
                        m["lufs"], m["head_rms_db"], m["tail_rms_db"]))

    # ---- 全库响度段 ----
    meas = [r["lufs"] for r in results.values() if r["lufs"] is not None]
    unmeas = sorted([rel for rel, r in results.items() if r["lufs"] is None])
    tp_over = sorted([(rel, r["tp"]) for rel, r in results.items()
                      if r["tp"] is not None and r["tp"] > TP_RED_DBTP],
                     key=lambda x: -x[1])
    lines += [
        "",
        "## 二、全库响度（ffmpeg EBU R128 · 真峰值）",
        "",
        "- 扫描根：`%s` · 音频 **%d** 个 · 可测 **%d** ／ 不可测 **%d**"
        % (os.path.relpath(audio_root, ROOT).replace("\\", "/") if audio_root.startswith(ROOT)
           else audio_root, n_files, len(meas), len(unmeas)),
        "- 全库集成响度：min **%.1f** ／ 中位 **%.1f** ／ max **%.1f** LUFS（极差 %.1f dB）"
        % (min(meas), _median(meas), max(meas), max(meas) - min(meas)) if meas
        else "- 全库集成响度：全部不可测",
        "- 真峰值 >%.0f dBTP：**%d** 个（本轮只报不改）" % (TP_RED_DBTP, len(tp_over)),
        "",
        "| 族 | 文件数 | 可测 | min LUFS | 中位 | max LUFS | 极差 dB | 阈值 dB | 判定 | 真峰值>%.0f |"
        % TP_RED_DBTP,
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for fam in FAMILIES:
        s = stats[fam]
        if s["n_meas"] < 2:
            verdict = "样本不足"
            lines.append("| %s | %d | %d | - | - | - | - | %.1f | %s | %d |"
                         % (fam, s["n_total"], s["n_meas"], thresholds[fam], verdict, s["tp_over"]))
            continue
        verdict = "OK" if s["spread"] <= thresholds[fam] + 1e-9 else "🔴 超阈值 +%.1f dB" % (
            s["spread"] - thresholds[fam])
        lines.append("| %s | %d | %d | %.1f | %.1f | %.1f | %.1f | %.1f | %s | %d |"
                     % (fam, s["n_total"], s["n_meas"], s["min"], s["med"], s["max"],
                        s["spread"], thresholds[fam], verdict, s["tp_over"]))
    lines += [
        "",
        "> 极差 ＝ 族内「最响 - 最轻」，阈值见 `tools/audio_diagnostics.py` 的 `DEFAULT_SPREAD_DB`"
        "（可用 `--spread-threshold` 覆盖）。voice 12 dB／bgm 12 dB／sfx·ambience·other 30 dB。",
        "> ⚠️ bgm／sfx／ambience 当前超阈值属**已知项**（本轮不重修音频 ⇒ 登记为「已知红/候选」，"
        "判据 35km：存量恒红不挂 gate、降 screen 交人工）；逐文件读数见 §2.3。",
        "",
        "### 2.1 不可测文件（%d，时长过短或近静音）" % len(unmeas),
        "",
    ]
    lines += ["_无_" if not unmeas else ""] + [
        "- `%s` —— %s" % (rel, results[rel].get("err") or "无积分响度") for rel in unmeas]
    lines += [
        "",
        "### 2.2 真峰值 >%.0f dBTP（%d 个，越满刻度＝真实削波风险）" % (TP_RED_DBTP, len(tp_over)),
        "",
    ]
    lines += ["_无_" if not tp_over else ""] + [
        "- `%s` —— %+.1f dBTP" % (rel, tp) for rel, tp in tp_over]
    lines += [
        "",
        "### 2.3 逐文件明细（全库 %d 个）" % len(results),
        "",
        "| 族 | 文件 | 时长 s | 集成 LUFS | 真峰值 dBTP | 备注 |",
        "|---|---|---|---|---|---|",
    ]
    for rel in sorted(results, key=lambda x: (FAMILIES.index(results[x]["family"]), x)):
        r = results[rel]
        lufs = "n/a" if r["lufs"] is None else "%.1f" % r["lufs"]
        tp = "n/a" if r["tp"] is None else "%+.1f" % r["tp"]
        dur = "n/a" if r["dur"] is None else "%.2f" % r["dur"]
        note = []
        if r["lufs"] is None:
            note.append("不可测")
        if r["tp"] is not None and r["tp"] > TP_RED_DBTP:
            note.append("真峰值超满刻度")
        lines.append("| %s | `%s` | %s | %s | %s | %s |"
                     % (r["family"], rel, dur, lufs, tp, "；".join(note) or "-"))

    lines += ["", "## 三、WARN（%d）" % len(warn), ""]
    lines += ["_无_" if not warn else ""] + ["- %s" % x for x in warn]
    lines += ["", "## 四、INFO（%d）" % len(info), ""]
    lines += ["_无_" if not info else ""] + ["- %s" % x for x in info]
    if make_bundle:
        lines += ["", "## 五、试听合辑", "",
                  "- `%s`（%.1fs）" % (os.path.relpath(bundle_path, ROOT), total_d),
                  "- 顺序：%s" % " → ".join("%d %s" % (i, d) for i, d, _ in frames if i)]
    else:
        lines += ["", "## 五、试听合辑", "", "- _本次 --no-bundle，未生成_"]

    write_report("\n".join(lines))

    # ---- stdout 摘要 ----
    tag = "[loudness]"
    print("%s 全库 %d 个音频 · 可测 %d ／ 不可测 %d · 真峰值>%.0f dBTP %d 个"
          % (tag, n_files, len(meas), len(unmeas), TP_RED_DBTP, len(tp_over)))
    if meas:
        print("%s 全库集成响度 min %.1f ／ 中位 %.1f ／ max %.1f LUFS"
              % (tag, min(meas), _median(meas), max(meas)))
    for fam in FAMILIES:
        s = stats[fam]
        if s["n_meas"] < 2:
            print("%s   %-9s n=%-4d 可测 %d（样本不足）" % (tag, fam, s["n_total"], s["n_meas"]))
            continue
        print("%s   %-9s n=%-4d min %6.1f  中位 %6.1f  max %6.1f  极差 %5.1f dB  (阈值 %4.1f)  %s"
              % (tag, fam, s["n_total"], s["min"], s["med"], s["max"], s["spread"],
                 thresholds[fam],
                 "OK" if s["spread"] <= thresholds[fam] + 1e-9
                 else "🔴 超阈值 +%.1f dB" % (s["spread"] - thresholds[fam])))
    if unmeas:
        print("%s 不可测 %d 个: %s" % (tag, len(unmeas),
                                      ", ".join(os.path.basename(u) for u in unmeas[:10])
                                      + (" …" if len(unmeas) > 10 else "")))
    emit_detail(results, opts)

    print("[diagnostics] 测量 %d 个 wav · WARN=%d INFO=%d" % (len(rows), len(warn), len(info)))
    for g, f, d, m in rows:
        print("  %-14s %-26s %6.2fs  peak %5.1f  lufs %5.1f  seam %5.1f/%5.1f"
              % (g, f, m["dur"], m["peak_db"], m["lufs"],
                 m["head_rms_db"], m["tail_rms_db"]))
    print("  报告 → %s" % os.path.relpath(REPORT, ROOT))
    for w_ in warn:
        print("  WARN  %s" % w_)
    return 1 if warn else 0


if __name__ == "__main__":
    sys_exit = main()
    raise SystemExit(sys_exit)
