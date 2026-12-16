"""DuckUI 组件示例：三个页面，全部用业务视角的写法，不做炫技。

运行：python -m duckui.demo
离屏截图：python -m duckui.demo --shot preview.png [--theme light] [--page 1]
"""
from __future__ import annotations

import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QProgressBar, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import icons
from .theme import DARK, LIGHT, MIDNIGHT, Theme, apply_theme, current_theme, theme_hub
from .widgets import (
    Badge, Divider, DuckButton, DuckCard, DuckComboBox, DuckPage, DuckSwitch, DuckToast,
    IconButton, SettingRow, hrow, label,
)
from .window import DuckWindow


# ---------------------------------------------------------------- 小构件
class StatCard(QFrame):
    def __init__(self, caption: str, value: str, delta: str | None = None,
                 kind: str = "muted", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        t = current_theme()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(t.pad, t.pad - 4, t.pad, t.pad - 4)
        lay.setSpacing(6)
        lay.addWidget(label(caption, "small"))

        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(label(value, "stat"))
        if delta:
            line.addWidget(Badge(delta, kind), 0, Qt.AlignmentFlag.AlignBottom)
        line.addStretch(1)
        lay.addLayout(line)
        lay.addStretch(1)


def activity_row(icon_name: str, color: str, title: str, when: str) -> QWidget:
    row = QWidget()
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 3, 0, 3)
    lay.setSpacing(10)

    icon_label = QLabel()
    icon_label.setFixedSize(18, 18)
    icon_label.setPixmap(icons.pixmap(icon_name, color, 16))
    lay.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)

    texts = QVBoxLayout()
    texts.setSpacing(1)
    texts.addWidget(label(title))
    texts.addWidget(label(when, "small"))
    lay.addLayout(texts, 1)
    return row


# ---------------------------------------------------------------- 页面
class OverviewPage(DuckPage):
    title = "总览"
    subtitle = "DuckUI v0.2 组件示例 · 业务页只实现 build()，标题区和换肤由底盘负责"

    def build(self) -> None:
        # 三张统计卡
        stats = QWidget()
        stats_lay = QHBoxLayout(stats)
        stats_lay.setContentsMargins(0, 0, 0, 0)
        stats_lay.setSpacing(current_theme().gap)
        stats_lay.addWidget(StatCard("实例", "3", "1 个运行中", "ok"))
        stats_lay.addWidget(StatCard("下载队列", "2", "3.2 MB/s", "info"))
        stats_lay.addWidget(StatCard("占用空间", "6.8 GB", "近 7 天 +240 MB", "muted"))
        self.body.addWidget(stats)

        # 下载 + 活动
        middle = QWidget()
        mid_lay = QHBoxLayout(middle)
        mid_lay.setContentsMargins(0, 0, 0, 0)
        mid_lay.setSpacing(current_theme().gap)

        download = DuckCard("下载进度", "update-26W48.zip · 整合包")
        bar = QProgressBar()
        bar.setValue(68)
        bar.setTextVisible(False)
        download.add(bar)
        download.add(hrow(
            label("12.4 MB / 18.2 MB", "mono"),
            label("3.2 MB/s", "mono"),
            label("剩余 00:02", "mono"),
            spacing=16,
        ))
        download.add(hrow(
            DuckButton("暂停", "ghost", icon_name="pause"),
            DuckButton("取消", "danger", icon_name="close"),
            spacing=10,
        ))
        download.add(Divider())

        queued = QWidget()
        queued_lay = QHBoxLayout(queued)
        queued_lay.setContentsMargins(0, 0, 0, 0)
        queued_lay.setSpacing(10)
        queued_lay.addWidget(label("Aurora-1.20.6.zip · 排队中", "muted"))
        queued_lay.addStretch(1)
        queued_lay.addWidget(Badge("队列 2", "muted"))
        download.add(queued)
        mid_lay.addWidget(download, 2)

        activity = DuckCard("最近活动")
        activity.add(activity_row("check", current_theme().palette.success,
                                             "实例「生存 v1.0」启动完成", "2 分钟前"))
        activity.add(activity_row("download", current_theme().palette.info,
                                             "整合包 Aurora 开始下载", "18 分钟前"))
        activity.add(activity_row("warn", current_theme().palette.danger,
                                             "纯净原版校验失败，已回滚", "1 小时前"))
        mid_lay.addWidget(activity, 1)
        self.body.addWidget(middle)

        # 快捷操作
        quick = DuckCard("快捷操作", "按钮变体与设置行")
        quick.add(hrow(
            DuckButton("开始游戏", "primary", icon_name="play"),
            DuckButton("导入整合包", None, icon_name="folder"),
            DuckButton("清理缓存", "danger", icon_name="trash"),
            spacing=10,
        ))
        quick.add(Divider())
        switch = DuckSwitch(True)
        switch.toggled.connect(
            lambda on: DuckToast.show_toast(self.window().frame,
                                            "启动检查已" + ("开启" if on else "关闭"),
                                            "ok" if on else "info")
        )
        quick.add(SettingRow("启动后自动检查更新",
                                        "启动完成后在后台拉取版本信息，不阻塞主界面",
                                        switch))
        self.body.addWidget(quick)
        self.body.addStretch(1)


class InstancesPage(DuckPage):
    title = "实例"
    subtitle = "表格样式、状态标签、标题栏操作区"
    fill = True

    def build(self) -> None:
        search = QLineEdit()
        search.setPlaceholderText("搜索实例…")
        search.setFixedWidth(220)
        search.setClearButtonEnabled(True)
        self.add_action(search)
        self.add_action(DuckButton("新建实例", "primary", icon_name="plus"))

        rows = [
            ("生存 v1.0", "1.21.4", "运行中", "1.2 GB", "ok"),
            ("创造实验", "1.21.4", "已停止", "860 MB", "muted"),
            ("整合包 Aurora", "1.20.6", "更新中", "4.7 GB", "info"),
            ("纯净原版", "1.21.4", "已停止", "512 MB", "muted"),
        ]

        table = QTableWidget(len(rows), 4)
        table.setHorizontalHeaderLabels(["名称", "版本", "状态", "占用"])
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.verticalHeader().setDefaultSectionSize(46)

        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for col in (1, 2, 3):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        for r, (name, version, status, size, kind) in enumerate(rows):
            for col, text in ((0, name), (1, version), (3, size)):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(r, col, item)

            cell = QWidget()
            cell_lay = QHBoxLayout(cell)
            cell_lay.setContentsMargins(10, 0, 10, 0)
            cell_lay.addWidget(Badge(status, kind))
            cell_lay.addStretch(1)
            table.setCellWidget(r, 2, cell)

        self.body.addWidget(table, 1)
        self.body.addWidget(label("共 4 个实例 · 本地磁盘剩余 92.4 GB", "small"))


class SettingsPage(DuckPage):
    title = "设置"
    subtitle = "设置行、开关、下拉与保存反馈"

    def build(self) -> None:
        general = DuckCard("通用")
        auto_update = DuckSwitch(True)
        general.add(SettingRow("启动后检查更新", "联网获取最新版本信息",
                                          auto_update))
        general.add(Divider())
        tray = DuckSwitch(False)
        general.add(SettingRow("关闭时最小化到托盘", "避免误关导致游戏进程中断",
                                          tray))
        general.add(Divider())

        self._names = ["深色", "浅色", "午夜"]
        self._combo = DuckComboBox(self._names)
        self._combo.setMinimumWidth(140)
        self._sync_combo(current_theme())
        self._combo.currentIndexChanged.connect(
            lambda i: self._switch_theme(self._names[i])
        )
        theme_hub().changed.connect(self._sync_combo)
        general.add(SettingRow("界面主题", "切换后立即生效，无需重启", self._combo))
        self.body.addWidget(general)

        storage = DuckCard("存储")
        path_row = QWidget()
        path_lay = QHBoxLayout(path_row)
        path_lay.setContentsMargins(0, 0, 0, 0)
        path_lay.setSpacing(8)
        path_edit = QLineEdit("D:/Games/Minecraft/.minecraft")
        path_lay.addWidget(path_edit, 1)
        browse = DuckButton("浏览", None, icon_name="folder")
        path_lay.addWidget(browse)
        storage.add(SettingRow("游戏目录", "实例与资源文件存放位置", None))
        storage.add(path_row)
        self.body.addWidget(storage)

        hint = DuckCard("关于")
        hint.add(SettingRow("DuckUI v0.2.0",
                                       "纯 PyQt6 · 无第三方 GUI 依赖 · QSS 内联，便于单文件打包",
                                       DuckButton("检查更新", "ghost", icon_name="refresh")))
        self.body.addWidget(hint)

        self.body.addWidget(hrow(
            DuckButton("保存设置", "primary", icon_name="check"),
            DuckButton("恢复默认", "ghost", icon_name="refresh"),
            spacing=10,
        ))
        self.body.addStretch(1)

    def _sync_combo(self, theme: Theme) -> None:
        """从标题栏按钮换肤时，下拉框也要跟着走。"""
        if not hasattr(self, "_combo"):
            return
        name = "浅色" if not theme.palette.is_dark else (
            "午夜" if theme.palette.bg == MIDNIGHT.bg else "深色")
        index = self._names.index(name)
        if self._combo.currentIndex() != index:
            self._combo.blockSignals(True)
            self._combo.setCurrentIndex(index)
            self._combo.blockSignals(False)

    def _switch_theme(self, name: str) -> None:
        palettes = {"深色": DARK, "浅色": LIGHT, "午夜": MIDNIGHT}
        win = self.window()
        if isinstance(win, DuckWindow):
            win.set_theme(current_theme().with_palette(palettes[name]))
            DuckToast.show_toast(win.frame, f"已切换到「{name}」主题", "ok")


# ---------------------------------------------------------------- 入口
def build_demo(win: DuckWindow) -> None:
    win.add_page("overview", OverviewPage(), "总览", icon="grid")
    win.add_page("instances", InstancesPage(), "实例", icon="layers", badge="4")
    win.add_page("settings", SettingsPage(), "设置", icon="settings")

    theme_btn = IconButton("sun", "切换深浅色")
    theme_btn.clicked.connect(lambda: _toggle(win, theme_btn))
    win.titlebar.add_action(theme_btn)


def _toggle(win: DuckWindow, btn: IconButton) -> None:
    going_light = current_theme().palette.is_dark
    win.set_theme(current_theme().with_palette(LIGHT if going_light else DARK))
    btn.set_icon_name("moon" if going_light else "sun")


def _arg(argv: list[str], name: str) -> str | None:
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def _save_shot(win: DuckWindow, path: str) -> None:
    pixmap = win.grab()
    backdrop = QColor("#0B0D10") if current_theme().palette.is_dark else QColor("#D7DBE3")
    canvas = QPixmap(pixmap.size())
    canvas.fill(backdrop)
    painter = QPainter(canvas)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()
    canvas.save(path)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    app = QApplication(argv)

    palette = LIGHT if _arg(argv, "--theme") == "light" else DARK
    theme = apply_theme(app, Theme(palette=palette))

    win = DuckWindow("DuckUI v0.2 · 组件示例", theme=theme)
    win.resize(1200, 790)
    build_demo(win)
    win.show()

    shot = _arg(argv, "--shot")
    if shot:
        page = _arg(argv, "--page")
        if page is not None:
            keys = ["overview", "instances", "settings"]
            win.goto(keys[int(page) % len(keys)], animate=False)
        app.processEvents()
        app.processEvents()
        _save_shot(win, shot)
        print(f"saved: {shot}")
        return 0

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())