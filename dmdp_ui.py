# -*- coding: utf-8 -*-
"""DMDP 的界面层（DuckUI 底盘）。

业务逻辑在 dmdp.py（引擎调用、worker、更新），这里只负责“长什么样”：
窗口、四个页面、任务卡，全部基于 duckui 的组件与令牌，颜色不写死。
"""
from __future__ import annotations

import os
import sys

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractSpinBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QVBoxLayout, QWidget,
)

import duckui
from duckui import (
    DARK, LIGHT, MIDNIGHT, DuckButton, DuckCard, DuckComboBox, DuckPage, DuckSwitch,
    DuckToast, IconButton, SettingRow, Theme, apply_theme, current_theme, icons, label,
    repolish, theme_hub,
)

import dmdp as core


# ───────────────────────────────────────────────────────────── 主题
def theme_for(settings) -> Theme:
    """把设置里的 theme_name 换成 DuckUI Theme。"""
    if hasattr(settings, "theme_obj"):
        return settings.theme_obj()
    return Theme(palette=DARK)


# ───────────────────────────────────────────────────────────── 小工具
def _scroll(inner: QWidget) -> QScrollArea:
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QFrame.Shape.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sc.setWidget(inner)
    return sc


def _page_body() -> tuple[QWidget, QVBoxLayout]:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 6, 0)
    lay.setSpacing(current_theme().gap)
    return w, lay


def _muted(text: str = "", small: bool = True) -> QLabel:
    return label(text, "small" if small else "muted", wrap=True)


class ClickCard(DuckCard):
    """可点击的卡片（用于「最新正式版 / 预览版」）。"""

    clicked = pyqtSignal()

    def __init__(self, title: str, parent=None):
        super().__init__(title, parent=parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class NumberField(QWidget):
    """DuckUI 风格的步进输入：−  12  +（QSpinBox 的原生箭头在 QSS 下会消失）。"""

    valueChanged = pyqtSignal(int)

    def __init__(self, lo: int, hi: int, value: int, suffix: str = "", parent=None):
        super().__init__(parent)
        self._lo, self._hi, self._val = lo, hi, value
        self._suffix = suffix

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._minus = QPushButton("−")
        self._plus = QPushButton("+")
        p0 = current_theme().palette
        btn_qss = (f"QPushButton {{ padding: 0px; font-size: 15px; font-weight: 600;"
                   f" background: {p0.surface_alt}; border: 1px solid {p0.border};"
                   f" border-radius: 8px; color: {p0.text}; }}"
                   f"QPushButton:hover {{ border-color: {p0.accent}; color: {p0.accent}; }}")
        for b in (self._minus, self._plus):
            b.setFixedSize(30, 32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(btn_qss)
        self._minus.clicked.connect(lambda: self._bump(-1))
        self._plus.clicked.connect(lambda: self._bump(+1))

        self._label = QLabel()
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setFixedHeight(32)
        self._label.setMinimumWidth(56)
        p = current_theme().palette
        self._label.setStyleSheet(
            f"background:{p.surface_alt}; border-top:1px solid {p.border};"
            f" border-bottom:1px solid {p.border}; color:{p.text};")
        self._render()

        lay.addWidget(self._minus)
        lay.addWidget(self._label)
        lay.addWidget(self._plus)

    def _render(self):
        self._label.setText(f"{self._val}{self._suffix}")

    def _bump(self, delta: int):
        val = max(self._lo, min(self._hi, self._val + delta))
        if val != self._val:
            self._val = val
            self._render()
            self.valueChanged.emit(val)

    def value(self) -> int:
        return self._val

    def setValue(self, val: int):  # 和 QSpinBox 对齐
        self._val = max(self._lo, min(self._hi, int(val)))
        self._render()


# ───────────────────────────────────────────────────────────── 下载页
class DownloadPage(DuckPage):
    """版本列表 + 详情 + 加载器选择。"""

    request_download = pyqtSignal(str, str, str, str)  # version_id, mc_dir, loader_id, loader_version

    title = "游戏下载"
    subtitle = "原版 / Forge / NeoForge / Fabric / Quilt 一次装好，也支持导入 Modrinth 整合包"
    fill = True

    def __init__(self, settings, parent=None):
        self.settings = settings
        self._versions = []
        self._detail_version = None
        self._loader_worker = None
        self._group_open = {}
        self._group_headers = {}
        self._group_contents = {}
        super().__init__(parent=parent)

    # ---------------------------------------------------------------- 布局
    def build(self) -> None:
        self._btn_refresh = DuckButton("刷新", variant="ghost", icon_name="refresh")
        self._btn_refresh.clicked.connect(self._on_refresh)
        self.add_action(self._btn_refresh)

        self._btn_import = DuckButton("导入整合包", variant="primary", icon_name="plus")
        self._btn_import.setToolTip("支持 Modrinth 整合包（.mrpack），自动装好对应的 Minecraft 与加载器")
        self._btn_import.clicked.connect(self._on_import_modpack)
        self.add_action(self._btn_import)

        body, lay = _page_body()

        self.notice_bar = QLabel("")
        self.notice_bar.setWordWrap(True)
        self.notice_bar.setVisible(False)
        self.notice_bar.setProperty("role", "small")
        lay.addWidget(self.notice_bar)
        theme_hub().changed.connect(self._on_theme_changed)

        # 两张「最新版」卡片
        row = QHBoxLayout()
        row.setSpacing(current_theme().gap)
        self.card_release = ClickCard("最新正式版")
        self.card_release.clicked.connect(lambda: self._open_latest("release"))
        self._fill_hero(self.card_release, "加载中…", "正在获取版本列表")
        row.addWidget(self.card_release, 1)

        self.card_snapshot = ClickCard("最新预览版")
        self.card_snapshot.clicked.connect(lambda: self._open_latest("snapshot"))
        self._fill_hero(self.card_snapshot, "加载中…", "正在获取版本列表")
        row.addWidget(self.card_snapshot, 1)
        lay.addLayout(row)

        # 详情卡
        self.detail_card = DuckCard("安装选项")
        self.detail_card.setVisible(False)
        lay.addWidget(self.detail_card)

        self.detail_labels = {}
        info = QHBoxLayout()
        info.setSpacing(28)
        for key in ("类型", "发布时间", "下载源", "目标路径"):
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(_muted(key))
            val = label("-")
            val.setWordWrap(True)
            col.addWidget(val)
            self.detail_labels[key] = val
            info.addLayout(col, 1)
        holder = QWidget()
        holder.setLayout(info)
        self.detail_card.add(holder)

        loader_row = QWidget()
        ll = QHBoxLayout(loader_row)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(8)
        ll.addWidget(_muted("Mod 加载器", small=False))
        self.loader_combo = DuckComboBox()
        self.loader_combo.addItem("不安装（仅原版）", "")
        for lid, name in core.engine.LOADER_NAMES.items():
            self.loader_combo.addItem(name, lid)
        self.loader_combo.currentIndexChanged.connect(self._on_loader_changed)
        ll.addWidget(self.loader_combo)
        self.loader_ver_combo = DuckComboBox()
        self.loader_ver_combo.addItem("自动（最新版）", "")
        self.loader_ver_combo.setEnabled(False)
        ll.addWidget(self.loader_ver_combo)
        self.loader_hint = _muted("")
        ll.addWidget(self.loader_hint, 1)
        self.detail_card.add(loader_row)

        btn_row = QWidget()
        bl = QHBoxLayout(btn_row)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(10)
        self.download_btn = DuckButton("开始下载", variant="primary", icon_name="download")
        self.download_btn.clicked.connect(self._start_download)
        bl.addWidget(self.download_btn)
        cancel_btn = DuckButton("取消", variant="ghost")
        cancel_btn.clicked.connect(self._hide_detail)
        bl.addWidget(cancel_btn)
        bl.addStretch(1)
        self.detail_card.add(btn_row)

        # 版本分组
        self._groups_host = QWidget()
        self._groups_layout = QVBoxLayout(self._groups_host)
        self._groups_layout.setContentsMargins(0, 0, 0, 0)
        self._groups_layout.setSpacing(10)
        for group_name, group_type in (("正式版", "release"), ("预览版", "snapshot"),
                                        ("远古版", "old"), ("愚人节版", "april")):
            self._groups_layout.addWidget(self._make_group(group_name, group_type))
        self._groups_layout.addStretch(1)
        lay.addWidget(self._groups_host)

        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.addWidget(body)
        wl.addStretch(1)
        self.body.addWidget(_scroll(wrap), 1)

    def _fill_hero(self, card: DuckCard, big: str, sub: str) -> None:
        self._hero_big = getattr(self, "_hero_big", {})
        self._hero_sub = getattr(self, "_hero_sub", {})
        big_lbl = label(big, "stat")
        sub_lbl = _muted(sub)
        card.add(big_lbl)
        card.add(sub_lbl)
        self._hero_big[card] = big_lbl
        self._hero_sub[card] = sub_lbl

    def _set_hero(self, card: DuckCard, big: str, sub: str) -> None:
        self._hero_big[card].setText(big)
        self._hero_sub[card].setText(sub)

    def _make_group(self, name: str, vtype: str) -> QWidget:
        box = DuckCard()
        open_ = vtype == "release"
        self._group_open[vtype] = open_

        head = QPushButton(("▾  " if open_ else "▸  ") + f"{name}  (0)")
        head.setProperty("variant", "ghost")
        head.setCursor(Qt.CursorShape.PointingHandCursor)
        head.setStyleSheet("text-align:left; padding-left:4px; border:none; background:transparent;")
        box.add(head)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        content.setVisible(open_)
        box.add(content)

        def toggle():
            self._group_open[vtype] = not self._group_open[vtype]
            on = self._group_open[vtype]
            content.setVisible(on)
            text = head.text()
            head.setText(("▾  " if on else "▸  ") + text[3:])

        head.clicked.connect(toggle)
        self._group_headers[vtype] = (head, name)
        self._group_contents[vtype] = (content, cl)
        return box

    # ---------------------------------------------------------------- 数据
    def set_versions(self, versions: list):
        self._versions = versions
        latest_release = next((v for v in versions if v.get("type") == "release"), None)
        latest_snapshot = next((v for v in versions if v.get("type") == "snapshot"), None)
        if latest_release:
            self._set_hero(self.card_release, latest_release["id"],
                           latest_release["releaseTime"].strftime("发布于 %Y-%m-%d"))
        if latest_snapshot:
            self._set_hero(self.card_snapshot, latest_snapshot["id"],
                           latest_snapshot["releaseTime"].strftime("发布于 %Y-%m-%d"))

        buckets = {"release": [], "snapshot": [], "old": [], "april": []}
        for v in versions:
            vtype = v.get("type", "release")
            if vtype in ("old_beta", "old_alpha"):
                buckets["old"].append(v)
            elif vtype in buckets:
                buckets[vtype].append(v)
            else:
                buckets["release"].append(v)

        for vtype, (content, cl) in self._group_contents.items():
            while cl.count():
                item = cl.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
            for v in buckets[vtype]:
                cl.addWidget(self._make_row(v))
            head, name = self._group_headers[vtype]
            arrow = "▾  " if self._group_open[vtype] else "▸  "
            head.setText(f"{arrow}{name}  ({len(buckets[vtype])})")

    def _make_row(self, version: dict) -> QWidget:
        row = QWidget()
        row.setFixedHeight(42)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(10)

        badge_kind = {"release": "ok", "snapshot": "info", "old": "muted", "april": "warn"}.get(
            version.get("type", "release"), "muted")
        tag = {"release": "R", "snapshot": "S", "old_beta": "β", "old_alpha": "α",
               "april": "A"}.get(version.get("type", "release"), "?")
        lay.addWidget(duckui.Badge(tag, badge_kind))

        vid = QLabel(version["id"])
        lay.addWidget(vid)
        lay.addWidget(_muted(version["releaseTime"].strftime("%Y-%m-%d")))
        lay.addStretch(1)

        vdir = os.path.join(core.resolve_mc_directory(self.settings), "versions", version["id"])
        downloaded = os.path.isfile(os.path.join(vdir, f"{version['id']}.jar"))
        if downloaded:
            lay.addWidget(duckui.Badge("已下载", "muted"))
            btn = DuckButton("重装", variant="ghost")
        else:
            btn = DuckButton("下载", variant="primary")
        btn.setMinimumHeight(28)
        btn.clicked.connect(lambda: self._show_detail_for(version["id"]))
        lay.addWidget(btn)

        row.mousePressEvent = lambda e, vid=version["id"]: (
            self._show_detail_for(vid) if e.button() == Qt.MouseButton.LeftButton else None)
        return row

    def _open_latest(self, vtype: str):
        for v in self._versions:
            if v.get("type") == vtype:
                self._show_detail_for(v["id"])
                return
        if self._versions:
            self._show_detail_for(self._versions[0]["id"])

    # ---------------------------------------------------------------- 详情
    def _show_detail(self, version_id: str, version_type: str = ""):
        self._show_detail_for(version_id)

    def _show_detail_for(self, version_id: str):
        self._detail_version = version_id
        info = next((v for v in self._versions if v["id"] == version_id), None)
        if info:
            names = {"release": "正式版", "snapshot": "预览版", "old_beta": "远古 Beta",
                     "old_alpha": "远古 Alpha", "april": "愚人节版"}
            self.detail_labels["类型"].setText(names.get(info.get("type"), info.get("type", "-")))
            self.detail_labels["发布时间"].setText(info["releaseTime"].strftime("%Y-%m-%d %H:%M"))
        self.detail_labels["下载源"].setText(
            "BMCLAPI 镜像" if self.settings.download_source == core.SOURCE_BMCLAPI else "Mojang 官方")
        target = os.path.join(core.resolve_mc_directory(self.settings), "versions", version_id)
        self.detail_labels["目标路径"].setText(os.path.join("…", "versions", version_id))
        self.detail_labels["目标路径"].setToolTip(target)
        self.loader_combo.setCurrentIndex(0)
        self.loader_ver_combo.clear()
        self.loader_ver_combo.addItem("自动（最新版）", "")
        self.loader_ver_combo.setEnabled(False)
        self.loader_hint.setText("")
        self.download_btn.setText(f"下载 Minecraft {version_id}")
        self.detail_card.setVisible(True)

    def _hide_detail(self):
        self.detail_card.setVisible(False)
        self._detail_version = None

    # ---------------------------------------------------------------- 加载器
    def _on_loader_changed(self):
        loader_id = self.loader_combo.currentData() or ""
        self.loader_ver_combo.clear()
        self.loader_ver_combo.addItem("自动（最新版）", "")
        self.loader_ver_combo.setEnabled(False)
        if not loader_id or not self._detail_version:
            self.loader_hint.setText("仅安装原版；之后也可以回来单独装加载器")
            return
        name = core.engine.LOADER_NAMES.get(loader_id, loader_id)
        self.loader_hint.setText(f"正在获取 {name} 版本列表…")
        if self._loader_worker is not None and self._loader_worker.isRunning():
            self._loader_worker.terminate()
            self._loader_worker.wait(2000)
        worker = core.LoaderVersionWorker(loader_id, self._detail_version)
        worker.loaded.connect(self._on_loader_versions)
        worker.failed.connect(self._on_loader_versions_failed)
        worker.finished.connect(worker.deleteLater)
        self._loader_worker = worker
        worker.start()

    def _on_loader_versions(self, versions: list):
        if not versions:
            self.loader_hint.setText("该版本没有可用的加载器版本")
            return
        self.loader_ver_combo.setEnabled(True)
        for v in versions:
            self.loader_ver_combo.addItem(v, v)
        self.loader_hint.setText(f"共 {len(versions)} 个版本，默认取最新")

    def _on_loader_versions_failed(self, message: str):
        self.loader_hint.setText(f"获取失败：{str(message)[:60]}")

    def _selected_loader(self):
        loader_id = self.loader_combo.currentData() or ""
        loader_ver = (self.loader_ver_combo.currentData() or "") if loader_id else ""
        return loader_id, loader_ver

    def _start_download(self):
        if self._detail_version:
            loader_id, loader_ver = self._selected_loader()
            self.request_download.emit(self._detail_version,
                                       core.resolve_mc_directory(self.settings),
                                       loader_id, loader_ver)
            self._hide_detail()

    def _on_import_modpack(self):
        win = self.window()
        if hasattr(win, "import_modpack"):
            win.import_modpack()

    def _on_refresh(self):
        win = self.window()
        if hasattr(win, "refresh_versions"):
            win.refresh_versions()

    # ---------------------------------------------------------------- 提示
    def show_notice(self, text: str):
        self.notice_bar.setText(text)
        self.notice_bar.setVisible(bool(text))

    def show_error(self, text: str):
        self._set_hero(self.card_release, "获取失败", "点右上角「刷新」重试")
        self._set_hero(self.card_snapshot, "获取失败", "检查网络 / 下载源")
        self.show_notice("获取版本列表失败：" + str(text).splitlines()[0][:120])

    def show_loading(self):
        self.notice_bar.setVisible(False)
        self._set_hero(self.card_release, "加载中…", "正在获取版本列表")
        self._set_hero(self.card_snapshot, "加载中…", "正在获取版本列表")

    def _on_theme_changed(self, theme):
        p = theme.palette
        self.notice_bar.setStyleSheet(
            f"background:{p.surface_alt}; color:{p.accent};"
            f"border:1px solid {p.border}; border-radius:8px; padding:8px 12px;")


# ───────────────────────────────────────────────────────────── 队列页
class TaskCard(DuckCard):
    def __init__(self, version: str, subtitle: str = "", parent=None):
        super().__init__(version, subtitle, parent=parent)
        self.version = version
        self.status = "queued"

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.add(self.bar)

        info = QWidget()
        lay = QHBoxLayout(info)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.stage_lbl = _muted("")
        self.pct_lbl = _muted("0%")
        self.speed_lbl = _muted("")
        lay.addWidget(self.stage_lbl, 1)
        lay.addWidget(self.speed_lbl)
        lay.addWidget(self.pct_lbl)
        self.add(info)

        self.badge = duckui.Badge("排队中", "muted")
        self.add_header_widget(self.badge)
        self.cancel_btn = DuckButton("取消", variant="ghost")
        self.cancel_btn.setMinimumHeight(26)
        self.add_header_widget(self.cancel_btn)

    def update_state(self, status: str, progress: int, total: int, speed: float,
                     message: str = "", phase: str = "",
                     files_done: int | None = None, files_total: int | None = None):
        self.status = status
        pct = int(progress * 100 / total) if total else 0
        self.bar.setValue(max(0, min(1000, int(pct * 10))))
        self.pct_lbl.setText(f"{pct}%")
        self.speed_lbl.setText(f"{speed:.1f} MB/s" if speed else "")
        kind, text = {
            "queued": ("muted", "排队中"),
            "downloading": ("info", "下载中"),
            "completed": ("ok", "已完成"),
            "cancelled": ("muted", "已取消"),
            "error": ("warn", "失败"),
        }.get(status, ("muted", status))
        self.badge.set_kind(kind)
        self.badge.set_text(text)
        text = phase or message
        if files_total:
            text = f"{text}  {files_done or 0}/{files_total}" if text else f"{files_done or 0}/{files_total}"
        if text:
            self.stage_lbl.setText(text)
        self.cancel_btn.setVisible(status in ("queued", "downloading"))


class QueuePage(DuckPage):
    cancel_requested = pyqtSignal(str)

    title = "下载队列"
    subtitle = "同时运行 2 个任务，其余排队；每个任务都会显示当前阶段与速度"
    fill = True

    def __init__(self, parent=None):
        self._cards: dict[str, TaskCard] = {}
        super().__init__(parent=parent)

    def build(self) -> None:
        self.summary = DuckCard("总览")
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(28)
        self.lbl_tasks = label("0 个任务")
        self.lbl_running = label("0 个运行中")
        self.lbl_done = label("0 个已完成")
        for w in (self.lbl_tasks, self.lbl_running, self.lbl_done):
            lay.addWidget(w)
        lay.addStretch(1)
        self.summary.add(row)
        self.body.addWidget(self.summary)

        host = QWidget()
        self._list = QVBoxLayout(host)
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(current_theme().gap)
        self._list.addStretch(1)
        self.body.addWidget(_scroll(host), 1)

        self.empty = DuckCard("队列是空的")
        self.empty.add(_muted("去「游戏下载」选一个版本，或者导入一个 .mrpack 整合包。"))
        self.empty.setVisible(True)
        self.body.insertWidget(1, self.empty)

    # ------------------------------------------------------------------ API
    def add_task(self, version: str, subtitle: str = ""):
        card = TaskCard(version, subtitle or "等待开始")
        card.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(version))
        self._cards[version] = card
        self._list.insertWidget(max(0, self._list.count() - 1), card)
        self.empty.setVisible(False)
        self.refresh_overall()

    def update_task(self, version: str, status: str, progress: int, total: int,
                    speed: float = 0.0, message: str = "", phase: str = "",
                    files_done: int | None = None, files_total: int | None = None):
        card = self._cards.get(version)
        if card is None:
            return
        card.update_state(status, progress, total, speed, message, phase,
                          files_done, files_total)
        self.refresh_overall()

    def update_stage(self, version: str, name: str, done: int, total: int):
        card = self._cards.get(version)
        if card is None:
            return
        if total:
            card.stage_lbl.setText(f"{name}  {done}/{total}")
        else:
            card.stage_lbl.setText(name)
        if done and total:
            card.bar.setValue(max(0, min(1000, int(done * 1000 / total))))

    def refresh_overall(self):
        total = len(self._cards)
        running = sum(1 for c in self._cards.values() if c.status in ("downloading", "queued"))
        done = sum(1 for c in self._cards.values() if c.status == "completed")
        self.lbl_tasks.setText(f"{total} 个任务")
        self.lbl_running.setText(f"{running} 个运行中")
        self.lbl_done.setText(f"{done} 个已完成")

    def remove_task(self, version: str):
        card = self._cards.pop(version, None)
        if card is not None:
            card.setParent(None)
            card.deleteLater()
        self.empty.setVisible(not self._cards)
        self.refresh_overall()


# ───────────────────────────────────────────────────────────── 设置页
class SettingsPage(DuckPage):
    settings_changed = pyqtSignal()

    title = "设置"
    subtitle = "下载源、并发、游戏目录与自更新；改完立即生效"
    fill = True

    def __init__(self, settings, parent=None):
        self.settings = settings
        super().__init__(parent=parent)

    def build(self) -> None:
        t = current_theme()
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(t.gap)

        # —— 下载源 ——
        c = DuckCard("下载源", "BMCLAPI 同时镜像游戏文件、资源与各类 Mod 加载器")
        self.source_combo = DuckComboBox(["BMCLAPI（国内镜像）", "Mojang 官方源"])
        self.source_combo.setCurrentIndex(
            0 if self.settings.download_source == core.SOURCE_BMCLAPI else 1)
        self.source_combo.currentIndexChanged.connect(self._on_source_changed)
        c.add(SettingRow("下载源", "镜像失效时会自动退回官方源", self.source_combo))
        lay.addWidget(c)

        # —— 下载性能 ——
        c = DuckCard("下载性能")
        self.spin_workers = self._spin(1, 64, self.settings.max_workers, c,
                                       "多线程数", "同时下载的文件数，也是总连接数上限；建议 12-16")
        self.spin_chunk = self._spin(1, 16, self.settings.chunk_size, c,
                                     "单文件分片数", "只剩一个大文件时切成几段同时下（支持续传）")
        self.spin_threshold = self._spin(1, 128, self.settings.chunk_threshold_mb, c,
                                         "分片阈值（MB）", "大于该体积的文件才分片，小文件整包下",
                                         suffix=" MB")
        self.spin_retries = self._spin(0, 10, self.settings.retries, c,
                                       "失败重试次数", "镜像偶发 429/503 时退避重试")
        self.spin_speed = self._spin(0, 9999, self.settings.speed_limit, c,
                                     "速度限制（MB/s）", "0 = 不限制", suffix=" MB/s")
        self.sha1_switch = DuckSwitch(checked=self.settings.verify_sha1)
        self.sha1_switch.toggled.connect(lambda v: self._update_setting("verify_sha1", v))
        c.add(SettingRow("校验文件完整性", "下载完成后比对 SHA1，失败自动重下", self.sha1_switch))
        lay.addWidget(c)

        # —— 游戏目录 ——
        c = DuckCard("游戏目录", ".minecraft 根目录；PCL 默认就把它放在 PCL.exe 旁边")
        self.dir_edit = QLineEdit(self.settings.mc_directory)
        self.dir_edit.setPlaceholderText("留空 = 程序所在目录下的 .minecraft")
        self.dir_edit.editingFinished.connect(
            lambda: self._update_setting("mc_directory", self.dir_edit.text().strip()))
        b_browse = DuckButton("浏览", variant="ghost")
        b_browse.clicked.connect(self._browse_dir)
        b_default = DuckButton("跟随程序目录", variant="ghost")
        b_default.clicked.connect(self._use_default_dir)
        self.find_btn = DuckButton("查找 PCL2", variant="ghost")
        self.find_btn.setToolTip("在程序目录、桌面、下载、我的文档和各盘根目录里找 PCL2 主程序")
        self.find_btn.clicked.connect(self._find_pcl_dir)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        rl.addWidget(self.dir_edit, 1)
        for b in (b_browse, b_default, self.find_btn):
            rl.addWidget(b)
        c.add(SettingRow("游戏目录", "和 PCL 一样，默认与启动器主程序同级", row))

        self.modpack_combo = DuckComboBox(["版本隔离（推荐）", "独立实例目录", "装进当前 .minecraft"])
        self.modpack_combo.setCurrentIndex({"version": 0, "instance": 1, "shared": 2}.get(
            getattr(self.settings, "modpack_mode", "version"), 0))
        self.modpack_combo.currentIndexChanged.connect(
            lambda: self._update_setting(
                "modpack_mode", ["version", "instance", "shared"][self.modpack_combo.currentIndex()]))
        c.add(SettingRow("整合包安装方式",
                         "版本隔离：mods/配置/存档放进 versions\\<整合包>\\，与 PCL 版本隔离一致",
                         self.modpack_combo))

        self.dir_hint = _muted("")
        c.add(self.dir_hint)
        self._refresh_dir_hint()
        lay.addWidget(c)

        # —— PCL2 ——
        c = DuckCard("PCL2", "PCL2 官方 Release 已不再挂 exe，找不到直链时可手动填")
        pcl_btn = DuckButton("下载 PCL2", variant="primary", icon_name="download")
        pcl_btn.clicked.connect(lambda: self._download_pcl())
        c.add(SettingRow("获取 PCL2 主程序", "存到 .minecraft 同目录（与 PCL 默认布局一致）", pcl_btn))
        self.pcl_url_edit = QLineEdit(self.settings.pcl_download_url)
        self.pcl_url_edit.setPlaceholderText("自定义直链（留空 = 自动查找）")
        self.pcl_url_edit.editingFinished.connect(
            lambda: self._update_setting("pcl_download_url", self.pcl_url_edit.text().strip()))
        pcl_dl = DuckButton("用此直链下载", variant="ghost")
        pcl_dl.clicked.connect(lambda: self._download_pcl(self.pcl_url_edit.text().strip()))
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        rl.addWidget(self.pcl_url_edit, 1)
        rl.addWidget(pcl_dl)
        c.add(SettingRow("下载直链", "自动查找失败时，把直链粘进来直接下", row))
        lay.addWidget(c)

        # —— Java ——
        c = DuckCard("Java", "Forge / NeoForge 的安装器必须用 Java 运行")
        self.java_edit = QLineEdit(self.settings.java_path)
        self.java_edit.setPlaceholderText("留空 = 自动检测（Mojang 运行时 / 系统 Java）")
        self.java_edit.editingFinished.connect(
            lambda: self._update_setting("java_path", self.java_edit.text().strip()))
        jb = DuckButton("浏览", variant="ghost")
        jb.clicked.connect(self._browse_java)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        rl.addWidget(self.java_edit, 1)
        rl.addWidget(jb)
        c.add(SettingRow("Java 路径", "留空自动检测", row))
        self.auto_java_switch = DuckSwitch(checked=self.settings.auto_install_java)
        self.auto_java_switch.toggled.connect(
            lambda v: self._update_setting("auto_install_java", v))
        c.add(SettingRow("自动下载 Java 运行库", "检测不到合适 Java 时从 Mojang 下载（约 50 MB）",
                         self.auto_java_switch))
        lay.addWidget(c)

        # —— 外观 ——
        c = DuckCard("外观", "切主题会立即应用到整个窗口")
        self.theme_combo = DuckComboBox(["暗色", "亮色", "午夜"])
        self.theme_combo.setCurrentIndex({"dark": 0, "light": 1, "midnight": 2}.get(
            getattr(self.settings, "theme_name", "dark"), 0))
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        c.add(SettingRow("主题", "暗色 / 亮色 / 午夜", self.theme_combo))
        lay.addWidget(c)

        # —— 自更新 ——
        c = DuckCard("自更新")
        self.auto_update_switch = DuckSwitch(checked=self.settings.auto_check_update)
        self.auto_update_switch.toggled.connect(
            lambda v: self._update_setting("auto_check_update", v))
        c.add(SettingRow("启动时检查更新", "每次启动 DMDP 自动检查新版本", self.auto_update_switch))
        self.channel_combo = DuckComboBox(["稳定版", "测试版"])
        self.channel_combo.setCurrentIndex(0 if self.settings.update_channel == "stable" else 1)
        self.channel_combo.currentIndexChanged.connect(
            lambda: self._update_setting(
                "update_channel", "stable" if self.channel_combo.currentIndex() == 0 else "beta"))
        c.add(SettingRow("更新通道", "稳定版 / 测试版", self.channel_combo))
        check_btn = DuckButton("检查更新", variant="primary", icon_name="refresh")
        check_btn.clicked.connect(self._check_update)
        c.add(SettingRow("当前版本", f"DMDP v{core.APP_VERSION}", check_btn))
        lay.addWidget(c)

        lay.addStretch(1)
        self.body.addWidget(_scroll(host), 1)

    def _spin(self, lo: int, hi: int, val: int, card: DuckCard, title: str, desc: str,
              suffix: str = "") -> NumberField:
        sp = NumberField(lo, hi, val, suffix)
        sp.valueChanged.connect(lambda v, t=title: self._on_spin(t, v))
        card.add(SettingRow(title, desc, sp))
        return sp

    def _spin_qss(self) -> str:
        p = current_theme().palette
        return (f"QSpinBox {{ padding: 5px 8px; }}"
                f"QSpinBox::up-button, QSpinBox::down-button {{"
                f" background: {p.surface}; border-left: 1px solid {p.border};"
                f" width: 20px; border-radius: 0px; }}"
                f"QSpinBox::up-button {{ subcontrol-position: top right;"
                f" border-top-right-radius: {current_theme().radius_sm}px; }}"
                f"QSpinBox::down-button {{ subcontrol-position: bottom right;"
                f" border-bottom-right-radius: {current_theme().radius_sm}px; }}")

    def _on_spin(self, title: str, value: int):
        key = {"多线程数": "max_workers", "单文件分片数": "chunk_size",
               "分片阈值（MB）": "chunk_threshold_mb", "失败重试次数": "retries",
               "速度限制（MB/s）": "speed_limit"}.get(title)
        if key:
            self._update_setting(key, value)

    # ------------------------------------------------------------------ 逻辑
    def _on_source_changed(self):
        source = core.SOURCE_BMCLAPI if self.source_combo.currentIndex() == 0 else core.SOURCE_MOJANG
        self._update_setting("download_source", source)
        core.engine.set_download_source(source)
        self.settings_changed.emit()

    def _update_setting(self, key: str, value):
        setattr(self.settings, key, value)
        self.settings.save()
        if key in ("mc_directory", "java_path"):
            self._refresh_dir_hint()
        self.settings_changed.emit()

    def _refresh_dir_hint(self):
        resolved = core.resolve_mc_directory(self.settings)
        if (self.settings.mc_directory or "").strip():
            self.dir_hint.setText(f"当前实际使用：{resolved}")
        else:
            self.dir_hint.setText(f"跟随程序目录：{resolved}（与 PCL.exe 同级，PCL 能直接识别）")

    def _use_default_dir(self):
        self.dir_edit.setText("")
        self._update_setting("mc_directory", "")

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择 .minecraft 目录",
                                             core.resolve_mc_directory(self.settings))
        if d:
            self.dir_edit.setText(d)
            self._update_setting("mc_directory", d)

    def _browse_java(self):
        f, _ = QFileDialog.getOpenFileName(self, "选择 java 可执行文件")
        if f:
            self.java_edit.setText(f)
            self._update_setting("java_path", f)

    def _find_pcl_dir(self):
        self.find_btn.setEnabled(False)
        self.find_btn.setText("查找中…")
        self.dir_hint.setText("正在搜索 Plain Craft Launcher 2.exe（最多 15 秒）…")
        self._pcl_worker = core.PCLScanWorker(deep=True, parent=self)

        def done(dirs):
            self.find_btn.setEnabled(True)
            self.find_btn.setText("查找 PCL2")
            if dirs:
                pcl_dir = dirs[0]
                target = os.path.join(pcl_dir, ".minecraft")
                self.dir_edit.setText(target)
                self._update_setting("mc_directory", target)
                extra = f"（另有 {len(dirs) - 1} 个）" if len(dirs) > 1 else ""
                self.dir_hint.setText(
                    f"已找到 PCL2：{pcl_dir}{extra}\n游戏目录 → {target}")
            else:
                self.dir_hint.setText(
                    "没找到 PCL2。可以把程序放到 PCL.exe 旁边，或点「浏览」手动选择目录。")

        self._pcl_worker.found.connect(done)
        self._pcl_worker.start()

    def _download_pcl(self, url: str = ""):
        win = self.window()
        if hasattr(win, "download_pcl"):
            win.download_pcl(url)

    def _check_update(self):
        win = self.window()
        if hasattr(win, "check_for_update"):
            win.check_for_update(manual=True)

    def _on_theme_changed(self):
        name = ["dark", "light", "midnight"][self.theme_combo.currentIndex()]
        self.settings.theme_name = name
        self.settings.save()
        win = self.window()
        if hasattr(win, "set_theme"):
            win.set_theme(Theme(palette={"dark": DARK, "light": LIGHT,
                                         "midnight": MIDNIGHT}[name]))
        self.settings_changed.emit()


# ───────────────────────────────────────────────────────────── 关于页
class AboutPage(DuckPage):
    title = "关于"
    subtitle = core.APP_FULL_NAME

    def build(self) -> None:
        c = DuckCard()
        logo = QLabel()
        logo.setPixmap(core.app_icon().pixmap(72, 72))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.add(logo)

        name = QLabel("DMDP")
        name.setProperty("role", "h1")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.add(name)

        ver = label(f"版本 {core.APP_VERSION} · PyQt6 + DuckUI + 自研下载引擎")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.add(ver)

        desc = _muted(
            "仿 PCL 风格的 Minecraft 下载器：原版与 Forge / NeoForge / Fabric / Quilt 一次装好，"
            "游戏文件、资源、加载器元数据走 BMCLAPI 镜像，多文件并发 + 单文件分片，SHA1 校验，"
            "装完 PCL 直接能启动。.minecraft 默认和启动器主程序同级。")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.add(desc)

        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(28)
        for name_txt, text in (("12", "并发连接"), ("BMCLAPI", "镜像加速"), ("SHA1", "完整性校验")):
            col = QVBoxLayout()
            big = label(name_txt, "stat")
            big.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(big)
            sm = _muted(text)
            sm.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(sm)
            lay.addLayout(col)
        lay.addStretch(1)
        c.add(row)
        self.body.addWidget(c)


# ───────────────────────────────────────────────────────────── 报错兜底
class ErrorDialog(QWidget):
    """未捕获异常兜底：仿 PCL2 的红色报错窗，带「复制」「上报」「重启」「关闭」。"""

    def __init__(self, summary: str, detail: str, parent=None):
        super().__init__(parent, Qt.WindowType.Dialog)
        t = current_theme()
        p = t.palette
        self.setWindowTitle("DMDP 出错了")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumSize(760, 460)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 红色标题条（PCL2 高危配色）
        head = QFrame()
        head.setFixedHeight(52)
        head.setStyleSheet(f"background:{p.danger}; border-top-left-radius:{t.radius}px;"
                           f" border-top-right-radius:{t.radius}px;")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(18, 0, 10, 0)
        hl.setSpacing(10)
        title = QLabel("出错了")
        title.setStyleSheet("color:#FFFFFF; font-size:16px; font-weight:700;")
        hl.addWidget(title)
        hl.addStretch(1)
        close = QPushButton("✕")
        close.setFixedSize(30, 30)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet("QPushButton{background:transparent;border:none;color:#FFF;"
                            "font-size:14px;padding:0;}"
                            "QPushButton:hover{background:rgba(0,0,0,0.22);border-radius:6px;}")
        close.clicked.connect(self.close)
        hl.addWidget(close)
        root.addWidget(head)

        body = QVBoxLayout()
        body.setContentsMargins(20, 16, 20, 16)
        body.setSpacing(10)
        body.addWidget(label(summary, "h2", wrap=True))
        body.addWidget(_muted("复制下面的详细信息发到 issue，一般能直接定位问题。"
                              "如果不影响使用，也可以先关掉继续玩。"))

        self.detail = QPlainTextEdit(detail)
        self.detail.setReadOnly(True)
        self.detail.setStyleSheet(
            f"QPlainTextEdit{{background:{p.surface_alt}; border:1px solid {p.border};"
            f" border-radius:{t.radius_sm}px; padding:8px; font-family:Consolas,monospace;"
            f" font-size:12px; color:{p.text_muted};}}")
        body.addWidget(self.detail, 1)

        row = QHBoxLayout()
        row.setSpacing(10)
        copy_btn = DuckButton("复制详细信息", variant="primary", icon_name="check")
        copy_btn.clicked.connect(self._copy)
        self._copy_btn = copy_btn
        report_btn = DuckButton("上报问题", variant="ghost")
        report_btn.clicked.connect(self._report)
        restart_btn = DuckButton("重启 DMDP", variant="ghost", icon_name="refresh")
        restart_btn.clicked.connect(self._restart)
        close_btn = DuckButton("关闭", variant="ghost")
        close_btn.clicked.connect(self.close)
        for b in (copy_btn, report_btn, restart_btn, close_btn):
            row.addWidget(b)
        row.addStretch(1)
        body.addLayout(row)
        root.addLayout(body, 1)

        self.setStyleSheet(f"ErrorDialog{{background:{p.bg}; border:1px solid {p.border};"
                           f" border-radius:{t.radius}px;}}")
        self._detail_text = detail

    def _copy(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(self._detail_text)
        self._copy_btn.setText("已复制")

    def _report(self):
        import webbrowser
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(self._detail_text)
        self._copy_btn.setText("已复制")
        webbrowser.open("https://github.com/AoLanXiang/DMDP/issues/new")

    def _restart(self):
        import subprocess
        import sys
        try:
            subprocess.Popen([sys.executable] + ([] if getattr(sys, "frozen", False) else sys.argv))
        except Exception:
            pass
        from PyQt6.QtWidgets import QApplication
        QApplication.quit()


_SHOWING = {"on": False}


def show_error_dialog(exc_text: str, summary: str = "") -> None:
    """弹兜底窗；同一个错误不叠加，offscr/无 GUI 时只打印。"""
    print(exc_text, file=sys.stderr)
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None or _SHOWING["on"]:
        return
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return
    _SHOWING["on"] = True
    try:
        dlg = ErrorDialog(summary or "DMDP 遇到未处理的异常", exc_text)
        dlg.show()
    except Exception:
        pass
    finally:
        _SHOWING["on"] = False


def install_error_handlers(app) -> None:
    """接管 sys.excepthook / threading / Qt 事件循环里的异常。"""
    import threading
    import traceback

    def _hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        show_error_dialog(f"版本 {core.APP_VERSION}\n\n{text}", f"{exc_type.__name__}: {exc}")

    sys.excepthook = _hook

    def _thread_hook(args):
        text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        show_error_dialog(f"[线程 {args.thread.name if args.thread else '-'}]\n\n{text}",
                          f"{args.exc_type.__name__}: {args.exc_value}")

    threading.excepthook = _thread_hook
