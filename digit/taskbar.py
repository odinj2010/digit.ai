"""Finds how much of each screen's bottom edge the Windows taskbar covers."""
import sys

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowExW.restype = wintypes.HWND

HIDDEN_SLIVER = 4 # A hidden taskbar leaves a line of about 2 pixels on the screen


def find_taskbars():
    """(left, top, right) of the main screen's taskbar and of those on the other screens."""
    windows = [user32.FindWindowW("Shell_TrayWnd", None)]
    while len(windows) < 20:
        window = user32.FindWindowExW(None, windows[-1] if len(windows) > 1 else None, "Shell_SecondaryTrayWnd", None)
        if not window: break
        windows.append(window)
    bars = []
    for window in windows:
        rect = wintypes.RECT()
        if window and user32.IsWindowVisible(window) and user32.GetWindowRect(window, ctypes.byref(rect)):
            bars.append((rect.left, rect.top, rect.right))
    return bars


def visible_height(left, top, width, height):
    """Pixels of a screen's bottom edge covered by its taskbar right now.

    Follows an auto-hiding taskbar as it slides, which Qt's availableGeometry()
    doesn't. These are real pixels, before display scaling, as in screens.py.
    Returns 0 if the taskbar is hidden, on another edge, or not on this screen.
    """
    return max((covered(*bar, left, top, width, height) for bar in find_taskbars()), default=0)


def covered(bar_left, bar_top, bar_right, left, top, width, height):
    # Only the part on this screen counts: a taskbar slides towards a screen below it
    across = min(bar_right, left + width) - max(bar_left, left)
    in_lower_half = top + height / 2 < bar_top < top + height
    visible = round(top + height - bar_top)
    return visible if across > width / 2 and in_lower_half and visible > HIDDEN_SLIVER else 0
