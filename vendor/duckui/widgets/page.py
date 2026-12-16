"""页面基类：统一标题区（标题 / 副标题 / 右上操作）+ 内容区 body。"""
from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..theme import current_theme


class DuckPage(QWidget):
    """子类只需定义 title / subtitle 并实现 build()。

    内容加到 self.body；需要放在标题右侧的按钮用 add_action()。
    """

    title: str = ""
    subtitle: str = ""
    # True 时内容区吃满剩余高度（表格、日志页用）；False 则内容顶对齐
    fill: bool = False

    def __init__(self, title: str | None = None, subtitle: str | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        t = current_theme()
        if title is not None:
            self.title = title
        if subtitle is not None:
            self.subtitle = subtitle

        root = QVBoxLayout(self)
        root.setContentsMargins(t.pad + 10, t.pad + 4, t.pad + 10, t.pad)
        root.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(3)

        if self.title:
            self._title_label = QLabel(self.title)
            self._title_label.setProperty("role", "h1")
            self._title_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            titles.addWidget(self._title_label)
        if self.subtitle:
            self._subtitle_label = QLabel(self.subtitle)
            self._subtitle_label.setProperty("role", "small")
            self._subtitle_label.setWordWrap(True)
            self._subtitle_label.setSizePolicy(QSizePolicy.Policy.Preferred,
                                               QSizePolicy.Policy.Fixed)
            titles.addWidget(self._subtitle_label)

        head.addLayout(titles, 1)
        self._actions = QHBoxLayout()
        self._actions.setSpacing(8)
        head.addLayout(self._actions, 0)
        root.addLayout(head)
        root.addSpacing(t.gap + 4)

        self.body = QVBoxLayout()
        self.body.setSpacing(t.gap)
        root.addLayout(self.body, 1 if self.fill else 0)

        self.build()

        if not self.fill:
            root.addStretch(1)  # 内容顶对齐，多余高度留在底部而不是被标题区吃掉

    def build(self) -> None:
        """子类在这里搭内容。"""

    def add_action(self, widget: QWidget) -> QWidget:
        self._actions.addWidget(widget)
        return widget

    def add_body(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget