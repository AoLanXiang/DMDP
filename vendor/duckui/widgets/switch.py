"""自绘开关：轨道颜色与旋钮位置都带动画，不依赖 QSS。"""
from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, QRectF, Qt, pyqtProperty,
)
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton, QWidget

from ..theme import Theme
from .base import Themed


def _lerp(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


class DuckSwitch(QAbstractButton, Themed):
    """开关。用法：sw = DuckSwitch(checked=True); sw.toggled.connect(...)"""

    def __init__(self, checked: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(42, 24)

        self._p = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"progress", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._on_toggled)
        self.bind_theme()

    # 动画驱动的进度 0..1
    def _get_progress(self) -> float:
        return self._p

    def _set_progress(self, value: float) -> None:
        self._p = value
        self.update()

    progress = pyqtProperty(float, _get_progress, _set_progress)

    def _on_toggled(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._p)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def apply_theme(self, theme: Theme) -> None:
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self.theme.palette
        h = float(self.height())
        r = h / 2

        track = QRectF(0.5, 0.5, self.width() - 1, h - 1)
        off = QColor(pal.surface_alt) if pal.is_dark else QColor(pal.border)
        fill = _lerp(off, QColor(pal.accent), self._p)
        p.setPen(QPen(QColor(pal.border), 1))
        p.setBrush(fill)
        p.drawRoundedRect(track, r, r)

        d = h - 7
        x = 3.5 + (self.width() - 7 - d) * self._p
        knob = QRectF(x, 3.5, d, d)
        p.setPen(QPen(QColor(0, 0, 0, 55), 1) if self._p < 0.5 else Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(knob)