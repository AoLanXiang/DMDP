"""轻提示 Toast：底部居中、淡入淡出，同一父窗口只留一条。"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QEasingCurve, QPropertyAnimation, QRectF, QTimer, Qt
from PyQt6.QtGui import QColor, QFontMetrics, QPainter
from PyQt6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QWidget

from .. import icons
from ..theme import Theme
from .base import Themed

_KINDS = {
    "info": ("info", "info"),
    "ok": ("check", "success"),
    "warn": ("warn", "danger"),
}


class DuckToast(QFrame, Themed):
    MARGIN_BOTTOM = 28

    def __init__(self, parent: QWidget, text: str, kind: str = "info", duration: int = 2400):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._kind = kind if kind in _KINDS else "info"
        self._closing = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 18, 10)
        lay.setSpacing(9)

        self._icon = QLabel()
        self._icon.setFixedSize(16, 16)
        lay.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignVCenter)

        self._text = QLabel(text)
        self._text.setWordWrap(False)
        lay.addWidget(self._text, 1)

        self.bind_theme()
        # 先按文字实际宽度定宽，短句不折行，长句封顶 360 再折行
        if QFontMetrics(self._text.font()).horizontalAdvance(text) > 360:
            self._text.setWordWrap(True)
            self._text.setFixedWidth(360)
        self.adjustSize()

        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setOpacity(0.0)
        self.setGraphicsEffect(self._fx)

        parent.installEventFilter(self)
        self.show()
        self.raise_()
        self._reposition()
        self._animate(1.0, 170)
        QTimer.singleShot(duration, self._dismiss)

    # ---------------------------------------------------------------- 主题
    def apply_theme(self, theme: Theme) -> None:
        name, role = _KINDS[self._kind]
        color = getattr(theme.palette, role)
        self._icon.setPixmap(icons.pixmap(name, color, 16, dpr=self.devicePixelRatioF()))
        self.update()

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self.theme.palette
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = QColor(pal.surface_alt)
        p.setPen(QColor(pal.border))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 10, 10)

    # ---------------------------------------------------------------- 位置
    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = max(12, (parent.width() - self.width()) // 2)
        y = max(12, parent.height() - self.height() - self.MARGIN_BOTTOM)
        self.move(x, y)

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self._reposition()
        return super().eventFilter(obj, event)

    # ---------------------------------------------------------------- 生命周期
    def _animate(self, target: float, ms: int) -> None:
        anim = QPropertyAnimation(self._fx, b"opacity", self)
        anim.setDuration(ms)
        anim.setStartValue(self._fx.opacity())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _dismiss(self) -> None:
        if self._closing:
            return
        self._closing = True
        anim = QPropertyAnimation(self._fx, b"opacity", self)
        anim.setDuration(220)
        anim.setStartValue(self._fx.opacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.finished.connect(self.deleteLater)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    @classmethod
    def show_toast(cls, parent: QWidget, text: str, kind: str = "info",
                   duration: int = 2400) -> "DuckToast":
        old = getattr(parent, "_duck_toast", None)
        if old is not None:
            try:
                old.deleteLater()
            except RuntimeError:
                pass
        toast = cls(parent, text, kind, duration)
        parent._duck_toast = toast
        return toast