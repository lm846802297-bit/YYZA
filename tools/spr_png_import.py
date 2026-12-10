# -*- coding: utf-8 -*-
"""
《有翼之暗》透明底立绘（PNG-24 / 真 alpha）导入引擎
==================================================
来源：美术/透明底人物立绘/（多个"本轮成果"子目录 + 夕颜成果包 + 服装差分）
规格：design/art-bible/资产规格与命名规范.md §3（透明底立绘 PNG-24 带 alpha）
  - 主立绘    19 角色 × 01-05  （spr_{code}_{NN}.png，覆盖同名 JPEG 伪立绘）
  - 表情差分  19 角色 × 8      （spr_{code}_01_{emo}.png，基于 01 基准姿势）
  - 服装差分  17 张            （spr_{code}_cl_{outfit}.png，cl = clothing 层）
  - 角色码沿用 tools/spr_import.py §5（全小写 ASCII；NFKC 处理异体字）

不替换旧 JPEG（images_spr.rpy 勿动，01-20 仍可用做兜底），
新建 images_spr_png.rpy（init offset = 1，晚于旧声明 0，同名 image 覆盖）。
透明底立绘宽窄不一（去背裁切），新增 spr_fit_alpha（fit=contain）等比适配。

输出：YYZA/game/images/spr/*.png + spr/expr/*.png + spr/cl/*.png
      + YYZA/game/images_spr_png.rpy + design/art-bible/spr_png_映射表.csv
用法：<python> tools/spr_png_import.py
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import os
import re
import csv
import hashlib
import shutil
import unicodedata
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SRC = os.path.join(ROOT, '美术', '透明底人物立绘')
DST = os.path.join(ROOT, 'YYZA', 'game', 'images', 'spr')
DST_EXPR = os.path.join(DST, 'expr')
DST_CL = os.path.join(DST, 'cl')
RPY = os.path.join(ROOT, 'YYZA', 'game', 'images_spr_png.rpy')
MAP = os.path.join(ROOT, 'design', 'art-bible', 'spr_png_映射表.csv')

# ---------------------------------------------------------------- §5 角色码
CHAR_CODE = {
    '木更津悠也': 'kisarazu', '香月实朝': 'kozuki', '麦卡托鲇': 'makkato',
    '今镜伊都': 'ito', '今镜有马': 'arima', '今镜畝傍': 'unebi',
    '今镜菅彦': 'sugihiko', '今镜静马': 'shizuma', '今镜雾绘': 'mitsue',
    '今镜夕颜': 'yugao', '今镜椎月': 'shiizuki', '久保日纱': 'hiasa',
    '今镜多侍摩': 'tashima', '今镜万里绘': 'marie', '今镜加奈绘': 'kanae',
    '辻村警部': 'tsujimura', '堀井刑警': 'horii', '山部民生': 'yamabe',
    '河原町祗圆': 'kawaramachi', '中森刑警': 'nakamori',
}
NORM_CODE = {unicodedata.normalize('NFKC', k): v for k, v in CHAR_CODE.items()}

# -------------------------------------------------------- 表情差分：中文→码
# 基础码（命名表 §二）：ne sm ls su an sa sh ns cl co de mk fe ti
# 新增码（各角色独有，避免同角色内撞码）：
#   se=严肃/严厉/认真  ey=闭目  bw=苦笑  th=沉思  cg=咳嗽  pr=得意  fr=懊恼  er=诡异笑
EMO_CODE = {
    '木更津悠也': {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '讥诮': 'mk',
                  '困惑': 'co', '冷静': 'cl', '坚定': 'de', '疲惫': 'ti'},
    '麦卡托鲇':   {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '愤怒': 'an',
                  '困惑': 'co', '傲慢': 'mk', '自信': 'de', '冷静': 'cl',
                  # 2026-10-25 补：额外表情 09/10 号（源件在
                  #   `本轮成果-麦卡托-香月/表情差分_麦卡托鲇/`，与游戏内
                  #   `spr_makkato_01_ti/fe.png` **字节全等** ⇒ 已上线、
                  #   只是码表缺码，产不出就被当「孤儿」靠白名单保命）。
                  '疲惫': 'ti', '惊恐': 'fe'},
    '香月实朝':   {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '困惑': 'co',
                  '嘲讽': 'mk', '愤怒': 'an', '疲惫': 'ti', '冷静': 'cl'},
    '今镜夕颜':   {'普通': 'ne', '微笑': 'sm', '悲伤': 'sa', '愤怒': 'an',
                  '惊讶': 'su', '娇羞': 'sh', '恐惧': 'fe', '冷静': 'cl'},
    '今镜伊都':   {'普通': 'ne', '诡异笑': 'er', '惊讶': 'su', '愤怒': 'an',
                  '悲伤': 'sa', '恐惧': 'fe', '困惑': 'co', '冷静': 'cl'},
    '今镜加奈绘': {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '闹别扭': 'an',
                  '困惑': 'co', '娇羞': 'sh', '紧张': 'ns', '平静': 'cl'},
    '今镜有马':   {'普通': 'ne', '大笑': 'ls', '惊讶': 'su', '愤怒': 'an',
                  '嘲讽': 'mk', '疲惫': 'ti', '坚定': 'de', '冷静': 'cl'},
    '今镜多侍摩': {'普通': 'ne', '严肃': 'se', '微笑': 'sm', '愤怒': 'an',
                  '闭目': 'ey', '坚定': 'de', '嘲讽': 'mk', '疲惫': 'ti'},
    '山部民生':   {'普通': 'ne', '陪笑': 'sm', '惊慌': 'su', '愁苦': 'sa',
                  '困惑': 'co', '紧张': 'ns', '羞赧': 'sh', '平静': 'cl'},
    '久保日纱':   {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '恐惧': 'fe',
                  '悲伤': 'sa', '紧张': 'ns', '愤怒': 'an', '平静': 'cl'},
    '今镜万里绘': {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '得意': 'pr',
                  '困惑': 'co', '害羞': 'sh', '生气': 'an', '疲惫': 'ti'},
    '今镜椎月':   {'普通': 'ne', '垂泪': 'sa', '怨恨': 'an', '震惊': 'su',
                  '苦笑': 'bw', '疲惫': 'ti', '坚定': 'de', '平静': 'cl'},
    '今镜畝傍':   {'普通': 'ne', '严厉': 'se', '惊讶': 'su', '沉思': 'th',
                  '微笑': 'sm', '坚定': 'de', '困惑': 'co', '疲惫': 'ti'},
    '河原町祗圆': {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '严肃': 'se',
                  '困惑': 'co', '嘲讽': 'mk', '坚定': 'de', '冷静': 'cl'},
    '辻村警部':   {'普通': 'ne', '严肃': 'se', '惊讶': 'su', '愤怒': 'an',
                  '微笑': 'sm', '困惑': 'co', '冷静': 'cl', '惊恐': 'fe'},
    '今镜菅彦':   {'普通': 'ne', '焦虑': 'ns', '惊恐': 'fe', '苦笑': 'bw',
                  '惊讶': 'su', '害羞': 'sh', '悲伤': 'sa', '平静': 'cl'},
    '今镜雾绘':   {'普通': 'ne', '微笑': 'sm', '惊讶': 'su', '咳嗽': 'cg',
                  '悲伤': 'sa', '害羞': 'sh', '恐惧': 'fe', '平静': 'cl'},
    '今镜静马':   {'普通': 'ne', '嗤笑': 'mk', '震惊': 'su', '颓丧': 'ti',
                  '微笑': 'sm', '暴怒': 'an', '紧张': 'ns', '害羞': 'sh'},
    '堀井刑警':   {'普通': 'ne', '认真': 'se', '惊讶': 'su', '懊恼': 'fr',
                  '微笑': 'sm', '困惑': 'co', '愤怒': 'an', '坚定': 'de'},
}

# ---------------------------------------------------------- 服装差分：中文→短码
CL_CODE = {
    '久保日纱': {'地牢素衣': 'dungeon', '安娜斯塔西亚公主服': 'princess'},
    '今镜伊都': {'青色睡袍': 'robe'},
    '今镜夕颜': {'卧床憔悴服': 'bed'},
    '今镜多侍摩': {'军装': 'military', '病榻服': 'sickbed'},
    '今镜有马': {'正装': 'formal'},
    '今镜畝傍': {'白衬衣开衫': 'shirt'},
    '今镜菅彦': {'油灯': 'lantern'},
    '今镜静马': {'厚外套旅行包': 'travel', '浴室浴巾': 'bath'},
    '堀井刑警': {'雨衣': 'raincoat'},
    '山部民生': {'斗笠': 'strawhat'},
    '木更津悠也': {'大衣': 'coat'},
    '辻村警部': {'风衣': 'trench'},
    '香月实朝': {'披长袍': 'cloak'},
    '麦卡托鲇': {'脱斗篷室内': 'capeless'},
}
NFKC_CL = {unicodedata.normalize('NFKC', k): v for k, v in CL_CODE.items()}

NN_RE = re.compile(r'^(\d{2})_(.+)_去背\.png$')

# ✳ 2026-10-25（主人 m01125 授权 · 判据 35tm）终名形态：文件名**本身就是最终名**
#   （`spr_miyako_01.png`、`spr_nakamori_01.png` 这类由专用流程落盘、NN→emo 版式
#   永远产不出的资产）⇒ 走「单件直挂」分支，按名登记，不经版式推断。
FINAL_RE = re.compile(r'^(spr_[A-Za-z0-9_]+)\.png$')          # 表情差分
MAIN_RE = re.compile(r'^(.+?)_(\d{2})_(.+)\.png$')        # 主立绘
CL_RE = re.compile(r'^(.+?)_(.+)_去背\.png$')             # 服装差分

# 跳过清单（特例）：内部目录一律排除（_checks 质检图 / _质检放大 / 各类备份）
SKIP_SUB = {'_checks', '_质检放大', '_修复前备份'}
# 目录名含以下片段的整棵子树排除：
#   备份    —— 2026-09-15 今镜静马旧稿「表情差分_毛领大衣版备份_20260915」
#              其目录名同样含「表情差分」，若不排除会与正式表情差分撞名
#              （os.walk 顺序不定 → 正式/旧稿随机覆盖，属隐性数据污染）
#   质检放大 —— 角部核验放大图，非立绘
#   新版全身 —— 2026-10-25 实证（yugao21csv20261025）：`夕颜_透明底_成果包/表情差分_新版全身/`
#              里 8 张 `NN_中文_去背.png` 的内容 md5 与**已上线**的
#              `YYZA/game/images/spr/expr/spr_yugao_21_*.png` **逐一相同**（该系列 2026-10-25 已退役，SKIP 仍保留：源件是整幅白底/旧版，不得进库）
#              （同一批成品另存的一份拷贝）。但本扫描器 L194 `is_expr_dir`
#              ＋ L223 硬编码 `spr_<码>_01_<表情>` ⇒ 会把它们写成 `spr_yugao_01_*`，
#              **覆盖 01 家族原版版式**（= 2026-10-25 §8.1「半身像被全身像整批替换、
#              原版从游戏消失」的同一条路径；`备份`／`质检放大` 两条片段都挡不住它）。
#              ⇒ 整棵子树排除；21 系列由专用流程落盘，⛔ 不走本脚本的 01 版式规则。
SKIP_SEG = ('备份', '质检放大', '新版全身')
# 文件名级排除（2026-10-19 自查轮 · 主人拍板 C）：命中主立绘/差分正则但
#   被裁定「不接入」的源件——全量幂等重建会把它当正式源件覆盖游戏内定稿
#   （无声资产降级，脚本零报错）。与目录级 SKIP 互补：就算原件被放回
#   源目录树也不会误采。
#   中森刑警_01_标准.png —— 10-01 批次落盘、日志标「未接入」的 519×1400
#   过渡稿；游戏内 v13 定稿为 1050×1400（md5 96FE3167…）。2026-10-19 已
#   同步归档移出源树（A），本条为永久免疫（C）。处置登记＝待办清单 #9。
SKIP_FILES = {'中森刑警_01_标准.png'}

# 2026-10-25 判据 35sj 配套开关：允许「整文件重写」时丢掉扫描产不出的 image 声明。
#   默认 False —— 丢掉声明属于**无声资产降级**（画面悄悄回落到旧 JPEG 兜底），
#   ⛔ 宁可拒绝写，也不要静默降级（与 _rewrite_rpy 里判据 35sg 同一取舍）。
ALLOW_DROP_DECLARATIONS = '--allow-drop-declarations' in sys.argv

# 🔴 2026-10-25（判据 35sv · 主人 m00450 授权）：**保留声明白名单**。
#   本脚本按扫描结果**整文件重写** `images_spr_png.rpy` 与映射表 CSV ⇒ 凡
#   「源件在盘、但版式规则产不出」的条目都会在重跑时无声消失。上一版只做到
#   「拒绝写」（_assert_no_declaration_drop），结果是**重跑永远跑不了**。
#   白名单把这些条目从「拒绝」升级为「保留」：断言放行，且重写时原样搬回
#   （rpy 声明块 ＋ 该条的 _SPR_SIZE ＋ CSV 行）。
#   登记口径：只登记「源件确实在盘、丢弃就是无声降级」的条目；
#   「已确认不要」的⛔ 不登记（那种一次性加 --allow-drop-declarations）。
KEEP_DECLARATIONS = frozenset([
    # 2026-10-25 **清空（4 → 0）**。历史沿革：
    #   ① `spr_yugao_21*` 9 条：21 系列已退役（图删、声明注释、CSV 9 行删）。
    #   ② `spr_miyako_01`／`spr_nakamori_01`：源件是「文件名即最终名」，
    #      已由「单件直挂」规则（FINAL_RE 段）自愈 ⇒ 不再需要白名单。
    #   ③ `spr_makkato_01_fe/_ti`：源件其实在
    #      `美术/透明底人物立绘/本轮成果-麦卡托-香月/表情差分_麦卡托鲇/09_疲惫_去背.png`
    #      ／`10_惊恐_去背.png`（与游戏内文件 **md5 全等**），只是 EMO_CODE 缺
    #      「疲惫/惊恐」两码 ⇒ 已补码（见 EMO_CODE['麦卡托鲇']），现在能产出。
    # 规则（判据 35sv／35tm）：**白名单只装「源件确实不在仓内」的条目**；
    #   能靠码表或直挂自愈的，一律不许进白名单（否则白名单会掩盖真缺口）。
])


def _skip_reason(name):
    """返回跳过原因（None ＝不跳过）。判据 35sv。

    🔴 2026-10-25（主人 m00450 授权）：`★` 开头的目录一律不进扫描面 —— 那是
    **展示／索引用目录**（例：`★全部立绘总览_20261023/`，内含 `_清单.md` ＋
    硬链接视图，其自述「文件为硬链接，源在各自成果包，本目录不额外占磁盘」），
    ⛔ 不是素材源。取证：该目录 269 张 png 里 165 张 `st_nlink>1`；按 md5 与
    `YYZA/game/images` 全库比对，141 张「独有」中 125 张是表情差分的
    **同图不同字节**版本（久保日纱 8 张 vs 在库 `spr_hiasa_01_*` 像素差 0.00~2.04），
    且其序号语义与本脚本 `NN→emo` 映射**不一致**（总览 03＝惊讶，本脚本 03＝悲伤）
    ⇒ 放进扫描面只会把表情配错、并撞出 122 条重名。

    用 `★` 前缀做**性质判据**，而不是往 SKIP_SEG 堆中文片段：未来任何新
    `★` 目录自动免疫，无需逐次登记（SKIP_SEG 留给「素材目录里要排除的一段」）。
    """
    if name in SKIP_SUB:
        return '内部目录 %s' % name
    for s in SKIP_SEG:
        if s in name:
            return '排除片段「%s」' % s
    if name.startswith('★'):
        return '★ 展示／索引目录'
    return None


def _is_skipped_dir(name):
    return _skip_reason(name) is not None

# 表情差分目录可能平铺在"本轮成果-麦卡托-香月"、"夕颜_透明底_成果包"等打包段下，
# 角色名只能从段内分词匹配（表情差分_香月实朝 / 夕颜_透明底_成果包 → 今镜夕颜）
def _find_role(dirpath):
    segs = dirpath.replace('\\', '/').split('/')
    # 优先扫"表情差分*"段（离文件最近，最可信）
    for seg in reversed(segs):
        if '表情差分' in seg:
            for piece in re.split(r'[-_]+', seg):
                piece = piece.strip()
                if not piece or piece == '表情差分':
                    continue
                if piece in CHAR_CODE:
                    return piece
                for name in CHAR_CODE:
                    if name.startswith(piece) and len(piece) >= 2:
                        return name
    # 退而求其次：其余段
    for seg in reversed(segs):
        for piece in re.split(r'[-_]+', seg):
            piece = piece.strip()
            if not piece:
                continue
            if piece in CHAR_CODE:
                return piece
            for name in CHAR_CODE:
                # 段名可能是角色名的前缀（麦卡托→麦卡托鲇）或子串（夕颜→今镜夕颜）
                if len(piece) >= 2 and (name.startswith(piece) or piece in name):
                    return name
    return None


def norm(name):
    return unicodedata.normalize('NFKC', name)


def main():
    if not os.path.isdir(SRC):
        raise SystemExit('缺少源目录: %s' % SRC)
    for d in (DST, DST_EXPR, DST_CL):
        os.makedirs(d, exist_ok=True)

    rows = []        # (类别, 源角色, 序号/服装, 游戏内文件名, 中文场景, 备注)
    sizes = {}       # image 名 -> (w, h)，用于 rpy 里的等比适配信息
    cl_pending = []  # (order, src, dst, role, cn_cl, dst_name) 服装差分延后落盘
    diff = []        # (image 名, 'new'|'changed'|'same') 落盘前比对，用于报增量
    done = skip = 0

    for dirpath, dirnames, filenames in os.walk(SRC):
        # 2026-10-25：目录级排除改为**明示**（原为静默 filter）——静默正是
        #   「新版全身被当成 01 版式」这类事故看不见的原因；与 L200 SKIP_FILES 同风格。
        for _d in [d for d in dirnames if _is_skipped_dir(d)]:
            print('  [SKIP-DIR] 目录级排除（整棵子树不扫）: %s  ← %s'
                  % (os.path.join(dirpath, _d), _skip_reason(_d)))
        dirnames[:] = [d for d in dirnames if not _is_skipped_dir(d)]
        is_expr_dir = '表情差分' in dirpath
        is_cl_dir = '服装差分' in dirpath
        for fn in sorted(filenames):
            if not fn.lower().endswith('.png'):
                skip += 1
                continue
            # 2026-10-19 文件名级排除（SKIP_FILES，主人拍板 C）：被裁定不接入
            #   的源件即使命中正则＋码表也不落盘，打日志明示不静默。
            if fn in SKIP_FILES:
                print('  [SKIP-EXCLUDE] 文件名级排除: %s' % os.path.join(dirpath, fn))
                skip += 1
                continue
            src = os.path.join(dirpath, fn)
            # ---- 表情差分（NN_中文_去背.png，位于"表情差分*"目录）----
            m = NN_RE.match(fn)
            if m and is_expr_dir:
                nn, cn_emo = m.group(1), m.group(2)
                # 目录段可能为：表情差分 / 表情差分_香月实朝 / 夕颜_透明底_成果包 等
                role = _find_role(dirpath)
                if role is None:
                    print('  [WARN] 无法定位角色，跳过表情差分: %s' % src)
                    skip += 1
                    continue
                emo = EMO_CODE.get(role, {}).get(cn_emo)
                if emo is None:
                    print('  [WARN] 未映射表情「%s」(%s)，跳过: %s' % (cn_emo, role, fn))
                    skip += 1
                    continue
                code = NORM_CODE[norm(role)]
                dst_name = 'spr_%s_01_%s.png' % (code, emo)
                dst = os.path.join(DST_EXPR, dst_name)
                diff.append((code + '_01_' + emo, _copy_track(src, dst)))
                _later_copy(src, dst)
                done += 1
                rows.append(['表情差分', role, nn, dst_name, cn_emo, '基01基准姿势'])
                sizes[dst_name[:-4]] = _size(src)
                print('  %-30s <- %s' % (dst_name, src))
                continue
            # ---- 服装差分（角色_服装_去背.png，位于"服装差分"目录；cut_ = _修复新图 修复版）----
            order = 1 if fn.startswith('cut_') else 0
            m = CL_RE.match(fn[4:] if order else fn)
            if m and is_cl_dir:
                role, cn_cl = m.group(1), m.group(2)
                rk = norm(role)
                if rk not in NORM_CODE:
                    print('  [WARN] 未知角色服装差分: %s' % src)
                    skip += 1
                    continue
                outfit = NFKC_CL.get(rk, {}).get(cn_cl)
                if outfit is None:
                    print('  [WARN] 未映射服装「%s」(%s)，跳过: %s' % (cn_cl, role, fn))
                    skip += 1
                    continue
                code = NORM_CODE[rk]
                dst_name = 'spr_%s_cl_%s.png' % (code, outfit)
                dst = os.path.join(DST_CL, dst_name)
                cl_pending.append((order, src, dst, role, cn_cl, dst_name))
                continue
            # ---- 主立绘（角色_NN_场景.png；跳过横图/半身 jpeg/多侍摩"没有椅子"变体）----
            m = MAIN_RE.match(fn)
            if m:
                role, nn, scene = m.group(1), m.group(2), m.group(3)
                rk = norm(role)
                if rk not in NORM_CODE:
                    print('  [WARN] 未知角色主立绘: %s' % src)
                    skip += 1
                    continue
                if '没有椅子' in fn:
                    print('  [SKIP] 变体跳过（取标准版）: %s' % fn)
                    skip += 1
                    continue
                code = NORM_CODE[rk]
                dst_name = 'spr_%s_%s.png' % (code, nn)
                dst = os.path.join(DST, dst_name)
                diff.append((code + '_' + nn, _copy_track(src, dst)))
                _later_copy(src, dst)
                done += 1
                rows.append(['主立绘', role, nn, dst_name, scene, '透明底覆盖同名JPEG'])
                sizes[dst_name[:-4]] = _size(src)
                print('  %-22s <- %s' % (dst_name, src))

    # ---- 服装差分延后落盘（order=1 修复版后写覆盖同名单图）----
    for order, src, dst, role, cn_cl, dst_name in sorted(cl_pending, key=lambda x: x[0]):
        if order == 1:
            # 修复版：剔除已入 rows 的普通版同名行，避免重复声明
            rows[:] = [r for r in rows if not (r[0] == '服装差分' and r[3] == dst_name)]
        diff.append((code_of(dst_name), _copy_track(src, dst)))
        _later_copy(src, dst)
        done += 1
        rows.append(['服装差分', role, '', dst_name, cn_cl, 'cl 服装层' + ('（修复版）' if order else '')])
        sizes[dst_name[:-4]] = _size(src)
        print('  %-30s <- %s' % (dst_name, src))

    # ✳ 2026-10-25（主人 m01125 授权 · 判据 35tm）单件直挂：
    #   文件名**已是最终名**的资产（NN→emo 版式产不出）按名直接登记。
    #   ⛔ 只补「版式规则产不出」的名字；已产出的保持原行不动（保重跑 no-op）。
    _EMO_ALL = set()
    for _d in EMO_CODE.values():
        _EMO_ALL.update(_d.values())
    _produced = set(r[3][:-4] for r in rows) | set(sizes)
    # 映射表里**已有人工登记的整行**（按文件名字典）：直挂若撞上它，
    #   一律沿用人工那行（⛔ 不用机器生成的 `—` 覆盖人的「源角色／中文场景」）。
    _csv_rows = {}
    if os.path.exists(MAP):
        with open(MAP, encoding='utf-8-sig', newline='') as fh:
            for r in csv.reader(fh):
                if len(r) >= 6:
                    _csv_rows[r[3]] = r
    for dirpath, dirnames, filenames in os.walk(SRC):
        dirnames[:] = [d for d in dirnames if not _is_skipped_dir(d)]
        for fn in sorted(filenames):
            mm = FINAL_RE.match(fn)
            if not mm:
                continue
            stem = mm.group(1)
            if stem in _produced:
                continue
            src = os.path.join(dirpath, fn)
            # ⭐ 直挂**不需要**码表：目标名就是文件名本身。角色只用于 CSV 的
            #   「源角色」列记账，识别不出就写 `—`（⛔ 不因角色未注册而丢资产）。
            role = _find_role(dirpath) or '—'
            emo = stem.rsplit('_', 1)[-1]
            if emo in _EMO_ALL:
                cat, dstdir = '表情差分', DST_EXPR
            else:
                cat, dstdir = '主立绘', DST
            dst_name = stem + '.png'
            dst = os.path.join(dstdir, dst_name)
            mnn = re.search(r'_(\d{2})(?:_|$)', stem)
            nm = mnn.group(1) if mnn else ''
            diff.append((stem, _copy_track(src, dst)))
            _later_copy(src, dst)
            done += 1
            rows.append(_csv_rows.get(dst_name)
                        or [cat, role, nm, dst_name, '标准',
                            '单件直挂（文件名即最终名）'])
            sizes[stem] = _size(src)
            _produced.add(stem)
            print('  %-30s <- %s  [直挂%s]' % (
                dst_name, src, '·沿用登记行' if dst_name in _csv_rows else ''))

    # ---- 增量报告（同名多写取最后一次；按 changed/new 排序输出）----
    final = {}
    for k, v in diff:
        final[k] = v
    _print_diff_report(final)
    _report_orphans(rows)
    print('\n复制完成：%d 张（跳过 %d）' % (done, skip))

    # 🔴 2026-10-25（判据 35sj 配套断言）：本脚本**整文件重写** rpy 与 CSV，
    #   凡是源目录扫描产不出来的声明（如 `spr_makkato_01_fe` 这类由专用流程落盘的变体），
    #   重跑就会静默消失。⛔ 宁可拒绝写，也不要静默丢声明。
    # 2026-10-25（判据 35sv 配套② · 主人 m00563 授权）：同名多写去重——
    #   扫描面里同一目标名被多个源件产出（如 `表情差分` 与 `表情差分_新版` 同序号），
    #   `_flush_copies()` 按队列顺序落盘 ⇒ 盘上赢的是**最后一次**；台账却把每一次都
    #   写进 CSV/rpy ⇒ 43 条同名重复行。这里按「取最后一次」对齐盘上事实。
    rows = _dedupe_rows(rows)

    _assert_no_declaration_drop(rows, RPY, MAP)
    # 校验通过后才真正复制图片（见 _later_copy 说明）
    _copied = _flush_copies()
    print('\n  ✅ 清单校验通过，已落盘图片 %d 张' % _copied)

    # ---- 保留声明（判据 35sv）：扫描产不出、但必须存活的条目原样搬回 ----
    kept_blocks, kept_sizes = _read_kept_blocks(RPY)
    kept_rows = _read_kept_rows(MAP)
    for _k, _v in kept_sizes.items():
        sizes.setdefault(_k, _v)
    if kept_rows or kept_blocks:
        print('  保留声明（KEEP_DECLARATIONS 白名单）: rpy %d 条 / CSV %d 行'
              % (len(kept_blocks), len(kept_rows)))

    # ---- 写映射表 CSV ----
    with open(MAP, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['类别', '源角色', '序号', '游戏内文件名', '中文场景', '备注'])
        w.writerows(sorted(rows + kept_rows, key=lambda r: r[3]))
    print('映射表:', MAP)

    # ---- 写 images_spr_png.rpy ----
    _rewrite_rpy(RPY, rows, sizes, kept_blocks)

    print('Ren\'Py 声明:', RPY)
    print('  主立绘 %d / 表情差分 %d / 服装差分 %d'
          % (sum(1 for r in rows if r[0] == '主立绘'),
             sum(1 for r in rows if r[0] == '表情差分'),
             sum(1 for r in rows if r[0] == '服装差分')))
    print('\n用法示例：show spr_fit_alpha("spr_kozuki_01")   /   show spr_kozuki_01_cl_coat')


def _size(src):
    try:
        im = Image.open(src)
        return im.size
    except Exception:
        return (0, 0)


# 2026-10-25 判据 35sj 配套：图片复制**延后**到「清单校验」之后执行。
#   原实现 copy2 发生在扫描阶段，早于 _assert_no_declaration_drop ⇒ 即便清单被拒绝，
#   图片也已被覆盖（守卫形同只保护台账）。改为入队后统一 flush。
_DEFERRED_COPIES = []


def _later_copy(src, dst):
    """延迟复制：先入队，main() 在清单校验通过后统一落盘。"""
    _DEFERRED_COPIES.append((src, dst))


def _flush_copies():
    for _src, _dst in _DEFERRED_COPIES:
        shutil.copy2(_src, _dst)
    _n = len(_DEFERRED_COPIES)
    _DEFERRED_COPIES.clear()
    return _n


def _copy_track(src, dst):
    """复制并判定变化：返回 'new'（dst 不存在）/ 'changed'（内容不同）/ 'same'"""
    if os.path.exists(dst):
        try:
            if hashlib.md5(open(src, 'rb').read()).digest() == \
               hashlib.md5(open(dst, 'rb').read()).digest():
                return 'same'
        except OSError:
            pass
        return 'changed'
    return 'new'


def code_of(dst_name):
    """'spr_kozuki_cl_cloak.png' -> 'kozuki_cl_cloak'"""
    return dst_name[4:-4]


def _print_diff_report(final):
    chg = sorted(k for k, v in final.items() if v == 'changed')
    new = sorted(k for k, v in final.items() if v == 'new')
    same = [k for k, v in final.items() if v == 'same']
    print('\n' + '=' * 68)
    print('增量：新增 %d 张 ｜ 内容更新 %d 张 ｜ 无变化 %d 张' % (len(new), len(chg), len(same)))
    if new:
        print('  【新增】' + ', '.join(new))
    if chg:
        print('  【更新】' + ', '.join(chg))
    print('=' * 68)


def _dedupe_rows(rows):
    """同名（r[3] = 游戏内文件名）多写 ⇒ 保留**最后一次**，与 _flush_copies 落盘顺序一致。

    ⚠️ 只做「同名」合并；同一角色不同序号/不同系列（如 `spr_yugao_01_*` 与
       `spr_yugao_21_*`）名字本就不同，不在此列——多版本共存靠**序号族**而非重复名。
    """
    last = {}
    dups = []
    conflict = []
    for r in rows:
        if r[3] in last:
            dups.append(r[3])
            if last[r[3]][4] != r[4]:
                conflict.append('%s（%s → %s）' % (r[3], last[r[3]][4], r[4]))
        last[r[3]] = r
    if dups:
        uniq = sorted(set(dups))
        print('  [DEDUPE] 同名多写 %d 处 / %d 个名字 —— 已按「取最后一次」合并：%s%s'
              % (len(dups), len(uniq), '、'.join(uniq[:6]), ' …' if len(uniq) > 6 else ''))
    if conflict:
        print('  [WARN] 同名不同义 %d 处（同一个游戏内文件名对应不同中文场景，请人工复核）：%s'
              % (len(conflict), '、'.join(conflict[:6])))
    return list(last.values())


def _assert_no_declaration_drop(rows, rpy, map_csv=None):
    """rpy／CSV 里已有、但本次扫描**产不出**的 image 条目 ⇒ 拒绝继续（判据 35sj/35sv）。

    为什么需要：`_rewrite_rpy()` 与映射表 CSV 都是按 `rows` **整文件重写**。任何
    不由本扫描器产出的条目（手工补的、或由专用流程落盘的变体，如 `spr_makkato_01_fe`）
    都会在重跑时**无声消失** —— 玩家面表现为立绘悄悄回落到旧 JPEG 兜底，脚本零报错。

    ⛔ 宁可拒绝写，也不要静默降级（同 `_rewrite_rpy` 里判据 35sg 的取舍）。

    判据 35sv（2026-10-25 主人 m00450 授权）：`KEEP_DECLARATIONS` 里的条目**不算丢**
    —— 它们会被 `_read_kept_blocks()`（rpy 声明块＋尺寸）与 `_read_kept_rows()`
    （CSV 行）原样搬回，故从缺集里剔除。同时**两侧都查**：只查 rpy 会漏掉白名单
    条目在映射表里的行（CSV 是与 rpy 同一批台账）。

    确认可以丢其余条目时，显式加 `--allow-drop-declarations`。
    """
    existing = set()
    if os.path.exists(rpy):
        text = io.open(rpy, encoding='utf-8', errors='ignore').read()
        existing |= set(re.findall(r'^image\s+(spr_[A-Za-z0-9_]+)\s*=', text, re.M))
    if map_csv and os.path.exists(map_csv):
        with io.open(map_csv, encoding='utf-8-sig', newline='') as _f:
            for _r in csv.reader(_f):
                if len(_r) >= 6 and _r[3].lower().endswith('.png'):
                    existing.add(_r[3][:-4])
    produced = set(r[3][:-4] for r in rows)
    missing = sorted(n for n in existing - produced if n not in KEEP_DECLARATIONS)
    if not missing:
        return
    head = '\n'.join('    · %s' % n for n in missing[:20])
    more = '\n    …（共 %d 条，仅列前 20）' % len(missing) if len(missing) > 20 else ''
    kept_note = ''
    if KEEP_DECLARATIONS:
        kept_note = ('   白名单 KEEP_DECLARATIONS 共 %d 条（会自动保留，不在此列）：%s\n'
                     % (len(KEEP_DECLARATIONS), ', '.join(sorted(KEEP_DECLARATIONS))))
    msg = ('⛔ 拒绝写入 %s：本次扫描产不出下列 %d 条 image 声明，重跑会**静默删除**它们：\n'
           '%s%s\n'
           '%s'
           '   这类声明多由专用流程落盘（例：`spr_makkato_01_fe` 面部特写变体，\n'
           '   见 tools/spr_png_import.py 的 SKIP_SEG=\'新版全身\' 说明）。\n'
           '   处置：① 补上对应源目录／版式规则后重跑；\n'
           '         ② 源件确实在盘、只是版式产不出 ⇒ 登记进 KEEP_DECLARATIONS；\n'
           '         ③ 确认可丢 ⇒ 加 --allow-drop-declarations 显式放行。\n'
           % (rpy, len(missing), head, more, kept_note)
           + '\n    本次**未复制任何图片**、未写 CSV/rpy（复制已延后到本校验之后）。\n')
    if ALLOW_DROP_DECLARATIONS:
        print('  [WARN] --allow-drop-declarations 已放行，将删除 %d 条声明:' % len(missing))
        for n in missing:
            print('    - %s' % n)
        return
    raise SystemExit(msg)



def _report_orphans(rows):
    """YYZA 里存在、但本次扫描未覆盖的立绘 PNG（只报不删，避免误删仍在引用的资源）"""
    keep = set(code_of(r[3]) for r in rows)
    dirs = [(DST, ''), (DST_EXPR, 'expr'), (DST_CL, 'cl')]
    orph = []
    for d, tag in dirs:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith('.png'):
                continue
            key = fn[4:-4]
            # 根目录只比 01-05 主立绘，expr/cl 比各自全量
            if not tag and not re.match(r'^spr_[a-z]+_\d{2}$', key):
                continue
            if key not in keep:
                orph.append(tag + '/' + fn if tag else fn)
    if orph:
        print('⚠️ 孤立文件 %d 个（本次源目录无对应，未删除，请人工确认是否清理）:' % len(orph))
        for o in orph:
            print('    %s' % o)
    else:
        print('孤立文件：0（YYZA 与源目录完全对齐）')



def _subdir(cat):
    return 'expr' if cat == '表情差分' else ('cl' if cat == '服装差分' else '')


def _read_kept_blocks(rpy):
    """从**现存** rpy 里抽出白名单条目的声明块与尺寸（判据 35sv）。

    返回 (blocks, sizes)：blocks[name] ＝ `# [类别] …` 注释行 ＋ `image … = …` 行；
    sizes[name] ＝ (w, h)。抽取按「向上吞掉连续的 `# [` 注释行」实现 ——
    保留段自己的段头注释以 `##` 开头，不会被吞进来 ⇒ 二轮重跑幂等。
    """
    blocks, sizes = {}, {}
    if not os.path.exists(rpy):
        return blocks, sizes
    text = io.open(rpy, encoding='utf-8', errors='ignore').read()
    rpy_lines = text.split('\n')
    for i, ln in enumerate(rpy_lines):
        m = re.match(r'^image\s+(spr_[A-Za-z0-9_]+)\s*=', ln)
        if not m or m.group(1) not in KEEP_DECLARATIONS:
            continue
        j = i
        while j > 0 and rpy_lines[j - 1].startswith('# ['):
            j -= 1
        blocks[m.group(1)] = '\n'.join(rpy_lines[j:i + 1])
    for m in re.finditer(r'^\s*_SPR_SIZE\["(spr_[A-Za-z0-9_]+)"\]\s*=\s*\((\d+),\s*(\d+)\)',
                         text, re.M):
        if m.group(1) in KEEP_DECLARATIONS:
            sizes[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return blocks, sizes


def _read_kept_rows(map_csv):
    """从**现存**映射表里抽出白名单条目对应的 CSV 行（判据 35sv）。"""
    kept = []
    if not map_csv or not os.path.exists(map_csv):
        return kept
    with io.open(map_csv, encoding='utf-8-sig', newline='') as f:
        for r in csv.reader(f):
            if len(r) >= 6 and r[3].lower().endswith('.png') and r[3][:-4] in KEEP_DECLARATIONS:
                kept.append(r)
    return kept


def _rewrite_rpy(RPY, rows, sizes, kept_blocks=None):
    """干净重写 images_spr_png.rpy（含按类别落子目录的 image 声明 + 尺寸查表适配）"""
    # 🔴 2026-10-25 判据 35sg（C 方案第二道保险）：
    #   三表已拆到 images_spr_bbox.rpy；若目标文件里**又**出现了三表条目，
    #   说明有人把三表粘回了这个「import 会整文件重写」的文件
    #   ⇒ 重跑导入会静默清空它们（且不报错、画面悄悄降级）。
    #   ⛔ 宁可拒绝写，也不要静默降级。
    if os.path.exists(RPY):
        _cur = io.open(RPY, encoding='utf-8', errors='ignore').read()
        _hit = [s for s in ('_SPR_FIG[', '_SPR_BBOX[', '_SPR_SERIES_DISP_H[')
                if s in _cur]
        if _hit:
            raise SystemExit(
                '⛔ 拒绝写入 %s：检测到 bbox 三表条目 %s\n'
                '   三表应位于 images_spr_bbox.rpy（判据 35sg）。\n'
                '   请先把这三段从本文件移走，再重跑导入。'
                % (RPY, ' '.join(_hit)))
    with open(RPY, 'w', encoding='utf-8') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## 透明底立绘（PNG-24 真 alpha）声明 —— 由 tools/spr_png_import.py 生成，勿手改\n')
        f.write('## 共 %d 张（其中 %d 条为 KEEP_DECLARATIONS 保留声明）。与 images_spr.rpy 同为 init offset 0，本文件按加载序（字母序靠后）\n' % (len(rows) + len(kept_blocks or {}), len(kept_blocks or {})))
        f.write('## 后声明同名 image，覆盖 JPEG 伪立绘的 01-05；06-20 仍走旧 JPEG 兜底。\n')
        # 2026-10-25（判据 35sv 配套③）：生产文件里手工加的两句「三表已拆走」提示
        #   必须由模板产出，否则每次重跑都会把它抹掉（信息丢失且不报错）。
        f.write('## 🔴 人物包围盒三表 ＋ crop 版 `spr_fit_alpha` **已拆到 `images_spr_bbox.rpy`**\n')
        f.write('##   （判据 35sg：本文件被 import 整文件重写，三表放这里会被清空且不报错）\n')
        f.write('init offset = 0\n\n')
        f.write('## ---- spr_fit_alpha：透明底立绘等比适配（查表法，不依赖 fit=contain）----\n')
        f.write('## RenPy 8.5.3 Transform 无 fit 参数；每张图原始尺寸记入 _SPR_SIZE，\n')
        f.write('## 适配时按 原宽=(h/原高)*原宽 等比计算，透明底无矩形边、居中即可。\n')
        f.write('## 用法（2026-09-14 真机验证）：\n')
        f.write('##   show expression spr_fit_alpha("spr_kozuki_01") as spr_p at center\n')
        f.write('##   show expression spr_fit_alpha("spr_kozuki_01_mk") as spr_p at center  # 表情差分\n')
        f.write('##   show expression spr_fit_alpha("spr_hiasa_cl_dungeon") as spr_p at center  # 服装差分\n')
        f.write('##   hide spr_p\n')
        f.write('##   # 或等价：$ renpy.show("spr_p", what=spr_fit_alpha("spr_kozuki_01"))\n')
        f.write('## ⚠️ 不可写 `show spr_fit_alpha("spr_kozuki_01")`（缺 expression 关键字）——\n')
        f.write('##    RenPy 会按 image 名解析而失败，画面落到同一张，换表情/服装不生效。\n')
        f.write('init python:\n')
        f.write('    _SPR_SIZE = {}\n')
        for name, (w, h) in sorted(sizes.items()):
            f.write('    _SPR_SIZE["%s"] = (%d, %d)\n' % (name, w, h))
        f.write('\n')
        f.write('    def spr_fit_alpha(img, h=1040):\n')
        f.write('        \"\"\"薄壳：转发到 `spr_fit_alpha_bbox`（crop 版，按人物 bbox ＋ 系列对齐）。\n')
        f.write('\n')
        f.write('        🔴 2026-10-25 判据 35sg：本文件是 import 的**整文件重写产物**\n')
        f.write('        ⇒ 重跑导入会覆盖本函数 ⇒ 真正的实现必须放在独立文件\n')
        f.write('        `images_spr_bbox.rpy`（`spr_fit_alpha_bbox`），本函数只做转发。\n')
        f.write('        \"\"\"\n')
        f.write('        return spr_fit_alpha_bbox(img, h=h)\n\n')
        f.write('## ---- 透明底立绘图像声明 ----\n')
        for cat, role, nn, dst_name, scene, note in sorted(rows, key=lambda r: r[3]):
            if cat == '主立绘':
                f.write('# [主] %s  %s\n' % (dst_name, scene))
            elif cat == '表情差分':
                f.write('# [表] %s  %s\n' % (dst_name, scene))
            else:
                f.write('# [服] %s  %s\n' % (dst_name, scene))
            sub = _subdir(cat)
            path = 'images/spr/%s' % dst_name if not sub else 'images/spr/%s/%s' % (sub, dst_name)
            f.write('image %s = "%s"\n' % (dst_name[:-4], path))
        # ---- 保留声明（判据 35sv）：扫描产不出的条目原样搬回，⛔ 不参与生成 ----
        if kept_blocks:
            f.write('\n## ---- 保留声明（本次扫描产不出，由 KEEP_DECLARATIONS '
                    '白名单保护；判据 35sv）----\n')
            f.write('##   这些 image 由专用流程／手工落盘，整文件重写时原样搬运。\n')
            for _name in sorted(kept_blocks):
                f.write(kept_blocks[_name] + '\n')



if __name__ == '__main__':
    main()