"""无边框圆角窗口：外阴影、标题栏拖动、边缘缩放、最大化同步、几何记忆。"""
from __future__ import annotations

from PyQt6.QtCore import QSettings, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWidgets import (
    QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from . import icons
from .theme import Theme, current_theme
from .widgets.base import repolish
from .widgets.button import WindowButton
from .widgets.nav import NavSidebar
from .widgets.stack import PageStack


class TitleBar(QFrame):
    minimize_requested = pyqtSignal()
    maximize_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, title: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        t = current_theme()
        self.setObjectName("titleBar")
        self.setFixedHeight(t.titlebar_h)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(t.pad, 0, 10, 0)
        lay.setSpacing(10)

        self._title = QLabel(title)
        self._title.setObjectName("titleText")
        lay.addWidget(self._title)

        self._sub = QLabel("")
        self._sub.setObjectName("titleSub")
        lay.addWidget(self._sub)
        lay.addStretch(1)

        self._actions = QHBoxLayout()
        self._actions.setSpacing(6)
        lay.addLayout(self._actions)

        self._btn_min = WindowButton("min", "最小化")
        self._btn_max = WindowButton("max", "最大化")
        self._btn_close = WindowButton("close", "关闭", close=True)
        self._btn_min.clicked.connect(self.minimize_requested)
        self._btn_max.clicked.connect(self.maximize_requested)
        self._btn_close.clicked.connect(self.close_requested)
        for b in (self._btn_min, self._btn_max, self._btn_close):
            lay.addWidget(b)

    # ---------------------------------------------------------------- API
    def set_title(self, text: str) -> None:
        self._title.setText(text)

    def set_subtitle(self, text: str) -> None:
        self._sub.setText(f"·  {text}" if text else "")

    def add_action(self, widget: QWidget) -> QWidget:
        self._actions.addWidget(widget)
        return widget

    def set_maximized(self, maximized: bool) -> None:
        self._btn_max.set_icon_name("restore" if maximized else "max")
        self._btn_max.setToolTip("还原" if maximized else "最大化")

    # ---------------------------------------------------------------- 拖动
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()
                return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.maximize_requested.emit()


class DuckWindow(QWidget):
    """主窗口。

        win = DuckWindow("DMDP")
        win.add_page("overview", OverviewPage(), "总览", icon="grid")
        win.resize(1180, 740); win.show()

    sidebar=False 时不建侧栏，win.body 可自由摆布局。
    """

    HOT = 7  # 边缘缩放热区

    def __init__(self, title: str = "DuckUI", *, theme: Theme | None = None,
                 sidebar: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme or current_theme()
        t = self.theme
        self.setWindowTitle(title)
        self.setWindowIcon(QIcon(icons.logo(64, t.palette.accent, t.palette.on_accent, dpr=1.0)))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(880, 560)
        self.setMouseTracking(True)

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(t.shadow, t.shadow, t.shadow, t.shadow)
        self._outer.setSpacing(0)

        self.frame = QFrame()
        self.frame.setObjectName("duckFrame")
        self._outer.addWidget(self.frame)

        self._shadow = QGraphicsDropShadowEffect(self.frame)
        self._shadow.setBlurRadius(t.shadow * 1.5)
        self._shadow.setOffset(0, 5)
        shadow_color = QColor(t.palette.shadow)
        shadow_color.setAlpha(150 if t.palette.is_dark else 60)
        self._shadow.setColor(shadow_color)
        self.frame.setGraphicsEffect(self._shadow)

        inner = QVBoxLayout(self.frame)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(0)

        self.titlebar = TitleBar(title)
        self.titlebar.minimize_requested.connect(self.showMinimized)
        self.titlebar.maximize_requested.connect(self.toggle_maximized)
        self.titlebar.close_requested.connect(self.close)
        inner.addWidget(self.titlebar)

        self.content = QWidget()
        self.body = QHBoxLayout(self.content)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(0)
        inner.addWidget(self.content, 1)

        self._pages: dict[object, int] = {}
        self._settings: QSettings | None = None
        self._restored_geometry = False

        self.sidebar: NavSidebar | None = NavSidebar(t.sidebar_w) if sidebar else None
        if self.sidebar is not None:
            self.body.addWidget(self.sidebar)
            self.sidebar.activated.connect(self._on_nav)

        self.stack = PageStack()
        self.body.addWidget(self.stack, 1)
        self.stack.page_changed.connect(self._on_page_changed)

    # ---------------------------------------------------------------- 页面
    def add_page(self, key, page: QWidget, text: str | None = None,
                 icon: str = "grid", badge: str | None = None) -> int:
        if self.sidebar is not None:
            self.sidebar.add(key, text or getattr(page, "title", str(key)), icon, badge)
        index = self.stack.add_page(page)
        self._pages[key] = index
        if self.stack.count() == 1:
            self._on_page_changed(0)
        return index

    def goto(self, key, animate: bool = True) -> None:
        index = self._pages.get(key)
        if index is not None:
            self.stack.goto(index, animate=animate)

    def _on_nav(self, key) -> None:
        self.goto(key)

    def _on_page_changed(self, index: int) -> None:
        page = self.stack.widget(index)
        self.titlebar.set_subtitle(getattr(page, "title", "") if page is not None else "")
        # 反向同步：无论从导航还是代码切页，侧栏高亮都跟着走
        if self.sidebar is not None:
            for key, idx in self._pages.items():
                if idx == index:
                    self.sidebar.select(key, emit=False)
                    break

    # ---------------------------------------------------------------- 主题
    def set_theme(self, theme: Theme) -> None:
        """换肤：全局 QSS + 自绘控件广播 + 窗口阴影色一起更新。"""
        from PyQt6.QtWidgets import QApplication

        from .theme import apply_theme

        self.theme = theme
        apply_theme(QApplication.instance(), theme)
        color = QColor(theme.palette.shadow)
        color.setAlpha(150 if theme.palette.is_dark else 60)
        self._shadow.setColor(color)
        self._sync_window_state()

    # ---------------------------------------------------------------- 窗口状态
    def toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._sync_window_state()

    def _sync_window_state(self) -> None:
        maximized = self.isMaximized()
        m = 0 if maximized else self.theme.shadow
        self._outer.setContentsMargins(m, m, m, m)
        self.frame.setProperty("maximized", "true" if maximized else "false")
        repolish(self.frame)
        self._shadow.setEnabled(not maximized)
        self.titlebar.set_maximized(maximized)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange:
            self._sync_window_state()

    # ---------------------------------------------------------------- 缩放
    def _edges_at(self, x: int, y: int):
        if self.isMaximized():
            return None
        m, w, h = self.HOT, self.width(), self.height()
        edges = None
        if x <= m:
            edges = Qt.Edge.LeftEdge
        elif x >= w - m:
            edges = Qt.Edge.RightEdge
        if y <= m:
            edges = Qt.Edge.TopEdge if edges is None else edges | Qt.Edge.TopEdge
        elif y >= h - m:
            edges = Qt.Edge.BottomEdge if edges is None else edges | Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            edges = self._edges_at(int(e.position().x()), int(e.position().y()))
            handle = self.windowHandle()
            if edges is not None and handle is not None:
                handle.startSystemResize(edges)
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        edges = self._edges_at(int(e.position().x()), int(e.position().y()))
        if edges is None:
            self.unsetCursor()
        elif edges & Qt.Edge.LeftEdge and edges & Qt.Edge.TopEdge:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges & Qt.Edge.RightEdge and edges & Qt.Edge.BottomEdge:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges & Qt.Edge.RightEdge and edges & Qt.Edge.TopEdge:
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges & Qt.Edge.LeftEdge and edges & Qt.Edge.BottomEdge:
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        super().mouseMoveEvent(e)

    # ---------------------------------------------------------------- 其他
    def center(self) -> None:
        screen = self.screen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)

    def remember_geometry(self, key: str = "main") -> None:
        self._settings = QSettings("DuckUI", key)
        geo = self._settings.value("geometry")
        if geo is not None and self.restoreGeometry(geo):
            self._restored_geometry = True

    def showEvent(self, e):
        super().showEvent(e)
        self._sync_window_state()
        if not self._restored_geometry:
            self.center()
            self._restored_geometry = True

    def closeEvent(self, e):
        if self._settings is not None:
            self._settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(e)