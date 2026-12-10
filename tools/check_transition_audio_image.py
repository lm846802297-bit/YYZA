# -*- coding: utf-8 -*-
"""
check_transition_audio_image.py —— 转场/音频/图像声明三维度门禁

维度①：with 转场引用有效性
  - 内置转场（Dissolve/Fade/Slide/Wipe/VDissolve/HSlide/VSlide/Pause/Window/etc）自动豁免
  - 自定义转场须有 define/image 定义
维度②：play sound 音频文件在盘
维度③：image tag 冲突
  - 同一 tag 被多个不同图像声明覆盖（不同文件路径）

退出码：0=全绿 / 1=有候选 / 2=没查到
"""
import os, re, sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game')

# ── 维度①：with 转场引用 ─────────────────────────────────────
# Ren'Py 内置转场（自动豁免）
BUILTIN_TRANSITIONS = {
    'Dissolve', 'dissolve', 'Fade', 'fade', 'Slide', 'slide',
    'Wipe', 'wipe', 'VDissolve', 'vdissolve', 'HSlide', 'hslide',
    'VSlide', 'vslide', 'Pause', 'pause', 'Window', 'window',
    'Move', 'move', 'Transform', 'transform', 'Linear', 'linear',
    'Quad', 'quad', 'Cubic', 'cubic', 'InOutQuad', 'inoutquad',
    'InOutCubic', 'inoutcubic', 'InQuad', 'inquad', 'OutQuad',
    'outquad', 'InCubic', 'incubic', 'OutCubic', 'outcubic',
    'InOutSine', 'inoutsine', 'InSine', 'insine', 'OutSine',
    'outsine', 'InOutExpo', 'inoutexpo', 'InExpo', 'inexpo',
    'OutExpo', 'outexpo', 'InOutCirc', 'inoutcirc', 'InCirc',
    'incirc', 'OutCirc', 'outcirc', 'InOutBack', 'inoutback',
    'InBack', 'inback', 'OutBack', 'outback', 'InOutElastic',
    'inoutelastic', 'InElastic', 'inelastic', 'OutElastic',
    'outelastic', 'InOutBounce', 'inoutbounce', 'InBounce',
    'inbounce', 'OutBounce', 'outbounce', 'ImageDissolve',
    'imagedissolve', 'Pixellate', 'pixellate', 'None', 'none',
}

WITH_RE = re.compile(r'^\s*with\s+(\w+)\s*[(:]')

def collect_defined_names():
    """收集全库 define/image/screen/Python赋值定义名。"""
    names = set()
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    # define <name> = ...
                    m = re.match(r'^define\s+(\w+)\s*=', line)
                    if m:
                        names.add(m.group(1))
                    # image <name> = ...
                    m = re.match(r'^image\s+(\w+)\s*=', line)
                    if m:
                        names.add(m.group(1))
                    # screen <name>
                    m = re.match(r'^screen\s+(\w+)', line)
                    if m:
                        names.add(m.group(1))
                    # Python 赋值 <name> = ...（如 chapter_title = renpy.curry(...)）
                    # 允许前导缩进（init 块内），收集顶格或缩进的赋值
                    m = re.match(r'^\s*(\w+)\s*=\s*(?:renpy\.|ChapterTitle|Fade|Dissolve|Slide|Pause|Window)', line)
                    if m:
                        names.add(m.group(1))
    return names

def check_with_transitions():
    """检查 with 语句引用的转场是否定义。"""
    issues = []
    defined = collect_defined_names()
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = WITH_RE.match(line)
                    if m:
                        name = m.group(1)
                        # 过滤 Python 文件管理器（with open(...))
                        if name == 'open':
                            continue
                        # 过滤 Python 其他内置（with io.open 等）
                        if name in ('io', 'contextlib', 'warnings'):
                            continue
                        if name in BUILTIN_TRANSITIONS:
                            continue
                        if name in defined:
                            continue
                        issues.append(
                            f'{rel}:{ln} with "{name}" 未找到对应定义'
                        )
    return issues

# ── 维度②：play sound 音频文件在盘 ──────────────────────────
PLAY_SOUND_RE = re.compile(r'^\s*play\s+sound\s+["\']([^"\']+)["\']')

def check_play_sound():
    """检查 play sound 语句引用的音频文件是否存在。"""
    issues = []
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = PLAY_SOUND_RE.match(line)
                    if m:
                        path = m.group(1)
                        full = os.path.join(GAME_DIR, path)
                        if not os.path.isfile(full):
                            issues.append(
                                f'{rel}:{ln} play sound "{path}" 文件不存在'
                            )
    return issues

# ── 维度③：image tag 冲突 ───────────────────────────────────
# image tag_name = "path1" 或 image tag_name = Displayable(...)
IMAGE_DEF_RE = re.compile(r'^image\s+(\w+)\s*=\s*["\']([^"\']+)["\']')

def check_image_tag_conflict():
    """检查同一 image tag 是否被多个不同路径声明覆盖。
    
    跳过模式：
    - .jpg vs .png（立绘格式替换，设计内）
    - 同一文件名不同扩展名（.jpg/.png 是同一立绘的不同格式）
    """
    issues = []
    tag_paths = {}  # tag -> {path1, path2, ...}
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = IMAGE_DEF_RE.match(line)
                    if m:
                        tag = m.group(1)
                        path = m.group(2)
                        if tag not in tag_paths:
                            tag_paths[tag] = {}
                        if path not in tag_paths[tag]:
                            tag_paths[tag][path] = []
                        tag_paths[tag][path].append((rel, ln))

    for tag, paths in tag_paths.items():
        if len(paths) > 1:
            # 检查是否全是同一文件名不同扩展名（.jpg vs .png）
            basenames = set()
            for path in paths:
                basename_noext = os.path.splitext(os.path.basename(path))[0]
                basenames.add(basename_noext)
            # 如果所有路径的 basename（去掉扩展名）都相同 → 设计内格式替换，跳过
            if len(basenames) == 1:
                continue
            path_list = ' vs '.join(
                [f'"{p}"({locs[0][0]}:{locs[0][1]})' for p, locs in paths.items()]
            )
            issues.append(
                f'image tag "{tag}" 被多个不同路径声明覆盖: {path_list}'
            )
    return issues

# ── 主入口 ───────────────────────────────────────────────────
def main():
    with_issues = check_with_transitions()
    sound_issues = check_play_sound()
    image_issues = check_image_tag_conflict()

    total = len(with_issues) + len(sound_issues) + len(image_issues)

    if total == 0:
        print('[check_transition_audio_image] ✅ 维度①②③ 全部通过'
              '（with 转场/play sound 音频/image tag 冲突 均无问题）')
        return 0

    print(f'[check_transition_audio_image] 🔶 {total} 处候选需人工复核：')
    for issue in with_issues:
        print(f'  ① with: {issue}')
    for issue in sound_issues:
        print(f'  ② play-sound: {issue}')
    for issue in image_issues:
        print(f'  ③ image-tag: {issue}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
