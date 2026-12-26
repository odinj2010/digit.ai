"""Keeps what the user opened in front of Digit: the menu, the chat, Settings and every other window.

Digit, its other half and its effects stay in front of other programs, and move to the front again when
a portal opens or the taskbar appears. That would put them in front of the user's menu too. So keep()
checks the order of the windows and moves the user's back to the front, with every step Digit takes.
"""
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

IS_WINDOWS = sys.platform == "win32"
_in_front = set() # Digit's windows at the last look. Only for computers that don't tell the order


def belongs_to_digit(window):
    """Digit and its effects. All others were opened by the user, or hold something to read."""
    return hasattr(window, "is_part_of_digit") or bool(window.windowFlags() & Qt.WindowType.WindowTransparentForInput)


def keep(moved=False):
    """moved: one of Digit's windows was just moved to the front."""
    global _in_front
    windows = [w for w in QApplication.topLevelWidgets() if w.isVisible() and w.windowHandle()]
    digits = {w for w in windows if belongs_to_digit(w)}
    users = [w for w in windows if w not in digits]
    try:
        if IS_WINDOWS and users: _keep_on_windows({int(w.winId()) for w in digits}, {int(w.winId()) for w in users if waits_its_turn(w)})
        elif users and (moved or digits - _in_front):
            for window in users: window.raise_()
    except Exception as e:
        print(f"Window Order Error: {e}")
    _in_front = digits


def waits_its_turn(window):
    """The chess board can lie behind other programs, so it comes to the front only while it is used."""
    return hasattr(window, "is_like_a_program") and not window.isActiveWindow()


if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = user32.GetTopWindow.argtypes = [wintypes.HWND]
    user32.GetWindowLongW.argtypes = wintypes.HWND, ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
    user32.GetWindow.argtypes = wintypes.HWND, wintypes.UINT
    user32.GetWindow.restype = user32.GetTopWindow.restype = user32.GetForegroundWindow.restype = wintypes.HWND
    user32.SetWindowPos.argtypes = wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT
    TOPMOST, BEHIND = wintypes.HWND(-1), 2
    LOOKS, WS_EX_TOPMOST = -20, 0x8
    ONLY_ORDER = 0x1 | 0x2 | 0x10 | 0x200 # Same size and place, isn't activated, and leaves its owner where it is
    ME = ctypes.windll.kernel32.GetCurrentProcessId()

    def _is_topmost(window):
        return bool(user32.GetWindowLongW(window, LOOKS) & WS_EX_TOPMOST)

    def _my_windows():
        """The windows of this program that can be seen, the frontmost first. Not only Qt's,
        because Windows itself draws the one for choosing a file."""
        found, owner, window = [], wintypes.DWORD(), user32.GetTopWindow(None)
        for _ in range(5000): # The order can change on the way, so this can't trust that it ends
            if not window: break
            user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
            if owner.value == ME and user32.IsWindowVisible(window) and not user32.IsIconic(window): found.append(window)
            window = user32.GetWindow(window, BEHIND)
        return found

    def _keep_on_windows(digits, waiting):
        for window in waiting: _let_go(window)
        order = [w for w in _my_windows() if w not in waiting]
        users = [w for w in order if w not in digits]
        digits = [w for w in order if w in digits and _is_topmost(w)] # The others lie on the wallpaper
        if not users or not digits: return
        if order.index(users[-1]) < order.index(digits[0]) and _is_topmost(users[-1]): return
        for window in reversed(users): # The frontmost one last, so they keep their order
            user32.SetWindowPos(window, TOPMOST, 0, 0, 0, 0, ONLY_ORDER)

    def _let_go(window):
        """Puts a window that isn't used any more behind the one that is used now."""
        if not _is_topmost(window): return
        now = user32.GetForegroundWindow()
        if now and now != window and not _is_topmost(now): user32.SetWindowPos(window, now, 0, 0, 0, 0, ONLY_ORDER)
