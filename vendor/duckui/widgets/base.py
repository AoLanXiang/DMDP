"""自绘控件共用的主题绑定。"""
from __future__ import annotations

from PyQt6.QtWidgets import QWidget

from ..theme import Theme, current_theme, theme_hub


class Themed:
    """混入自绘控件：初始化时订阅 theme_hub，切主题自动重绘。

    用法：
        class MyWidget(QWidget, Themed):
            def __init__(self):
                super().__init__()
                self.bind_theme()
            def apply_theme(self, theme: Theme) -> None:
                self.update()
    """

    theme: Theme

    def bind_theme(self) -> None:
        self.theme = current_theme()
        theme_hub().changed.connect(self._duck_theme_changed)
        self.apply_theme(self.theme)

    def _duck_theme_changed(self, theme: Theme) -> None:
        self.theme = theme
        self.apply_theme(theme)

    def apply_theme(self, theme: Theme) -> None:
        """子类覆盖：重新渲染图标 / 更新几何 / 重绘。"""
        self.update()


def repolish(widget: QWidget) -> None:
    """动态属性（role / variant）改变后，让 QSS 重新生效。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()