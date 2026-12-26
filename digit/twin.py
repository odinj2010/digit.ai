"""Digit's other half while it walks out of one side of the screens and in on the other."""
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QWidget


class Twin(QWidget):
    """A click-through window that shows a live picture of another one."""

    def __init__(self, original):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.original = original
        self.picture = None

    def show_at(self, x, y, wide, tall):
        # Not grab(), which paints a background behind the character
        original = self.original()
        scale = original.devicePixelRatio()
        self.picture = QPixmap(original.size() * scale)
        self.picture.setDevicePixelRatio(scale)
        self.picture.fill(Qt.GlobalColor.transparent)
        original.render(self.picture, flags=QWidget.RenderFlag.DrawChildren)
        if self.width() != wide or self.height() != tall:
            self.setFixedSize(wide, tall)
        if self.pos() != QPoint(x, y):
            self.move(x, y)
        if self.isHidden():
            self.show()
        self.update()

    def paintEvent(self, event):
        if self.picture:
            QPainter(self).drawPixmap(self.rect(), self.picture)
