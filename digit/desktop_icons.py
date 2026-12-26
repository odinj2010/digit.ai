"""Finds the icons on the Windows desktop, so that Digit can play with pictures of them.

This only ever asks. Nothing here moves, selects, opens or changes an icon or a file, and
the names of the icons are never read. Keep it that way: the user was promised that the
real icons stay where they are, whatever happens to Digit. Only quest_desktop.py reads names,
for Desktop Quest, and only after the user said yes to that in the game.

All positions are real pixels, as in screens.py.
"""
import sys
from dataclasses import dataclass, field

import numpy
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QColor, QImage, QPainter

IS_WINDOWS = sys.platform == "win32"


@dataclass
class Icon:
    left: int # The whole icon with its text
    top: int
    width: int
    height: int
    picture_left: int # Only the picture
    picture_top: int
    picture_size: int
    index: int = -1
    view: object = field(default=None, repr=False)


if IS_WINDOWS:
    import ctypes
    import os
    from ctypes import POINTER, WINFUNCTYPE, byref, c_int, c_long, c_void_p, cast, wintypes

    user32 = ctypes.WinDLL("user32")
    ole32 = ctypes.WinDLL("ole32")
    oleacc = ctypes.WinDLL("oleacc")
    gdi32 = ctypes.WinDLL("gdi32")
    dwmapi = ctypes.WinDLL("dwmapi")

    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        def __init__(self, text):
            super().__init__()
            ole32.CLSIDFromString(ctypes.c_wchar_p("{" + text + "}"), byref(self))

    class VARIANT(ctypes.Structure):
        _fields_ = [("kind", wintypes.USHORT), ("reserved", wintypes.USHORT * 3), ("number", ctypes.c_longlong), ("more", c_void_p)]

    class BITMAP(ctypes.Structure):
        _fields_ = [("type", c_long), ("width", c_long), ("height", c_long), ("row", c_long),
                    ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("data", c_void_p)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("width", c_long), ("height", c_long), ("planes", wintypes.WORD), ("bits", wintypes.WORD),
                    ("compression", wintypes.DWORD), ("image", wintypes.DWORD), ("x", c_long), ("y", c_long),
                    ("used", wintypes.DWORD), ("important", wintypes.DWORD)]

    ENUM_WINDOWS = WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [ENUM_WINDOWS, wintypes.LPARAM]
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowExW.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowRect.argtypes = [wintypes.HWND, POINTER(wintypes.RECT)]
    user32.ClientToScreen.argtypes = [wintypes.HWND, POINTER(wintypes.POINT)]
    user32.GetClassNameW.argtypes = user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, POINTER(wintypes.DWORD)]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, c_int]
    user32.GetLayeredWindowAttributes.argtypes = [wintypes.HWND, c_void_p, c_void_p, c_void_p]
    user32.GetAsyncKeyState.argtypes = [c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, c_void_p, wintypes.DWORD]
    ole32.CoCreateInstance.argtypes = [c_void_p, c_void_p, wintypes.DWORD, c_void_p, c_void_p]
    ole32.CoTaskMemFree.argtypes = [c_void_p]
    oleacc.AccessibleObjectFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD, c_void_p, c_void_p]
    gdi32.GetObjectW.argtypes = [wintypes.HANDLE, c_int, c_void_p]
    gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, c_void_p, c_void_p, wintypes.UINT]
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]

    class Com:
        """A COM object, whose methods are called by their place in its table."""

        def __init__(self, pointer):
            self.pointer = pointer

        def call(self, place, *args, types=()):
            table = cast(self.pointer, POINTER(POINTER(c_void_p))).contents
            answer = WINFUNCTYPE(c_long, c_void_p, *types)(table[place])(self.pointer, *args)
            if answer < 0: raise OSError(f"COM call {place} failed: {answer & 0xFFFFFFFF:#x}")
            return answer

        def ask(self, place, *args, types=()):
            """For methods whose last argument is the object they give back."""
            found = c_void_p()
            self.call(place, *args, byref(found), types=(*types, c_void_p))
            if not found: raise OSError(f"COM call {place} gave nothing")
            return Com(found.value)

        def cast(self, guid):
            return self.ask(0, byref(GUID(guid)), types=(c_void_p,))

        def __del__(self):
            try: self.call(2) # Release
            except Exception: pass

    def create(kind, guid):
        found = c_void_p()
        if ole32.CoCreateInstance(byref(GUID(kind)), None, 0x17, byref(GUID(guid)), byref(found)) < 0 or not found:
            raise OSError("COM object not available")
        return Com(found.value)

    def desktop_view():
        """The desktop's IFolderView2 and the window that shows its icons."""
        windows = create("9BA05972-F6A8-11CF-A442-00A0C90A8F39", "85CB6900-4D95-11CF-960C-0080C7F4EE85")
        where, nothing, window = VARIANT(), VARIANT(), c_long()
        where.kind = 3 # VT_I4, with 0 for the desktop
        desktop = windows.ask(15, byref(where), byref(nothing), 8, byref(window), 1, types=(c_void_p, c_void_p, c_int, c_void_p, c_int))
        browser = desktop.cast("6D5140C1-7436-11CE-8034-00AA006009FA").ask(
            3, byref(GUID("4C96BE40-915C-11CF-99D3-00AA004AE837")), byref(GUID("000214E2-0000-0000-C000-000000000046")), types=(c_void_p, c_void_p))
        view = browser.ask(15)
        handle = wintypes.HWND()
        view.call(3, byref(handle), types=(c_void_p,))
        return view.cast("1AF3A467-214F-4298-908E-06B03E0B39F9"), user32.FindWindowExW(handle, None, "SysListView32", None)

    def find_icons():
        """Every icon on the desktop, or [] if they are hidden or Windows doesn't tell."""
        try:
            view, window = desktop_view()
            if not window or not user32.IsWindowVisible(window): return []
            corner, count, mode, size = wintypes.POINT(0, 0), c_int(), c_int(), c_int()
            user32.ClientToScreen(window, byref(corner))
            view.call(7, 2, byref(count), types=(wintypes.UINT, c_void_p)) # SVGIO_ALLVIEW
            view.call(36, byref(mode), byref(size), types=(c_void_p, c_void_p))
            found = c_void_p()
            if oleacc.AccessibleObjectFromWindow(window, 0xFFFFFFFC, byref(GUID("618736E0-3C3D-11CF-810C-00AA00389B71")), byref(found)) < 0: return []
            reader = Com(found.value)
            areas = []
            for number in range(1, count.value + 1):
                which, sides = VARIANT(), [c_long() for _ in range(4)]
                which.kind, which.number = 3, number
                try: reader.call(22, *map(byref, sides), which, types=(c_void_p, c_void_p, c_void_p, c_void_p, VARIANT))
                except OSError: continue
                areas.append([side.value for side in sides])
            icons = []
            for index in range(count.value):
                child, at = c_void_p(), wintypes.POINT()
                view.call(6, index, byref(child), types=(c_int, c_void_p))
                try: view.call(11, child, byref(at), types=(c_void_p, c_void_p))
                finally: ole32.CoTaskMemFree(child)
                x, y = at.x + corner.x, at.y + corner.y
                # The view and the reader may count in a different order, so they are matched by place
                area = next((a for a in areas if a[0] - 4 <= x < a[0] + a[2] and a[1] - 4 <= y < a[1] + a[3]), None)
                if not area or area[2] < 16 or area[3] < 16: continue
                icons.append(Icon(*area, 0, 0, size.value, index, view))
            return icons
        except (OSError, ValueError) as e:
            print(f"Desktop Icons Error: {e}")
            return []

    def place_pictures(icons, scale_at):
        """Works out where in each icon its picture is: in the middle, near the top."""
        for icon in icons:
            icon.picture_size = min(round(icon.picture_size * scale_at(icon)), icon.width, icon.height)
            icon.picture_left = icon.left + (icon.width - icon.picture_size) // 2
            icon.picture_top = icon.top + round(2 * scale_at(icon))

    def load_picture(icon, size):
        """The icon's picture as a QImage, or None. Only what Windows already has in memory, so no file is opened."""
        try:
            factory = icon.view.ask(29, icon.index, byref(GUID("BCC18B79-BA16-442F-80C4-8A59C30C463B")), types=(c_int, c_void_p))
            for flags in (0x10, 0x4): # The picture it already knows, or else the plain icon
                bitmap = wintypes.HBITMAP()
                try: factory.call(3, wintypes.SIZE(size, size), flags, byref(bitmap), types=(wintypes.SIZE, c_int, c_void_p))
                except OSError: continue
                try: return to_image(bitmap)
                finally: gdi32.DeleteObject(bitmap)
        except OSError as e:
            print(f"Desktop Icons Error: {e}")
        return None

    def to_image(bitmap):
        about = BITMAP()
        gdi32.GetObjectW(bitmap, ctypes.sizeof(about), byref(about))
        wide, tall = about.width, abs(about.height)
        header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), wide, -tall, 1, 32)
        data = ctypes.create_string_buffer(wide * tall * 4)
        canvas = user32.GetDC(None)
        try: gdi32.GetDIBits(canvas, bitmap, 0, tall, data, byref(header), 0)
        finally: user32.ReleaseDC(None, canvas)
        dots = numpy.frombuffer(data.raw, numpy.uint8).reshape(-1, 4)
        if not dots[:, 3].any(): kind = QImage.Format.Format_RGB32
        # Windows gives both kinds. A color that is stronger than its alpha can't be premultiplied
        elif (dots[:, :3].max(axis=1) > dots[:, 3]).any(): kind = QImage.Format.Format_ARGB32
        else: kind = QImage.Format.Format_ARGB32_Premultiplied
        return QImage(data.raw, wide, tall, wide * 4, kind).copy()

    def windows_above():
        """The areas of all windows in front of the desktop, except Digit's own and those that clicks go through."""
        return [area for _, area in _windows_above()]

    def window_titles(left, top, right, bottom):
        """The titles of the windows that can be seen in this area, so that Digit doesn't take an icon for a window.
        Only for the local vision model, which sees them in the picture anyway. Never save or log them."""
        titles, in_front = [], []
        for window, area in _windows_above(): # The frontmost first
            wide, tall = min(area[2], right) - max(area[0], left), min(area[3], bottom) - max(area[1], top)
            if wide < 60 or tall < 60: continue # On another screen, or a taskbar
            hidden = any(w[0] <= area[0] and w[1] <= area[1] and w[2] >= area[2] and w[3] >= area[3] for w in in_front)
            title = ctypes.create_unicode_buffer(200)
            user32.GetWindowTextW(window, title, 200)
            user32.GetClassNameW(window, kind := ctypes.create_unicode_buffer(64), 64)
            if not title.value.strip() or kind.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"): continue
            in_front.append(area)
            if not hidden: titles.append(title.value.strip())
        return titles

    def _windows_above():
        """[(window, area)], the frontmost first."""
        found, own = [], os.getpid()

        def look(window, _):
            if not user32.IsWindowVisible(window) or user32.IsIconic(window): return True
            process, cloaked, rect, name = wintypes.DWORD(), wintypes.DWORD(), wintypes.RECT(), ctypes.create_unicode_buffer(64)
            user32.GetWindowThreadProcessId(window, byref(process))
            if process.value == own: return True
            dwmapi.DwmGetWindowAttribute(window, 14, byref(cloaked), 4)
            if cloaked.value or user32.GetWindowLongW(window, -20) & 0x20: return True
            # Fully see-through, such as the overlay of a graphics driver that covers the whole screen
            alpha, flags = ctypes.c_ubyte(), wintypes.DWORD()
            if user32.GetLayeredWindowAttributes(window, None, byref(alpha), byref(flags)) and flags.value & 2 and alpha.value == 0: return True
            user32.GetClassNameW(window, name, 64)
            if name.value in ("Progman", "WorkerW"): return True
            # The area that shows, without the invisible border around it
            if dwmapi.DwmGetWindowAttribute(window, 9, byref(rect), ctypes.sizeof(rect)) != 0: user32.GetWindowRect(window, byref(rect))
            if rect.right - rect.left > 2 and rect.bottom - rect.top > 2: found.append((window, (rect.left, rect.top, rect.right, rect.bottom)))
            return True
        user32.EnumWindows(ENUM_WINDOWS(look), 0)
        return found

    def mouse_pressed():
        """Whether a mouse button is down. Only ever ask for these three, never for a key of the keyboard."""
        return any(user32.GetAsyncKeyState(button) & 0x8000 for button in (0x01, 0x02, 0x04))

    def wallpaper(screen_left, screen_top):
        """(path, position, color) of the wallpaper on the screen with this corner, or None."""
        try:
            desk = create("C2CF3110-460E-4FC1-B9D0-8A1C0C9CC4BD", "B92B56A9-8B55-4E14-9A89-0199BBB6F93B")
            count, position, color = wintypes.UINT(), c_int(), wintypes.DWORD()
            desk.call(6, byref(count), types=(c_void_p,))
            desk.call(11, byref(position), types=(c_void_p,))
            desk.call(9, byref(color), types=(c_void_p,))
            for number in range(count.value):
                name, path, rect = c_void_p(), c_void_p(), wintypes.RECT()
                desk.call(5, number, byref(name), types=(wintypes.UINT, c_void_p))
                try:
                    try: desk.call(7, name, byref(rect), types=(c_void_p, c_void_p))
                    except OSError: continue # Not connected now
                    if abs(rect.left - screen_left) > 4 or abs(rect.top - screen_top) > 4: continue
                    desk.call(4, name, byref(path), types=(c_void_p, c_void_p))
                    text = ctypes.wstring_at(path.value) if path else ""
                    return text, position.value, QColor(color.value & 255, color.value >> 8 & 255, color.value >> 16 & 255)
                finally:
                    ole32.CoTaskMemFree(name)
                    ole32.CoTaskMemFree(path)
        except OSError as e:
            print(f"Wallpaper Error: {e}")
        return None
else:
    # Other systems have no icons to play with yet. Digit can still draw on the wallpaper there.
    def find_icons(): return []
    def place_pictures(icons, scale_at): pass
    def load_picture(icon, size): return None
    def windows_above(): return []
    def window_titles(left, top, right, bottom): return None
    def mouse_pressed(): return False
    def wallpaper(screen_left, screen_top): return None


def is_covered(left, top, right, bottom, windows):
    return any(left < w[2] and right > w[0] and top < w[3] and bottom > w[1] for w in windows)


def paint_wallpaper(details, wide, tall):
    """The whole wallpaper of a screen of this size, as Windows shows it, or None if it isn't clear how."""
    if not details: return None
    path, position, color = details
    whole = QImage(wide, tall, QImage.Format.Format_RGB32)
    whole.fill(color)
    if not path: return whole
    image = QImage(path)
    if image.isNull() or position not in (0, 2, 3, 4): return None
    across, down = wide / image.width(), tall / image.height()
    if position == 0: across = down = 1
    elif position == 3: across = down = min(across, down)
    elif position == 4: across = down = max(across, down)
    w, h = round(image.width() * across), round(image.height() * down)
    painter = QPainter(whole)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRect((wide - w) // 2, (tall - h) // 2, w, h), image)
    painter.end()
    return whole


def pixels(image):
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    data = image.constBits().asstring(image.sizeInBytes())
    return numpy.frombuffer(data, numpy.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)[:, :image.width(), :3].astype(float)


def background_behind(shot, patch):
    """What the desktop looks like without the icon in shot.

    shot: the icon as it shows on the screen. patch: the same part of the wallpaper file, or None.
    If that doesn't fit the rim of shot, such as with a moving wallpaper, it is filled in from the rim.
    """
    if shot.width() < 3 or shot.height() < 3: return shot
    seen = pixels(shot)
    if patch is not None and patch.size() == shot.size():
        apart = numpy.abs(pixels(patch) - seen).mean(axis=2)
        if numpy.median(numpy.concatenate([apart[0], apart[-1], apart[:, 0], apart[:, -1]])) <= 8: return patch
    tall, wide = seen.shape[:2]
    down, across = numpy.linspace(0, 1, tall)[:, None, None], numpy.linspace(0, 1, wide)[None, :, None]
    corners = (seen[0, 0] * (1 - down) * (1 - across) + seen[0, -1] * (1 - down) * across
               + seen[-1, 0] * down * (1 - across) + seen[-1, -1] * down * across)
    filled = (seen[:1] * (1 - down) + seen[-1:] * down + seen[:, :1] * (1 - across) + seen[:, -1:] * across - corners)
    out = numpy.full((tall, wide, 4), 255, numpy.uint8)
    out[:, :, :3] = numpy.clip(filled, 0, 255).astype(numpy.uint8)
    return QImage(out.tobytes(), wide, tall, wide * 4, QImage.Format.Format_RGB32).copy()
