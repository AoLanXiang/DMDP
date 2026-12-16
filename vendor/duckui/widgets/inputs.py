"""输入类控件：下拉框（自绘箭头，避免依赖图片资源）。"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QComboBox, QWidget

from .. import icons
from ..theme import Theme
from .base import Themed


class DuckComboBox(QComboBox, Themed):
    """QComboBox + 自绘箭头。QSS 里留出右侧 padding，箭头颜色跟随主题。"""

    def __init__(self, items: list[str] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        if items:
            self.addItems(items)
        self.bind_theme()

    def apply_theme(self, theme: Theme) -> None:
        self.update()

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pm = icons.pixmap("chevron-down", self.theme.palette.text_muted, 12,
                          dpr=self.devicePixelRatioF())
        p.drawPixmap(QPointF(self.width() - 21, (self.height() - 12) / 2), pm)