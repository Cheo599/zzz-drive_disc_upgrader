"""Automate upgrading level-0 Drive Discs to level 3 in Zenless Zone Zero.

The script is intentionally foreground-only. Put the game in borderless/full-screen
mode on the monitor being captured, open the Drive Disc inventory, and run:

    python drive_disc_upgrader.py --run

The default --dry-run mode only reports detected level-0 slots.
"""

from __future__ import annotations

import argparse
import ctypes
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import mss
import numpy as np
import pyautogui
from mss.exception import ScreenShotError

from ctypes import wintypes


if sys.platform == "win32":
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.SetFocus.argtypes = [wintypes.HWND]
    user32.SetFocus.restype = wintypes.HWND
    user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetWindow.restype = wintypes.HWND
    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL

    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
else:
    user32 = None
    kernel32 = None
    WNDENUMPROC = None


GAME_PROCESS_NAME = "zenlesszonezero.exe"
GAME_TITLE_MARKERS = ("zenless", "绝区零")
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9


BASE_W = 1280
BASE_H = 720
ASSET_DIR = Path(__file__).resolve().parent / "assets"

# Coordinates are defined against a 1280x720 reference frame and scaled to the
# captured monitor. They match the video supplied with this task.
SLOT_X = (91, 179, 267, 355)
LABEL_Y = (166, 279, 392, 505, 618)
LABEL_X_OFFSET = -36
LABEL_W = 70
LABEL_H = 22

ENHANCE_BUTTON = (1158, 684)
MODAL_STAGE_ADD = (866, 579)
MODAL_PURPLE_MATERIAL = (935, 443)
MODAL_UPGRADE = (1017, 579)
MODAL_CLOSE = (1107, 140)
LIST_REGION = (30, 80, 430, 660)
SCROLL_TO_BOTTOM_BUTTON = (38, 620)

VK_F8 = 0x77
VK_F9 = 0x78


class UserAbort(RuntimeError):
    pass


@dataclass(frozen=True)
class Slot:
    row: int
    col: int
    x: int
    y: int
    level0_score: float
    level3_score: float


def key_down(vk: int) -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def _window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _process_name_for_window(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""

    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            return Path(buffer.value).name.lower()
    finally:
        kernel32.CloseHandle(process)
    return ""


def find_game_window() -> int | None:
    if sys.platform != "win32":
        return None

    process_matches: list[int] = []
    title_matches: list[int] = []
    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        process_name = _process_name_for_window(hwnd)
        title = _window_title(hwnd)
        title_lower = title.lower()
        if process_name == GAME_PROCESS_NAME:
            process_matches.append(int(hwnd))
        elif any(marker in title_lower for marker in GAME_TITLE_MARKERS):
            title_matches.append(int(hwnd))
        return True

    user32.EnumWindows(WNDENUMPROC(callback), 0)
    matches = process_matches or title_matches
    if not matches:
        return None
    foreground = user32.GetForegroundWindow()
    if foreground in matches:
        return int(foreground)
    return matches[0]


def _focus_window(hwnd: int) -> None:
    foreground = user32.GetForegroundWindow()
    current_thread = kernel32.GetCurrentThreadId()
    target_thread = user32.GetWindowThreadProcessId(hwnd, None)
    foreground_thread = (
        user32.GetWindowThreadProcessId(foreground, None) if foreground and foreground != hwnd else 0
    )
    attached_threads: list[int] = []

    if target_thread and target_thread != current_thread:
        if user32.AttachThreadInput(current_thread, target_thread, True):
            attached_threads.append(target_thread)
    if foreground_thread and foreground_thread not in (current_thread, target_thread):
        if user32.AttachThreadInput(current_thread, foreground_thread, True):
            attached_threads.append(foreground_thread)

    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
    finally:
        for thread_id in attached_threads:
            user32.AttachThreadInput(current_thread, thread_id, False)


def activate_game_window(controls: "Controls") -> int | None:
    if sys.platform != "win32":
        logging.warning("当前不是 Windows，跳过游戏窗口激活。")
        return None

    hwnd = find_game_window()
    if hwnd is None:
        logging.warning("未找到绝区零窗口，假定游戏已由用户手动切到前台。")
        return None

    controls.poll()
    if user32.IsIconic(hwnd):
        logging.info("游戏窗口处于最小化状态，正在恢复。")
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.15)

    if user32.GetForegroundWindow() != hwnd:
        logging.info("正在将绝区零窗口切换到前台。")
        _focus_window(hwnd)
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            controls.poll()
            if user32.GetForegroundWindow() == hwnd:
                break
            time.sleep(0.05)

    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError(
            "已找到绝区零窗口，但无法将其切换到前台。请先手动点击游戏窗口，"
            "并确认终端与游戏使用相同的权限级别后重试。"
        )
    logging.info("绝区零窗口已在前台。")
    return hwnd


def sleep_controlled(seconds: float, controls: "Controls") -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        controls.poll()
        time.sleep(0.03)


class Controls:
    def __init__(self) -> None:
        self.paused = False
        self._f8_was_down = False
        self._f9_was_down = False
        self._f8_polled = False
        self._f9_polled = False

    def poll(self) -> None:
        f8 = key_down(VK_F8)
        f9 = key_down(VK_F9)
        if self._f9_polled and f9 and not self._f9_was_down:
            raise UserAbort("F9 pressed")
        if self._f8_polled and f8 and not self._f8_was_down:
            self.paused = not self.paused
            logging.warning("已%s。再次按 F8 继续。", "暂停" if self.paused else "恢复")
        self._f8_was_down = f8
        self._f9_was_down = f9
        self._f8_polled = True
        self._f9_polled = True

        while self.paused:
            f9 = key_down(VK_F9)
            if f9:
                raise UserAbort("F9 pressed while paused")
            f8 = key_down(VK_F8)
            if f8 and not self._f8_was_down:
                self.paused = False
                logging.warning("已恢复。")
            self._f8_was_down = f8
            self._f9_was_down = f9
            time.sleep(0.05)


class Screen:
    def __init__(self, monitor_index: int = 1) -> None:
        self.sct = mss.MSS()
        monitors = self.sct.monitors
        if monitor_index < 1 or monitor_index >= len(monitors):
            raise ValueError(f"monitor index must be 1..{len(monitors)-1}")
        self.monitor = monitors[monitor_index]
        self.level0 = np.load(ASSET_DIR / "level0.npy").astype(np.float32)
        self.level3 = np.load(ASSET_DIR / "level3.npy").astype(np.float32)
        self.level15 = np.load(ASSET_DIR / "level15.npy").astype(np.float32)

    @property
    def size(self) -> tuple[int, int]:
        return int(self.monitor["width"]), int(self.monitor["height"])

    def capture_normalized(self) -> np.ndarray:
        raw = np.asarray(self.sct.grab(self.monitor), dtype=np.uint8)
        # mss returns BGRA. Luma is enough for the white level labels and is
        # cheaper than keeping a full-color normalized frame.
        bgr = raw[:, :, :3].astype(np.float32)
        gray = 0.114 * bgr[:, :, 0] + 0.587 * bgr[:, :, 1] + 0.299 * bgr[:, :, 2]
        return resize_gray(gray, BASE_W, BASE_H)

    def _label(self, frame: np.ndarray, row: int, col: int) -> np.ndarray:
        x = SLOT_X[col] + LABEL_X_OFFSET
        y = LABEL_Y[row]
        return frame[y : y + LABEL_H, x : x + LABEL_W]

    @staticmethod
    def _score(a: np.ndarray, b: np.ndarray) -> float:
        # Compare both raw luma and a binary text mask. The mask makes the
        # result tolerant of small differences in the black label background.
        aa = np.clip(a, 0, 255) / 255.0
        bb = np.clip(b, 0, 255) / 255.0
        raw = float(np.mean(np.abs(aa - bb)))
        am = aa > 0.55
        bm = bb > 0.55
        mask = float(np.mean(am != bm))
        return 0.55 * raw + 0.45 * mask

    def _best_digit_score(self, frame: np.ndarray, row: int, col: int, template: np.ndarray) -> float:
        """Allow small horizontal and vertical UI/font drift between slots."""
        x = SLOT_X[col] + LABEL_X_OFFSET + 46
        y = LABEL_Y[row]
        best = float("inf")
        # The level text shifts by a few pixels vertically between rows and
        # under selection borders. Searching only horizontally can make a
        # level-15 label look closer to the lower-offset level-0 template.
        for dy in range(-4, 5):
            for dx in range(-8, 9):
                crop = frame[y + dy : y + dy + LABEL_H, x + dx : x + dx + 24]
                if crop.shape == template.shape:
                    best = min(best, self._score(crop, template))
        return best

    def find_level0_slots(self) -> list[Slot]:
        return self.find_level0_slots_in_frame(self.capture_normalized())

    def find_level0_slots_in_frame(self, frame: np.ndarray) -> list[Slot]:
        result: list[Slot] = []
        for row in range(5):
            for col in range(4):
                # The last character is the level digit. Comparing that small
                # region avoids confusing the fixed Chinese prefix and makes
                # the detector tolerant of slightly different slot artwork.
                s0 = self._best_digit_score(frame, row, col, self.level0[:, 46:70])
                s3 = self._best_digit_score(frame, row, col, self.level3[:, 46:70])
                s15 = self._best_digit_score(frame, row, col, self.level15[:, 46:70])
                # The supplied templates cover the levels visible in the
                # reference video. A level-0 digit must be closer to 0 than to
                # both common nonzero digits, with a small confidence margin.
                if s0 < 0.14 and s0 + 0.012 < min(s3, s15):
                    result.append(Slot(row, col, SLOT_X[col], LABEL_Y[row], s0, s3))
        return result

    @staticmethod
    def list_region_from_frame(frame: np.ndarray) -> np.ndarray:
        x1, y1, x2, y2 = LIST_REGION
        return frame[y1:y2, x1:x2].copy()

    def red_close_icon_present(self) -> bool:
        frame = self.capture_color_normalized()
        crop = frame[75:150, 1060:1150]
        b, g, r = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
        red = (r > 140) & (r > g * 1.35) & (r > b * 1.35)
        return float(np.mean(red)) > 0.008

    def capture_color_normalized(self) -> np.ndarray:
        raw = np.asarray(self.sct.grab(self.monitor), dtype=np.uint8)[:, :, :3]
        return resize_color(raw, BASE_W, BASE_H)


def resize_gray(image: np.ndarray, width: int, height: int) -> np.ndarray:
    h, w = image.shape
    ys = np.minimum((np.arange(height) * h / height).astype(np.int32), h - 1)
    xs = np.minimum((np.arange(width) * w / width).astype(np.int32), w - 1)
    return image[ys[:, None], xs[None, :]]


def resize_color(image: np.ndarray, width: int, height: int) -> np.ndarray:
    h, w = image.shape[:2]
    ys = np.minimum((np.arange(height) * h / height).astype(np.int32), h - 1)
    xs = np.minimum((np.arange(width) * w / width).astype(np.int32), w - 1)
    return image[ys[:, None], xs[None, :], :]


def scaled(point: tuple[int, int], screen: Screen) -> tuple[int, int]:
    w, h = screen.size
    return round(point[0] * w / BASE_W), round(point[1] * h / BASE_H)


def click(point: tuple[int, int], screen: Screen) -> None:
    x, y = scaled(point, screen)
    pyautogui.moveTo(x, y, duration=0.09)
    time.sleep(0.05)
    pyautogui.mouseDown(x, y, button="left")
    time.sleep(0.08)
    pyautogui.mouseUp(x, y, button="left")


def region_difference(before: np.ndarray, after: np.ndarray) -> float:
    return float(np.mean(np.abs(before.astype(np.float32) - after.astype(np.float32))))


def slot_keys(slots: list[Slot]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted((slot.row, slot.col) for slot in slots))


def stable_scan(screen: Screen, controls: Controls, timeout: float = 4.0) -> tuple[list[Slot], np.ndarray]:
    """Return a level-0 scan after two consecutive stable list frames."""
    end = time.monotonic() + timeout
    previous_region: np.ndarray | None = None
    previous_keys: tuple[tuple[int, int], ...] | None = None

    while time.monotonic() < end:
        controls.poll()
        frame = screen.capture_normalized()
        region = screen.list_region_from_frame(frame)
        slots = screen.find_level0_slots_in_frame(frame)
        keys = slot_keys(slots)
        if (
            previous_region is not None
            and previous_keys == keys
            and region_difference(previous_region, region) <= 1.5
        ):
            return slots, region
        previous_region = region
        previous_keys = keys
        time.sleep(0.08)

    raise RuntimeError("等待驱动盘列表稳定超时")


def scroll_to_bottom(
    screen: Screen,
    controls: Controls,
    action_delay: float,
) -> tuple[list[Slot], np.ndarray]:
    """Click the scrollbar bottom marker and return a stable bottom-page scan."""
    controls.poll()
    logging.info("点击滚动条底部红点，定位到列表底部。")
    click(SCROLL_TO_BOTTOM_BUTTON, screen)
    sleep_controlled(action_delay, controls)
    return stable_scan(screen, controls)


def wait_for(screen: Screen, predicate, controls: Controls, timeout: float, what: str) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        controls.poll()
        if predicate():
            return
        time.sleep(0.08)
    raise RuntimeError(f"等待超时：{what}")


def upgrade_one(
    screen: Screen,
    controls: Controls,
    target: Slot,
    action_delay: float,
    post_upgrade_delay: float,
) -> None:
    logging.info("目标槽位：第 %d 行、第 %d 列（level0=%.3f, level3=%.3f）",
                 target.row + 1, target.col + 1, target.level0_score, target.level3_score)

    # Click the center of the item tile. The label itself is only used for
    # recognition and is too close to the tile edge on some UI scales.
    logging.info("点击目标驱动盘，选中槽位。")
    click((target.x, target.y - 48), screen)
    sleep_controlled(action_delay, controls)
    logging.info("点击强化按钮。")
    click(ENHANCE_BUTTON, screen)
    try:
        wait_for(screen, screen.red_close_icon_present, controls, 4.0, "强化窗口")
    except UserAbort:
        raise
    except RuntimeError as exc:
        raise RuntimeError(
            "等待强化窗口超时。请检查游戏是否保持前台焦点，以及终端是否需要以管理员身份运行。"
        ) from exc
    logging.info("强化窗口已出现。")
    sleep_controlled(action_delay, controls)
    logging.info("强化窗口稳定，选择紫色升级材料一次。")

    click(MODAL_PURPLE_MATERIAL, screen)
    sleep_controlled(action_delay, controls)
    logging.info("点击阶段添加一次。")
    click(MODAL_STAGE_ADD, screen)
    sleep_controlled(action_delay, controls)
    logging.info("点击升级一次。")
    click(MODAL_UPGRADE, screen)
    sleep_controlled(action_delay, controls)
    logging.info("点击强化弹窗右上角红色叉号退出。")
    click(MODAL_CLOSE, screen)
    try:
        wait_for(
            screen,
            lambda: not screen.red_close_icon_present(),
            controls,
            max(2.0, action_delay * 2),
            "关闭强化窗口",
        )
    except UserAbort:
        raise
    except RuntimeError:
        if screen.red_close_icon_present():
            logging.warning("首次点击红色叉号未关闭强化窗口，等待后重试一次。")
            sleep_controlled(action_delay, controls)
            click(MODAL_CLOSE, screen)
            try:
                wait_for(
                    screen,
                    lambda: not screen.red_close_icon_present(),
                    controls,
                    5.0,
                    "关闭强化窗口",
                )
            except UserAbort:
                raise
            except RuntimeError as exc:
                raise RuntimeError(
                    "关闭强化窗口超时。请检查游戏是否保持前台焦点，以及终端是否需要以管理员身份运行。"
                ) from exc
    logging.info("已返回驱动盘列表。")
    sleep_controlled(post_upgrade_delay, controls)


def positive_float(value: str) -> float:
    number = float(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("必须是大于 0 的数字")
    return number


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", action="store_true", help="执行实际点击；省略时只检测")
    p.add_argument("--monitor", type=int, default=1, help="mss monitor index，默认 1")
    p.add_argument("--max-items", type=int, default=100, help="最多处理数量，默认 100")
    p.add_argument("--countdown", type=float, default=3.0, help="执行前倒计时秒数")
    p.add_argument("--action-delay", type=positive_float, default=0.5,
                   help="连续操作之间的等待秒数，默认 0.5")
    p.add_argument("--post-upgrade-delay", type=positive_float, default=1.0,
                   help="升级完成并关闭弹窗后到再次滚到底部的等待秒数，默认 1.0")
    p.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING"))
    return p.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(asctime)s %(levelname)s %(message)s")
    pyautogui.PAUSE = 0.0
    pyautogui.FAILSAFE = True
    screen = Screen(args.monitor)
    controls = Controls()

    logging.info("捕获屏幕：%dx%d；模式：%s", *screen.size, "执行" if args.run else "检测")
    try:
        if args.run:
            logging.warning("3 秒后开始。F8 暂停/继续，F9 停止；将鼠标移到屏幕左上角也会触发 PyAutoGUI 紧急停止。")
            for remaining in range(max(1, int(np.ceil(args.countdown))), 0, -1):
                logging.warning("开始倒计时：%d", remaining)
                sleep_controlled(1.0, controls)

        activate_game_window(controls)
        sleep_controlled(args.action_delay, controls)

        processed = 0

        while True:
            slots, _ = scroll_to_bottom(
                screen,
                controls,
                args.action_delay,
            )
            if not slots:
                if not args.run:
                    logging.info("底部页面未检测到等级 0 驱动盘。")
                    return 0
                logging.info("已滚动到底部，未发现剩余等级 0 驱动盘。共处理 %d 个。", processed)
                return 0

            logging.info("底部页面检测到 %d 个等级 0 驱动盘。", len(slots))
            if not args.run:
                for slot in sorted(slots, key=lambda item: (item.row, item.col)):
                    logging.info("检测到 level0：第 %d 行、第 %d 列", slot.row + 1, slot.col + 1)
                return 0

            if processed >= args.max_items:
                raise RuntimeError(f"达到 --max-items={args.max_items}，为安全起见停止")
            target = sorted(slots, key=lambda slot: (-slot.row, slot.col))[0]
            upgrade_one(screen, controls, target, args.action_delay, args.post_upgrade_delay)
            processed += 1
            logging.info("已提交第 %d 个驱动盘，将再次滚动到底部。", processed)
    except UserAbort as exc:
        logging.warning("用户停止：%s", exc)
        return 2
    except pyautogui.FailSafeException:
        logging.warning("PyAutoGUI 紧急停止：鼠标已移到左上角。")
        return 2
    except ScreenShotError as exc:
        logging.error("无法捕获桌面画面：%s。请在本机交互式桌面运行，并确认 Windows 允许屏幕捕获。", exc)
        return 1
    except Exception:
        logging.exception("自动化中止。请检查游戏画面后再重试。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
