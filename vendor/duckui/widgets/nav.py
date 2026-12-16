"""侧边导航：品牌区 + 分组 + 条目，条目自绘（图标、选中胶囊、角标）。"""
from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget,
)

from .. import icons
from ..theme import Theme
from .base import Themed


class NavItem(QWidget, Themed):
    """单个导航条目。key 由调用方定义（字符串、枚举都行）。"""

    clicked = pyqtSignal(object)

    HEIGHT = 38

    def __init__(self, key, text: str, icon_name: str = "grid", badge: str | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self._text = text
        self._icon_name = icon_name
        self._badge = badge
        self._active = False
        self._hover = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.bind_theme()

    # ---------------------------------------------------------------- 状态
    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def is_active(self) -> bool:
        return self._active

    def set_badge(self, badge: str | None) -> None:
        self._badge = badge
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(160, self.HEIGHT)

    # ---------------------------------------------------------------- 交互
    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.key)
        super().mouseReleaseEvent(e)

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self.theme.palette
        rect = QRectF(self.rect())
        r = self.theme.radius_sm + 2

        if self._active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal.accent))
            p.drawRoundedRect(rect, r, r)
            fg = QColor(pal.on_accent)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(pal.surface_alt))
            p.drawRoundedRect(rect, r, r)
            fg = QColor(pal.text)
        else:
            fg = QColor(pal.text_muted)

        # 图标
        ip = icons.pixmap(self._icon_name, fg, 17, dpr=self.devicePixelRatioF())
        p.drawPixmap(QRectF(12, (rect.height() - 17) / 2, 17, 17), ip, QRectF(ip.rect()))

        # 文字
        f = QFont(self.font())
        f.setPixelSize(self.theme.fs)
        f.setWeight(QFont.Weight.DemiBold if self._active else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(fg)
        right = rect.width() - 12
        if self._badge:
            right -= 34
        text_rect = QRectF(39, 0, max(0.0, right - 39), rect.height())
        metrics = QFontMetrics(f)
        elided = metrics.elidedText(self._text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

        # 角标
        if self._badge:
            bf = QFont(self.font())
            bf.setPixelSize(max(10, self.theme.fs - 2))
            bf.setWeight(QFont.Weight.DemiBold)
            p.setFont(bf)
            bw = max(20.0, QFontMetrics(bf).horizontalAdvance(self._badge) + 12)
            bh = 18.0
            bx = rect.width() - 12 - bw
            by = (rect.height() - bh) / 2
            p.setPen(Qt.PenStyle.NoPen)
            if self._active:
                pill = QColor(pal.on_accent)
                pill.setAlpha(38)
                p.setBrush(pill)
            else:
                p.setBrush(QColor(pal.border))
            p.drawRoundedRect(QRectF(bx, by, bw, bh), bh / 2, bh / 2)
            p.setPen(QColor(pal.on_accent) if self._active else QColor(pal.text))
            p.drawText(QRectF(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, self._badge)


class NavSidebar(QFrame, Themed):
    """侧边栏。add() 注册条目，select() 切换，activated 发 key。"""

    activated = pyqtSignal(object)

    def __init__(self, width: int | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._items: dict[object, NavItem] = {}
        self._current: object | None = None

        self.bind_theme()
        self.setFixedWidth(width or self.theme.sidebar_w)

        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(12, 12, 12, 14)
        self._lay.setSpacing(2)

        # 品牌区
        self._brand = QWidget()
        self._brand.setFixedHeight(44)
        brand_lay = QHBoxLayout(self._brand)
        brand_lay.setContentsMargins(8, 4, 4, 10)
        brand_lay.setSpacing(10)
        self._logo = QLabel()
        self._logo.setFixedSize(30, 30)
        self._logo.setPixmap(icons.logo(30, self.theme.palette.accent,
                                       self.theme.palette.on_accent,
                                       dpr=self.devicePixelRatioF()))
        brand_lay.addWidget(self._logo)
        name_box = QVBoxLayout()
        name_box.setSpacing(0)
        name_box.setContentsMargins(0, 0, 0, 0)
        self._title = QLabel("DuckUI")
        self._title.setProperty("role", "h2")
        self._sub = QLabel("PyQt6 底座")
        self._sub.setProperty("role", "small")
        name_box.addWidget(self._title)
        name_box.addWidget(self._sub)
        brand_lay.addLayout(name_box)
        brand_lay.addStretch(1)
        self._lay.addWidget(self._brand)
        self._lay.addStretch(1)  # 条目插在它前面，保证全部贴着顶部排列

    def set_brand(self, title: str, subtitle: str = "", pixmap=None) -> None:
        """替换左上角品牌区（应用名 / 副标题 / logo）。"""
        self._title.setText(title)
        self._sub.setText(subtitle)
        self._sub.setVisible(bool(subtitle))
        if pixmap is not None:
            self._logo.setPixmap(pixmap)

    def _insert(self, widget: QWidget) -> None:
        self._lay.insertWidget(self._lay.count() - 1, widget)

    # ---------------------------------------------------------------- 构建
    def add_group(self, text: str) -> QLabel:
        lab = QLabel(text)
        lab.setProperty("role", "small")
        lab.setContentsMargins(9, 12, 8, 4)
        self._insert(lab)
        return lab

    def add(self, key, text: str, icon_name: str = "grid", badge: str | None = None) -> NavItem:
        item = NavItem(key, text, icon_name, badge)
        item.clicked.connect(self._on_clicked)
        self._items[key] = item
        self._insert(item)
        if self._current is None:
            self.select(key, emit=False)
        return item

    def add_footer(self, widget: QWidget) -> None:
        """放在最底部（弹簧之后）。"""
        self._lay.addWidget(widget)

    def item(self, key) -> NavItem | None:
        return self._items.get(key)

    # ---------------------------------------------------------------- 状态
    def _on_clicked(self, key) -> None:
        if key != self._current:
            self.select(key)

    def select(self, key, emit: bool = True) -> None:
        if key not in self._items:
            return
        for k, it in self._items.items():
            it.set_active(k == key)
        self._current = key
        if emit:
            self.activated.emit(key)

    def current(self):
        return self._current

    # ---------------------------------------------------------------- 绘制
    def apply_theme(self, theme: Theme) -> None:
        if hasattr(self, "_logo"):
            self._logo.setPixmap(icons.logo(30, theme.palette.accent, theme.palette.on_accent,
                                            dpr=self.devicePixelRatioF()))
        self.update()

    def paintEvent(self, e) -> None:
        pal = self.theme.palette
        r = self.theme.radius_lg
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        path = QPainterPath()
        path.moveTo(0, 0)
        path.lineTo(w, 0)
        path.lineTo(w, h)
        path.lineTo(r, h)
        path.quadTo(0, h, 0, h - r)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal.surface))
        p.drawPath(path)
        p.setPen(QColor(pal.border))
        p.drawLine(int(w) - 1, 0, int(w) - 1, int(h - r))