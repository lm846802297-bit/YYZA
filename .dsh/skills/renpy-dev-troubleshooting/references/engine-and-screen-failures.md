## 2. 启动崩溃：完整替换 gui.rpy 时漏变量

### 症状
```
AttributeError: 'StoreModule' object has no attribute 'button_width'
  File "renpy/common/00gui.rpy", line 559, in _gui_images
```
或黑屏 + 右下角出现默认 Ren'Py 菜单（4 个按钮）。

### 根因
项目自建的 `gui.rpy` 是**完整替换**官方模板，但只定义了自己要用的变量。
`renpy/common/00gui.rpy` 在初始化（含 `_gui_images()`）时会引用**整套**默认变量，
缺一个崩一个——修完 `button_width` 会接着崩 `button_height`、`text_size`…… 约 100 个。

### 修法
补齐 `renpy/common/00gui.rpy` 会用到的全部 `gui.*`。必需清单（按类分组）：

- **颜色**：`idle_small_color`、`hover_muted_color`、`interface_text_color`
- **字体**：`interface_text_font`、`button_text_font`、`choice_button_text_font`
- **字号**：`text_size`、`name_text_size`、`interface_text_size`、`label_text_size`、`notify_text_size`、`title_text_size`、`button_text_size`、`quick_button_text_size`、`choice_button_text_size`、`slot_button_text_size`
- **菜单背景**：`main_menu_background`、`game_menu_background`（无图给 `None`）
- **对话布局**：`textbox_height`、`textbox_yalign`、`name_xpos/ypos/xalign`、`namebox_width/height/borders/tile`、`dialogue_xpos/ypos/width`、`dialogue_text_xalign`
- **按钮**：`button_width/height/borders/tile`、`button_text_font/size/xalign`、`button_text_{idle,hover,selected,insensitive}_color`、`radio_button_borders`、`check_button_borders`、`confirm_button_text_xalign`、`page_button_borders`、`quick_button_borders`、`quick_button_text_{idle,selected}_color`
- **选项按钮**：`choice_button_width/height/tile/borders`、`choice_button_text_font/size/xalign`、`choice_button_text_{idle,hover,insensitive}_color`
- **存档槽**：`slot_button_width/height/borders`、`slot_button_text_size/xalign`、`slot_button_text_{idle,selected_idle,selected_hover}_color`、`gui.file_slot_cols/rows`、`config.thumbnail_width/height`
- **间距**：`navigation_xpos`、`skip_ypos`、`notify_ypos`、`choice_spacing`、`navigation_spacing`、`pref_spacing`、`pref_button_spacing`、`page_spacing`、`slot_spacing`、`main_menu_text_xalign`
- **框架**：`frame_borders`、`confirm_frame_borders`、`skip_frame_borders`、`notify_frame_borders`、`frame_tile`
- **进度条**：`bar_size`、`scrollbar_size`、`slider_size`、`bar_borders`、`scrollbar_borders`、`slider_borders`、`vbar_borders`、`vscrollbar_borders`、`vslider_borders`、`unscrollable`
- **历史**：`config.history_length`、`history_height`、`history_spacing`、`history_name_xpos/ypos/width/xalign`、`history_text_xpos/ypos/width/xalign`
- **NVL**：`nvl_borders`、`nvl_list_length`、`nvl_height`、`nvl_spacing`、`nvl_name_xpos/ypos/width/xalign`、`nvl_text_xpos/ypos/width/xalign`、`nvl_thought_xpos/ypos/width/xalign`、`nvl_button_xpos/xalign`

> 基准：官方模板在 `C:/Renpy/renpy-8.5.3-sdk/gui/game/gui.rpy`——**可以照着抄名字，但不要照抄 `gui.scale()`**（见下节）。

---

## 3. 🔴 陷阱：Ren'Py 8.5.3 里 **不存在 `gui.scale()`**

官方 SDK 模板 `gui/game/gui.rpy` 里到处是 `define gui.text_size = gui.scale(22)`，
但 **引擎从未定义 `gui.scale`**：

- 全目录 grep `def scale`：只有 `00gui.rpy:549`，那是 `_gui_images()` 内的**嵌套局部函数**，不是 gui API
- `renpy/gui.py` 无 `scale`；`gui.init()`（`00gui.rpy:32`）也不创建它

→ **照抄模板 = 照抄 bug**，运行时 `AttributeError: 'StoreModule' object has no attribute 'scale'`。

### 修法：自定义等价缩放，别调 gui.scale

```renpy
init python:
    def _gs(n):
        """等价 gui.scale：官方模板基准 1280×720 ×1.5 → 1920×1080。"""
        return int(n * 1.5)

    gui.text_size = _gs(22)
    gui.button_borders = Borders(_gs(4), _gs(4), _gs(4), _gs(4))
    ...
```

比例 = 你的分辨率宽 / 1280。**不要试图把 `gui.scale` 塞进 `init python:` 绕过**——
函数根本不存在，放哪都崩（这是踩过的坑：误判为 define 时序问题，白修一轮）。

---

## 4. 🔴 引擎按「固定屏幕名」查找 —— 自创命名会静默回退

Ren'Py **不按调用关系找屏幕，而按约定名**。项目自建 UI 时若用 `xxx_screen` 之类
自定义名，引擎认不出 → **静默回退到内置旧版实现**（黑底 + 右下角 4 个小按钮 /
灰底 say / 文字挤左上），且**不报任何错**。

| 引擎钩子 | 引擎要找的名字 | 找错/找不到的后果 |
|---|---|---|
| 启动主菜单 | `label main_menu` → `label main_menu_screen` → `screen main_menu` → 旧版 layout | 黑底 + 右下角 4 个小按钮的旧版菜单 |
| `say` 语句 | `screen say(who, what)` | 内置 say：灰底、文字挤左上 |
| `menu` 语句 | `screen choice(items)` | 内置 choice |
| `renpy.notify()` | `screen notify(message)` | 内置 notify |
| ESC / 游戏菜单 | 变量 `_game_menu_screen`（**默认 None**） | ESC 完全无反应 |
| `ShowMenu(name)` | `screen <name>`（**严格同名**） | 找不到则 `jump expression name` → 报错 |

**修法**：为项目自定义屏幕补一层「引擎约定名」适配屏。例：

```renpy
screen main_menu():
    tag main_menu
    use main_menu_screen          # 实际布局仍用项目自定义屏

screen say(who, what):
    window:
        id "window"               # id 是引擎锚点，不可改名
        background Solid(gui.secondary_color)
        xfill True
        yalign 1.0
        xpadding 80
        ypadding 30
        vbox:
            spacing 10
            if who is not None:
                text who:
                    id "who"
                    size 30
                    color gui.accent_color
            text what:
                id "what"
                size 28
                color gui.text_color

screen choice(items):
    vbox:
        xalign 0.5
        yalign 0.5
        spacing 26
        for item in items:
            textbutton item.caption action item.action
```

`ShowMenu` 的目标名要**逐字对齐**已有 screen 名（`ShowMenu("preferences")` 在只有
`preferences_screen` 的项目里是错的）。ESC 入口在 `options.rpy`：
`define _game_menu_screen = "game_menu_screen"`。

---

---

> ## 📑 下沉指针表（2026-11-14 深度瘦身 · 读不到的节在这里）
>
> 本文件只留**高频排障主干**（§1 验证命令 / §2 启动崩溃 / §3 gui.scale / §4 固定屏幕名）。
> §5 及之后的**低频细节**已逐字下沉到 `references/排障细节与决策树.md`，**编号未变**，按需读它。
>
> | 节 | 主题 | 位置 |
> | --- | --- | --- |
> | §5 | 语句级坑（lint 警告） | `references/排障细节与决策树.md` |
> | §6 | 截图验证环（UI 类唯一可靠验证） | 同上 |
> | §7 | 本项目实测其他 .rpy 坑 | 同上 |
> | §8 | 排障决策树 | 同上 |
> | §10 | 铁律 | 同上 |
> | §11 | lint 传 game 目录＝「0 images」假报告（35rj①） | 同上 |
> | §12 | 查引擎行为检索顺序：先 .py 再 .pyx（35wa） | 同上 |
>
> **§1–§4 仍在上方本文件内**（排障第一入口，单次 get_skill 可读全）。

## 5. 🔴 screen `default` 只在 show 时求值一次 —— 状态驱动屏必须用屏体 `$`

**症状**：屏上文字/数值全程不出现或停在旧值；`store` 里的变量其实一直在变（打字机、计时、外部状态）。

**根因**：screen 块内 `default _x = ...` 在 **show 那一刻求值一次**并固化；之后脚本层写 `store.x` 与屏面无关。

**修法**：需要随状态变化的屏变量写成屏体赋值（每帧重读）：

```renpy
screen foo():
    $ _x = getattr(store, "x", "")
```

`default` 只用于 show 后不变的静态值。⛔ `hide+show` 重显只会冻结在重显那刻的快照，不是修法。

**取证套路**：同一探针在 t1/t2 各截一帧＋写 store 状态日志；若两帧同 hash 而 store 已变 ⇒ 命中本陷阱；再叠一个「屏体 `$`」对照屏，应逐帧变化。

**实例**：《有翼之暗》章名卡 2026-10-08 起 9 处空框，2026-11-18 修复（提交 `d2a3ee13`，回归器 `tools/check_chapter_nine.py`）。
