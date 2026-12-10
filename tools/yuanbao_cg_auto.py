"""
元宝桌面应用 - CG图片生成自动化脚本
使用 pyautogui 模拟鼠标点击和键盘输入
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import pyautogui
import time
import os
from PIL import ImageGrab
import json

# 配置
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), '..', 'screenshots', 'yuanbao')
CLICK_INTERVAL = 0.3  # 点击间隔（秒）
WAIT_BEFORE_ACTION = 1  # 点击前等待时间

def find_yuanbao_window():
    """找到元宝窗口并激活"""
    try:
        import pygetwindow as gw
        windows = gw.getWindowsWithTitle('元宝')
        print(f"\n找到 {len(windows)} 个元宝窗口:")

        for i, w in enumerate(windows):
            print(f"  [{i+1}] 标题: '{w.title}'")
            print(f"      位置: left={w.left}, top={w.top}, width={w.width}, height={w.height}")
            print(f"      是否最小化: {w.is_minimized}")
            print(f"      是否最大化: {w.is_maximized}")
            print(f"      是否可见: {w.is_visible}")

        # 选择第一个可见且尺寸正常的窗口
        for w in windows:
            if w.is_visible and w.width > 400 and w.height > 300:
                print(f"\n激活窗口: {w.title}")
                w.activate()
                time.sleep(0.5)
                return w

        # 如果没找到合适的，尝试激活任意窗口
        if windows:
            print(f"\n无合适窗口，尝试激活第一个...")
            windows[0].activate()
            time.sleep(0.5)
            return windows[0]

        return None
    except Exception as e:
        print(f"查找窗口失败: {e}")
        return None

def get_screen_bounds():
    """获取屏幕边界"""
    return pyautogui.size()

def save_screenshot(path, region=None):
    """保存当前屏幕截图"""
    if region:
        screenshot = ImageGrab.grab(region)
    else:
        screenshot = ImageGrab.grab()
    screenshot.save(path)
    print(f"截图已保存: {path} ({screenshot.size})")
    return screenshot

def wait_for_stable(seconds=2):
    """等待界面稳定"""
    time.sleep(seconds)

def click_at(x, y):
    """在指定坐标点击"""
    pyautogui.click(x, y)
    time.sleep(CLICK_INTERVAL)

def double_click_at(x, y):
    """在指定坐标双击"""
    pyautogui.doubleClick(x, y)
    time.sleep(CLICK_INTERVAL)

def type_text(text):
    """输入文本"""
    pyautogui.write(text, interval=0.02)

def paste_text(text):
    """粘贴文本（通过剪贴板）"""
    pyautogui.hotkey('ctrl', 'c')  # 先复制空操作确保剪贴板干净
    pyautogui.hotkey('ctrl', 'v')  # 这个需要先复制
    time.sleep(0.3)

def copy_to_clipboard(text):
    """复制文本到剪贴板"""
    pyautogui.hotkey('ctrl', 'c')  # 先清空
    # pyautogui 不支持直接设置剪贴板，使用 win32clipboard
    import win32clipboard
    win32clipboard.OpenClipboard()
    win32clipboard.EmptyClipboard()
    win32clipboard.SetClipboardText(text)
    win32clipboard.CloseClipboard()
    print(f"已复制到剪贴板: {text[:30]}...")

def generate_cg_flow(prompt_text, output_filename, input_box_pos=None, generate_btn_pos=None):
    """执行CG生成完整流程"""
    print(f"\n{'='*50}")
    print(f"开始生成CG: {output_filename}")
    print(f"提示词: {prompt_text}")
    print(f"{'='*50}\n")

    # 1. 激活元宝窗口
    window = find_yuanbao_window()
    if not window:
        print("错误: 无法找到元宝窗口")
        return False

    time.sleep(1)

    # 2. 定位输入框（如果用户还没提供）
    if not input_box_pos:
        print("\n步骤1: 定位输入框")
        print("请将鼠标移动到元宝的提示词输入框，然后按回车确认坐标")
        input("准备就绪后按回车...")
        input_box_pos = pyautogui.position()
        print(f"输入框位置: {input_box_pos}")

    # 3. 定位生成按钮（如果用户还没提供）
    if not generate_btn_pos:
        print("\n步骤2: 定位生成按钮")
        print("请将鼠标移动到元宝的'生成'按钮，然后按回车确认坐标")
        input("准备就绪后按回车...")
        generate_btn_pos = pyautogui.position()
        print(f"生成按钮位置: {generate_btn_pos}")

    # 4. 点击输入框
    print(f"\n步骤3: 点击输入框 ({input_box_pos.x}, {input_box_pos.y})")
    click_at(input_box_pos.x, input_box_pos.y)
    wait_for_stable(0.5)

    # 5. 输入提示词
    print(f"\n步骤4: 输入提示词")
    copy_to_clipboard(prompt_text)
    time.sleep(0.3)
    pyautogui.hotkey('ctrl', 'v')  # 粘贴
    wait_for_stable(1)

    # 6. 点击生成按钮
    print(f"\n步骤5: 点击生成按钮 ({generate_btn_pos.x}, {generate_btn_pos.y})")
    click_at(generate_btn_pos.x, generate_btn_pos.y)

    # 7. 等待生成完成
    print(f"\n步骤6: 等待图片生成...")
    print("(图片生成通常需要15-30秒，请耐心等待)")
    wait_for_stable(25)

    # 8. 截图保存结果
    print(f"\n步骤7: 保存结果截图")
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    screenshot_path = os.path.join(SCREENSHOT_DIR, f"{output_filename}.png")
    save_screenshot(screenshot_path)

    print(f"\n{'='*50}")
    print(f"完成！截图已保存: {screenshot_path}")
    print(f"{'='*50}\n")

    return True

def interactive_coordinate_picker():
    """交互式坐标选择工具"""
    print("\n=== 坐标选择工具 ===")
    print("移动鼠标到目标位置，按空格键记录坐标")
    print("按 ESC 退出")
    print()

    recorded_positions = []

    while True:
        try:
            x, y = pyautogui.position()

            # 显示当前坐标
            print(f"\r当前坐标: ({x}, {y})", end='', flush=True)

            # 检测空格键按下
            import msvcrt
            if msvcrt.kbhit():
                key = msvcrt.getch()
                if key == b' ':  # 空格键
                    recorded_positions.append((x, y))
                    print(f"\n✓ 已记录坐标: ({x}, {y})")
                    time.sleep(0.3)
                elif key == b'\x1b':  # ESC键
                    print("\n已退出坐标选择工具")
                    break

            time.sleep(0.1)

        except KeyboardInterrupt:
            print("\n已退出")
            break
        except Exception as e:
            print(f"\n错误: {e}")
            break

    return recorded_positions

def main():
    print("=== 元宝CG生成自动化工具 ===")
    print(f"屏幕尺寸: {pyautogui.size()}")
    print(f"截图目录: {SCREENSHOT_DIR}")
    print()

    # 创建截图目录
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    # 主菜单
    print("请选择操作:")
    print("1. 自动定位坐标（选择按钮/输入框位置）")
    print("2. 生成CG（完整流程，需要先生成坐标）")
    print("3. 手动测试点击")
    print("4. 查看帮助")
    print("5. 退出")
    print()

    choice = input("请输入选项 (1-5): ").strip()

    if choice == "1":
        positions = interactive_coordinate_picker()
        # 保存坐标到文件供后续使用
        if positions:
            config_path = os.path.join(SCREENSHOT_DIR, 'yuanbao_coords.json')
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'timestamp': time.time(),
                    'positions': positions,
                    'screen_size': list(pyautogui.size())
                }, f, ensure_ascii=False, indent=2)
            print(f"\n坐标已保存到: {config_path}")

    elif choice == "2":
        # 加载已保存的坐标
        config_path = os.path.join(SCREENSHOT_DIR, 'yuanbao_coords.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            print(f"已加载保存的坐标配置（{len(config.get('positions', []))}个位置）")
        else:
            print("未找到保存的坐标配置，请先运行选项1")
            return

        # 获取CG提示词
        prompt = input("请输入图片生成提示词: ").strip()
        filename = input("请输入输出文件名（不含扩展名）: ").strip()

        if prompt and filename:
            # 从保存的坐标中获取输入框和生成按钮位置
            positions = config.get('positions', [])
            input_box_pos = None
            generate_btn_pos = None

            if len(positions) >= 2:
                input_box_pos = type('Pos', (), {'x': positions[0][0], 'y': positions[0][1]})()
                generate_btn_pos = type('Pos', (), {'x': positions[1][0], 'y': positions[1][1]})()

            generate_cg_flow(prompt, filename, input_box_pos, generate_btn_pos)
        else:
            print("提示词或文件名不能为空")

    elif choice == "3":
        print("\n手动测试模式 - 点击任意位置记录坐标，按ESC退出")
        while True:
            try:
                x, y = pyautogui.position()
                if pyautogui.mouseDown(x, y) and pyautogui.mouseUp(x, y):
                    print(f"点击位置: ({x}, {y})")
                    time.sleep(0.5)
            except KeyboardInterrupt:
                print("\n已退出")
                break
            except Exception as e:
                print(f"错误: {e}")
                break

    elif choice == "4":
        print("""
使用说明:
1. 首先运行选项1，依次点击输入框和生成按钮位置，保存坐标
2. 然后运行选项2，输入提示词和文件名，自动完成生成流程
3. 截图会保存到 screenshots/yuanbao/ 目录

注意:
- 元宝窗口必须保持在屏幕可见状态
- 不要在脚本运行时移动鼠标或切换窗口
- 图片生成需要等待15-30秒
        """)

    else:
        print("再见！")
        return

if __name__ == "__main__":
    main()
