[中文](README.md)

# Zenless Zone Zero Drive Disc Upgrader

This project automates the enhancement workflow for the selected Drive Disc position in the character screen of Zenless Zone Zero. It upgrades eligible level 0 Drive Discs to level 3 one by one.

Before running the program, filter the Drive Discs yourself and open the target Drive Disc position in the character screen. The program only detects level 0 Drive Discs and performs the enhancement sequence. It does not decide whether a Drive Disc should be kept and does not replace manual filtering by set, main stat, substats, or overall quality.

Higher-level Drive Discs appear before lower-level ones, so level 0 items are usually grouped at the bottom of the list. The program clicks the red marker at the bottom of the scrollbar to jump to the bottom, scans the visible items, upgrades one detected level 0 item, then jumps to the bottom again until no level 0 item remains.

## Features

- Detects level 0 Drive Discs in the left inventory list.
- Jumps to the bottom by clicking the red scrollbar marker.
- Automates: select disc → Enhance → select the purple material once → Stage Add → Upgrade → close with the top-right red X.
- Provides a separate delay after an upgrade is completed.
- `F8` pauses/resumes, `F9` stops, and moving the mouse to the top-left corner triggers the PyAutoGUI failsafe.
- Supports borderless fullscreen or windowed fullscreen gameplay.

## Installation

Python 3.10 or newer is recommended:

```powershell
python -m pip install -r requirements.txt
```

## Usage

1. Select the Drive Disc position to process in the character screen.
2. Filter the Drive Discs yourself according to your needs, such as set, main stat, substats, and item quality.
3. Keep the game in borderless fullscreen or windowed fullscreen on the target monitor.
4. Open the Drive Disc list and run detection mode first:

```powershell
python drive_disc_upgrader.py
```

5. Confirm the detected level 0 items in the log, then run the automation:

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

## Notes

- Filter the Drive Discs yourself before starting. The program does not automatically evaluate or filter items.
- The program uses foreground screen capture and mouse input. Keep the game visible and focused.
- It attempts to activate `ZenlessZoneZero.exe`, and also matches window titles containing `Zenless` or `绝区零`.
- If no game window is found, it logs a warning and assumes the game has already been focused manually.
- If the window is activated but clicks do not work, make sure the terminal and game use the same privilege level. Running the terminal as administrator may be required.
- The templates and coordinates were created from a 2560×1440 16:9 interface. Runtime coordinates are scaled from a 1280×720 reference frame.

## Project files

```text
drive_disc_upgrader.py       Main program
requirements.txt             Python dependencies
assets/level0.npy            Level 0 text template
assets/level3.npy            Level 3 text template
assets/level15.npy           Level 15 text template
README.md                    Chinese documentation
README.en.md                 English documentation
```