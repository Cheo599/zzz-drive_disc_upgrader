# 绝区零驱动盘自动强化 / Zenless Zone Zero Drive Disc Upgrader

## 中文

这个程序按游戏界面流程，逐个把驱动盘列表中的等级 0 驱动盘强化到等级 3。

游戏内高等级驱动盘排在前面，等级 0 会集中在列表最下面。程序每次点击左侧滚动条底部的红色圆点定位到底部，扫描可见区域；发现等级 0 后执行一次升级，完成后再次定位到底部，直到没有等级 0。

### 功能

- 识别左侧驱动盘列表中的等级 0。
- 点击底部红点快速定位到列表底部。
- 自动执行：选中驱动盘 → 强化 → 紫色升级材料 → 阶段添加 → 升级 → 右上角红叉退出。
- 支持升级完成后的独立等待时间。
- `F8` 暂停/继续，`F9` 停止，鼠标移到左上角触发紧急停止。
- 支持窗口全屏或无边框全屏。

### 安装

需要 Python 3.10 或更高版本：

```powershell
python -m pip install -r requirements.txt
```

### 使用

把游戏切到目标显示器，并打开驱动盘列表。第一次运行建议先使用检测模式：

```powershell
python drive_disc_upgrader.py
```

确认日志中的等级 0 识别结果后执行：

```powershell
python drive_disc_upgrader.py --run
```

默认参数：

- `--action-delay 0.5`：普通操作之间的等待时间，单位为秒。
- `--post-upgrade-delay 1.0`：关闭强化窗口后、再次定位到底部前的等待时间。
- `--max-items 100`：最多处理的驱动盘数量。
- `--monitor 1`：使用的显示器编号。

例如：

```powershell
python drive_disc_upgrader.py --run --action-delay 0.8 --post-upgrade-delay 1.5 --max-items 50
```

### 注意事项

- 程序使用前台截图和鼠标输入，游戏窗口必须保持可见并处于前台。
- 程序会尝试激活 `ZenlessZoneZero.exe`，也会匹配标题含 `Zenless` 或 `绝区零` 的窗口。
- 如果找不到游戏窗口，程序会记录警告并继续，假定你已经手动切到游戏。
- 如果窗口激活成功但点击没有生效，请确认终端和游戏的权限级别一致，必要时以管理员身份运行终端。
- 视频和模板基于 2560×1440、16:9 界面；程序内部按 1280×720 基准坐标缩放。

### 项目文件

```text
drive_disc_upgrader.py       主程序
requirements.txt             Python 依赖
assets/level0.npy            等级 0 文字模板
assets/level3.npy            等级 3 文字模板
assets/level15.npy           等级 15 文字模板
```

## English

This program automates the in-game workflow for upgrading level 0 Drive Discs to level 3 in Zenless Zone Zero.

Higher-level Drive Discs appear before lower-level ones, so level 0 items are grouped at the bottom of the list. The program clicks the red marker at the bottom of the scrollbar to jump to the bottom, scans the visible items, upgrades one detected level 0 item, then jumps to the bottom again until no level 0 item remains.

### Features

- Detects level 0 Drive Discs in the left inventory list.
- Jumps to the bottom by clicking the red scrollbar marker.
- Automates: select disc → Enhance → select the purple material → Stage Add → Upgrade → close with the top-right red X.
- Provides a separate delay after an upgrade is completed.
- `F8` pauses/resumes, `F9` stops, and moving the mouse to the top-left corner triggers PyAutoGUI failsafe.
- Supports borderless fullscreen or windowed fullscreen gameplay.

### Installation

Python 3.10 or newer is recommended:

```powershell
python -m pip install -r requirements.txt
```

### Usage

Put the game on the target monitor and open the Drive Disc inventory. Run detection mode first:

```powershell
python drive_disc_upgrader.py
```

After confirming the detected level 0 items in the log, run the automation:

```powershell
python drive_disc_upgrader.py --run
```

Default parameters:

- `--action-delay 0.5`: delay between ordinary actions, in seconds.
- `--post-upgrade-delay 1.0`: delay after closing the enhancement window before jumping to the bottom again.
- `--max-items 100`: maximum number of discs to process.
- `--monitor 1`: monitor index used for capture and input.

Example:

```powershell
python drive_disc_upgrader.py --run --action-delay 0.8 --post-upgrade-delay 1.5 --max-items 50
```

### Notes

- The program uses foreground screen capture and mouse input. Keep the game visible and focused.
- It attempts to activate `ZenlessZoneZero.exe`, and also matches window titles containing `Zenless` or `绝区零`.
- If no game window is found, it logs a warning and assumes the game has already been focused manually.
- If the window is activated but clicks do not work, make sure the terminal and game use the same privilege level. Running the terminal as administrator may be required.
- The templates and coordinates were created from a 2560×1440 16:9 interface. Runtime coordinates are scaled from a 1280×720 reference frame.

### Project files

```text
drive_disc_upgrader.py       Main program
requirements.txt             Python dependencies
assets/level0.npy            Level 0 text template
assets/level3.npy            Level 3 text template
assets/level15.npy           Level 15 text template
```