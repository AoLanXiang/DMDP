"""按钮：DuckButton（带语义变体、可选图标）、IconButton、WindowButton。"""
from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QPushButton, QSizePolicy, QToolButton, QWidget

from .. import icons
from ..theme import Theme
from .base import Themed


class DuckButton(QPushButton, Themed):
    """variant: primary / ghost / danger / link，留空为普通按钮。

    icon_name 传 icons 里的名字（如 "download"），图标颜色跟随变体与主题。
    """

    def __init__(self, text: str = "", variant: str | None = None,
                 icon_name: str | None = None, parent: QWidget | None = None):
        super().__init__(text, parent)
        self._variant = variant
        self._icon_name = icon_name
        if variant:
            self.setProperty("variant", variant)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        if icon_name:
            self.setIconSize(QSize(16, 16))
        self.bind_theme()

    def apply_theme(self, theme: Theme) -> None:
        icon = _icon(self._icon_name, self._color(theme))
        self.setIcon(icon if icon is not None else QIcon())

    def _color(self, theme: Theme) -> str:
        p = theme.palette
        return {
            "primary": p.on_accent,
            "danger": p.danger,
            "ghost": p.text_muted,
            "link": p.accent,
        }.get(self._variant or "", p.text)

    def set_icon_name(self, name: str | None) -> None:
        self._icon_name = name
        self.apply_theme(self.theme)


def _icon(name: str | None, color: str):
    return icons.icon(name, color, 16) if name else None


class IconButton(QToolButton, Themed):
    """纯图标按钮，hover 时图标从 muted 提亮到正文色。"""

    def __init__(self, icon_name: str, tooltip: str = "", size: int = 32,
                 icon_size: int = 17, parent: QWidget | None = None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._hover = False
        self.setObjectName("winBtn")
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(size, int(size * 0.875))
        self.setIconSize(QSize(icon_size, icon_size))
        self.bind_theme()

    def apply_theme(self, theme: Theme) -> None:
        p = theme.palette
        color = p.text if self._hover else p.text_muted
        self.setIcon(icons.icon(self._icon_name, color, self._icon_size))

    def set_icon_name(self, name: str) -> None:
        self._icon_name = name
        self.apply_theme(self.theme)

    def enterEvent(self, e):
        self._hover = True
        self.apply_theme(self.theme)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.apply_theme(self.theme)
        super().leaveEvent(e)


class WindowButton(IconButton):
    """标题栏按钮：关闭键 hover 时图标转白，配合红色底。"""

    def __init__(self, icon_name: str, tooltip: str, close: bool = False,
                 parent: QWidget | None = None):
        super().__init__(icon_name, tooltip, size=34, icon_size=16, parent=parent)
        self._close = close
        if close:
            self.setObjectName("winClose")

    def apply_theme(self, theme: Theme) -> None:
        p = theme.palette
        hover = getattr(self, "_hover", False)
        if getattr(self, "_close", False) and hover:
            color = "#FFFFFF"
        elif hover:
            color = p.text
        else:
            color = p.text_muted
        self.setIcon(icons.icon(self._icon_name, color, self._icon_size))