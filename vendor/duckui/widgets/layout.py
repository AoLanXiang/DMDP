"""小工具：横向 / 纵向排布，省掉一堆临时变量。"""
from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget


def hrow(*widgets: QWidget, spacing: int = 8, margins: tuple[int, int, int, int] = (0, 0, 0, 0),
         trailing_stretch: bool = True) -> QWidget:
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for w in widgets:
        lay.addWidget(w)
    if trailing_stretch:
        lay.addStretch(1)
    return box


def vcol(*widgets: QWidget, spacing: int = 8, margins: tuple[int, int, int, int] = (0, 0, 0, 0),
         trailing_stretch: bool = False) -> QWidget:
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for w in widgets:
        lay.addWidget(w)
    if trailing_stretch:
        lay.addStretch(1)
    return box


def spacer(w: int = 0, h: int = 0) -> QWidget:
    box = QWidget()
    if w and h:
        box.setFixedSize(w, h)
    else:
        box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    return box