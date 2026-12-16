"""内容容器：卡片、分隔线、统计行、设置行、状态标签。"""
from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget,
)

from ..theme import Theme, current_theme
from .base import Themed

_KIND_ROLE = {"ok": "success", "warn": "danger", "info": "info", "muted": "text_muted"}


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    lab.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    return lab


class DuckCard(QFrame):
    """卡片。内容加到 self.body；右上角可用 add_header_widget 挂按钮。"""

    def __init__(self, title: str = "", subtitle: str = "",
                 parent: QWidget | None = None, padding: int | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        t = current_theme()
        pad = padding if padding is not None else t.pad

        root = QVBoxLayout(self)
        root.setContentsMargins(pad, pad - 2, pad, pad - 2)
        root.setSpacing(10)

        self._head = QHBoxLayout()
        self._head.setSpacing(10)
        self._titles = QVBoxLayout()
        self._titles.setSpacing(2)
        if title:
            self._titles.addWidget(label(title, "h2"))
        if subtitle:
            self._titles.addWidget(label(subtitle, "small", wrap=True))
        self._head.addLayout(self._titles, 1)
        root.addLayout(self._head)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        root.addLayout(self.body, 1)
        self.body.addStretch(1)  # add() 插在它前面，内容保持顶对齐

    def add_header_widget(self, widget: QWidget) -> QWidget:
        self._head.addWidget(widget, 0, Qt.AlignmentFlag.AlignTop)
        return widget

    def add(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.insertWidget(max(0, self.body.count() - 1), widget, stretch)
        return widget


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


class StatRow(QWidget):
    """左侧说明、右侧数值（数值可用等宽字体）。"""

    def __init__(self, name: str, value: str = "", mono: bool = False,
                 parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(10)
        lay.addWidget(label(name, "muted"))
        lay.addStretch(1)
        self._value = label(value, "mono" if mono else None)
        lay.addWidget(self._value)

    def set_value(self, text: str) -> None:
        self._value.setText(text)


class SettingRow(QWidget):
    """设置项：标题 + 说明，右侧放开关或下拉。"""

    def __init__(self, title: str, desc: str = "", control: QWidget | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(16)

        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(title))
        if desc:
            texts.addWidget(label(desc, "small", wrap=True))
        lay.addLayout(texts, 1)

        self.control = control
        if control is not None:
            lay.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class Badge(QWidget, Themed):
    """小状态标签：ok / warn / info / muted。宽度随文字自适应。"""

    def __init__(self, text: str, kind: str = "muted", parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._kind = kind
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(22)
        self.bind_theme()

    def set_kind(self, kind: str) -> None:
        self._kind = kind
        self.update()

    def set_text(self, text: str) -> None:
        self._text = text
        self.updateGeometry()
        self.update()

    def _font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(max(10, self.theme.fs - 2))
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def sizeHint(self) -> QSize:
        w = QFontMetrics(self._font()).horizontalAdvance(self._text) + 24
        return QSize(int(w), 22)

    def _color(self, theme: Theme) -> QColor:
        return QColor(getattr(theme.palette, _KIND_ROLE.get(self._kind, "text_muted")))

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        c = self._color(self.theme)
        bg = QColor(c)
        bg.setAlpha(46)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        border = QColor(c)
        border.setAlpha(90)
        p.setPen(QPen(border, 1))
        p.setBrush(bg)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        p.setPen(c)
        p.setFont(self._font())
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)