"""页面栈：切换时给新页面做一次淡入。"""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, pyqtSignal
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QStackedWidget, QWidget


class PageStack(QStackedWidget):
    page_changed = pyqtSignal(int)

    def add_page(self, page: QWidget, switch: bool = False) -> int:
        index = self.addWidget(page)
        if switch:
            self.setCurrentIndex(index)
        return index

    def goto(self, index: int, animate: bool = True) -> None:
        if index < 0 or index >= self.count() or index == self.currentIndex():
            return
        page = self.widget(index)
        if not animate:
            self.setCurrentIndex(index)
            self.page_changed.emit(index)
            return

        effect = QGraphicsOpacityEffect(page)
        effect.setOpacity(0.0)
        page.setGraphicsEffect(effect)
        self.setCurrentIndex(index)

        anim = QPropertyAnimation(effect, b"opacity", page)
        anim.setDuration(170)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda pg=page: pg.setGraphicsEffect(None))
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

        self.page_changed.emit(index)