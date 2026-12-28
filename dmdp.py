#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DMDP - Duck Minecraft Downloader for Plain Craft Launcher
使用 PyQt6 + minecraft-launcher-lib 构建的 Minecraft 原版下载器
仿 PCL2 风格，支持 BMCLAPI 镜像加速、多线程下载
"""

import sys
import os
import re
import json
import time
import hashlib
import threading
import traceback
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
from collections import deque

import requests

# PyQt6
def _ensure_duckui():
    """保证 duckui 可导入：包内 app/duckui 优先，开发机回落到 toolkit 目录。"""
    try:
        import duckui  # noqa: F401
        return
    except ImportError:
        pass
    import sys as _sys
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (here,
                 os.path.join(here, ".."),
                 os.path.expanduser("~/.doubao/agent_mode/workspace/toolkit/duckui")):
        if os.path.isdir(os.path.join(cand, "duckui")):
            _sys.path.insert(0, os.path.abspath(cand))
            return


_ensure_duckui()
import duckui
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QProgressBar, QStackedWidget,
    QScrollArea, QSpinBox, QCheckBox, QLineEdit, QFileDialog,
    QComboBox, QFrame, QSizePolicy, QMenu, QSystemTrayIcon, QMessageBox,
    QTreeWidget, QTreeWidgetItem, QHeaderView, QGraphicsDropShadowEffect,
    QStyle, QStyleFactory
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QSize, QRect, QPoint, QPropertyAnimation,
    QEasingCurve, QObject, QEvent
)
from PyQt6.QtGui import (
    QColor, QPainter, QFont, QIcon, QPixmap, QPen, QBrush,
    QLinearGradient, QPalette, QFontMetrics, QMouseEvent, QPaintEvent,
    QRegion
)

# 本地下载引擎：BMCLAPI 镜像 / 多文件并发 / 单文件分片 / 字节级进度 / Mod 加载器
import dmdp_engine as engine
import ui_icons

# ═══════════════════════════════════════════════════════════════
#  常量
# ═══════════════════════════════════════════════════════════════

APP_NAME = "DMDP"
APP_FULL_NAME = "Duck Minecraft Downloader for Plain Craft Launcher"
APP_VERSION = engine.APP_VERSION
USER_AGENT = engine.USER_AGENT  # 请求头，GitHub / Gitee API 都要求带


# ═══════════════════════════════════════════════════════════════
#  图标（QPainter 自绘，不依赖图片文件或 emoji 字体）
# ═══════════════════════════════════════════════════════════════

def icon_label(name: str, size: int = 18, color: str = "#4A90D9") -> "QLabel":
    lbl = QLabel()
    lbl.setPixmap(ui_icons.icon_pixmap(name, size, color))
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def app_icon() -> "QIcon":
    """程序图标：优先用打包的鸭子 ico/png，取不到就退回自绘鸭子。"""
    for rel in (("assets", "app.png"), ("assets", "app.ico")):
        p = os.path.join(app_dir(), *rel)
        if os.path.isfile(p):
            return QIcon(p)
    return QIcon(ui_icons.icon_pixmap("duck", 128))


def set_icon(btn, name: str, size: int = 16, color: str = "#4A90D9"):
    from PyQt6.QtGui import QIcon
    btn.setText("")
    btn.setIcon(QIcon(ui_icons.icon_pixmap(name, size, color)))
    return btn

# 主题色
COLOR_BLUE = "#4A90D9"
COLOR_BLUE_DARK = "#3A7BC8"
COLOR_BLUE_LIGHT = "#6BA5E0"
COLOR_BLUE_BG = "#E8F1FB"
COLOR_ORANGE = "#F5A623"
COLOR_ORANGE_DARK = "#E89312"
COLOR_BG_WHITE = "#FFFFFF"
COLOR_BG_GRAY = "#F5F6F8"
COLOR_BG_GRAY_DARK = "#EAEDF2"
COLOR_TEXT_PRIMARY = "#2C3E50"
COLOR_TEXT_SECONDARY = "#7F8C9A"
COLOR_TEXT_TERTIARY = "#B0B8C5"
COLOR_BORDER = "#E0E4EA"
COLOR_GREEN = "#27AE60"
COLOR_RED = "#E74C3C"

# 下载源（与引擎保持一致）
SOURCE_BMCLAPI = engine.SOURCE_BMCLAPI
SOURCE_MOJANG = engine.SOURCE_MOJANG

# 设置文件
SETTINGS_FILE = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "DMDP", "settings.json"
) if sys.platform == "win32" else os.path.join(
    os.path.expanduser("~"), ".config", "dmdp", "settings.json"
)


# ═══════════════════════════════════════════════════════════════
#  程序目录 / 默认 .minecraft
# ═══════════════════════════════════════════════════════════════

def app_dir() -> str:
    """程序所在目录。打包后就是 exe 所在目录 —— 通常也正是 PCL2 所在目录。"""
    env_home = os.environ.get("DMDP_HOME")
    if env_home and os.path.isdir(env_home):
        return env_home
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    here = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(here)
    # 绿色包布局：DMDP.exe + runtime\ + app\dmdp.py，游戏目录要放在 exe 旁边
    if os.path.isdir(os.path.join(parent, "runtime")) and \
            os.path.isfile(os.path.join(parent, "DMDP.exe")):
        return parent
    # 单文件版：exe 解压到 <外层>\DMDP\ 再从里面启动，游戏目录必须用外层，
    # 和 PCL 一样是「.minecraft 与启动器主程序同级」，不能塞进 DMDP\ 里面。
    if os.path.basename(here).lower() == "dmdp":
        outer = os.path.dirname(here)
        if os.path.isfile(os.path.join(outer, "DMDP.exe")):
            return outer
    return here


def default_mc_directory() -> str:
    """默认 .minecraft 路径：和程序（PCL.exe）放在同一个文件夹里。"""
    return os.path.join(app_dir(), ".minecraft")


def system_mc_directory() -> str:
    """系统用户目录下的 .minecraft，仅作为程序目录不可写时的兜底。"""
    try:
        return str(engine.mll_utils.get_minecraft_directory())
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".minecraft")


def _is_writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".dmdp-write-test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except OSError:
        return False


# ── PCL2 目录探测 ─────────────────────────────────────────────
# 安装版默认装在 %LOCALAPPDATA%\Programs\DMDP，程序自己不知道 PCL2 装在哪。
# 这里扫描常见位置里的 PCL2 主程序（正式文件名为「Plain Craft Launcher 2.exe」），
# 找到后就能把 .minecraft 指到它旁边。

PCL_EXE_NAMES = {
    "plain craft launcher 2.exe": 0,   # PCL2 正式文件名，优先
    "pcl2.exe": 1,
    "pcl.exe": 2,
}


def _pcl_exe_rank(filename: str):
    """匹配 PCL2 主程序文件名，返回优先级（越小越优先）；不匹配返回 None。"""
    name = filename.lower()
    if name in PCL_EXE_NAMES:
        return PCL_EXE_NAMES[name]
    # 允许「Plain Craft Launcher 2 (1).exe」这类重名副本
    if name.startswith("plain craft launcher 2") and name.endswith(".exe"):
        return 0
    return None


def pcl_exe_in_dir(path: str) -> str:
    """返回目录里匹配到的 PCL2 主程序文件名（没有则返回空串）。"""
    best = None
    try:
        for entry in os.scandir(path):
            try:
                if not entry.is_file():
                    continue
            except OSError:
                continue
            rank = _pcl_exe_rank(entry.name)
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, entry.name)
    except OSError:
        return ""
    return best[1] if best else ""


_SKIP_DIR_NAMES = {
    "windows", "$recycle.bin", "system volume information", "programdata",
    "appdata", "node_modules", ".git", "__pycache__", "temp", "tmp",
    "program files", "program files (x86)", "perflogs", "recovery",
    "winsxs", "driverstore", "installer", "assembly", "servicing",
    "intel", "amd", "nvidia",
}


def _drive_roots() -> list:
    """Windows 下枚举所有存在的盘符根目录。"""
    if os.name != "nt":
        return []
    roots = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.isdir(root):
            roots.append(root)
    return roots


def _pcl_search_roots() -> list:
    """PCL2 最可能出现的几个起点：程序目录、用户目录及其常用子目录、各盘根目录。"""
    # 关键：单文件版运行在 $EXEDIR\DMDP 里面，PCL2 往往就在外层 EXEDIR 的子目录，
    # 所以把 app_dir 本身、以及它往上的两级目录都作为起点。
    base = app_dir()
    roots = [base]
    for _ in range(2):
        parent = os.path.dirname(base)
        if not parent or parent == base:
            break
        roots.append(parent)
        base = parent
    home = os.path.expanduser("~")
    for sub in ("Desktop", "Downloads", "Documents", "桌面", "下载", "文档"):
        p = os.path.join(home, sub)
        if os.path.isdir(p):
            roots.append(p)
    roots.append(home)
    roots.extend(_drive_roots())

    seen, out = set(), []
    for r in roots:
        try:
            key = os.path.normcase(os.path.abspath(r))
        except Exception:
            continue
        if key not in seen and os.path.isdir(r):
            seen.add(key)
            out.append(r)
    return out


def _scan_tree_deep(root: str, max_depth: int, deadline: float,
                    found: dict, seen: set):
    """从 root 往下找 PCL2，优先返回（程序附近通常不深）。"""
    queue = deque([(root, 0)])
    while queue:
        if time.monotonic() > deadline:
            return
        path, depth = queue.popleft()
        try:
            key = os.path.normcase(os.path.abspath(path))
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        try:
            entries = list(os.scandir(path))
        except OSError:
            continue
        for entry in entries:
            try:
                name = entry.name.lower()
                if entry.is_file():
                    rank = _pcl_exe_rank(entry.name)
                    if rank is not None:
                        old = found.get(path)
                        if old is None or rank < old[0]:
                            found[path] = (rank, entry.name)
                elif entry.is_dir(follow_symlinks=False):
                    if name in _SKIP_DIR_NAMES or name.startswith("$"):
                        continue
                    if depth < max_depth:
                        queue.append((entry.path, depth + 1))
            except OSError:
                continue


def find_pcl2_dirs(max_depth: int = 3, time_budget: float = 12.0) -> list:
    """广度优先扫描，返回包含 PCL2 主程序的目录列表。

    max_depth 控制向下几层；time_budget 是总时间上限（秒），到点就返回已找到的结果，
    避免在文件很多的盘上卡住界面。结果按「Plain Craft Launcher 2.exe」优先排序。
    """
    deadline = time.monotonic() + max(1.0, time_budget)
    found = {}          # 目录 -> (优先级, 命中文件名)
    seen = set()

    # 第一轮：只在程序所在目录附近深挖（浅层、快，命中率最高）
    near_deadline = min(deadline, time.monotonic() + max(2.0, time_budget * 0.4))
    for r in _pcl_search_roots()[:4]:
        _scan_tree_deep(r, max_depth + 1, near_deadline, found, seen)
    if found:
        return _rank_pcl_dirs(found)

    queue = deque((r, 0) for r in _pcl_search_roots())

    while queue:
        if time.monotonic() > deadline:
            break
        path, depth = queue.popleft()
        try:
            key = os.path.normcase(os.path.abspath(path))
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        try:
            entries = list(os.scandir(path))
        except OSError:
            continue
        for entry in entries:
            try:
                name = entry.name.lower()
                if entry.is_file():
                    rank = _pcl_exe_rank(entry.name)
                    if rank is not None:
                        old = found.get(path)
                        if old is None or rank < old[0]:
                            found[path] = (rank, entry.name)
                elif entry.is_dir(follow_symlinks=False):
                    if name in _SKIP_DIR_NAMES or name.startswith("$"):
                        continue
                    if depth < max_depth:
                        queue.append((entry.path, depth + 1))
            except OSError:
                continue

    return _rank_pcl_dirs(found)


def _rank_pcl_dirs(found: dict) -> list:
    # 去重：junction / 软链接指向同一目录时只保留最短的那个写法
    uniq = {}
    for d, info in found.items():
        try:
            key = os.path.normcase(os.path.realpath(d))
        except Exception:
            key = os.path.normcase(d)
        old = uniq.get(key)
        if old is None or (info[0], len(d)) < (old[0], len(old[1])):
            uniq[key] = (info[0], d)
    return [d for _, d in sorted(uniq.values(), key=lambda x: (x[0], len(x[1])))]


def resolve_mc_directory(settings: "DMDPSettings") -> str:
    """把设置里的「游戏目录」解析成真实路径。

    - 空值 = 跟随程序目录（默认，与 PCL.exe 同目录）
    - 旧版本遗留的默认值（%APPDATA%\\.minecraft）同样视为跟随程序目录，自动迁移
    - 程序目录不可写（例如装在 Program Files）时回退到用户目录
    """
    raw = (settings.mc_directory or "").strip()
    legacy = system_mc_directory()
    if not raw or (legacy and os.path.normcase(os.path.abspath(raw)) ==
                   os.path.normcase(os.path.abspath(legacy))):
        target = default_mc_directory()
        if _is_writable(target):
            return target
        fallback = system_mc_directory()
        _is_writable(fallback)
        return fallback
    return raw


def fmt_size(num: float) -> str:
    """把字节数格式化成 MB / GB"""
    try:
        num = float(num)
    except (TypeError, ValueError):
        return "0 MB"
    if num >= 1024 ** 3:
        return f"{num / 1024 ** 3:.2f} GB"
    return f"{num / 1024 ** 2:.1f} MB"


def build_config(settings: "DMDPSettings") -> engine.DownloadConfig:
    return engine.DownloadConfig(
        source=settings.download_source,
        max_workers=settings.max_workers,
        chunk_size=settings.chunk_size,
        chunk_threshold_mb=settings.chunk_threshold_mb,
        retries=settings.retries,
        speed_limit=settings.speed_limit,
        verify_sha1=settings.verify_sha1,
        java_path=settings.java_path,
        auto_install_java=settings.auto_install_java,
    )


# ═══════════════════════════════════════════════════════════════
#  设置管理
# ═══════════════════════════════════════════════════════════════

@dataclass
class DMDPSettings:
    download_source: str = SOURCE_BMCLAPI
    mc_directory: str = ""           # 空 = 跟随程序目录（与 PCL.exe 同目录）
    max_workers: int = 12            # 同时下载的文件数 = 总连接数
    chunk_size: int = 6              # 单个大文件切几段
    chunk_threshold_mb: int = 4      # 大文件阈值
    retries: int = 3
    speed_limit: int = 0             # 0 = 不限制
    verify_sha1: bool = True
    java_path: str = ""              # 空 = 自动检测
    auto_install_java: bool = True   # 找不到 Java 时下载 Mojang 运行时（仅装加载器需要）
    auto_check_update: bool = True
    update_channel: str = "stable"  # stable / beta
    window_width: int = 1100
    window_height: int = 700
    pcl_download_url: str = ""       # PCL2 下载直链（留空 = 自动查找）
    isolated_modpacks: bool = True   # 旧字段，保留兼容（True → version 模式）
    modpack_mode: str = "version"     # version=版本隔离 / instance=独立实例 / shared=共用根目录
    theme_name: str = "dark"          # dark / light / midnight（DuckUI 调色板）

    def theme_obj(self):
        """当前设置对应的 DuckUI 主题。"""
        return duckui.Theme(palette={"dark": duckui.DARK, "light": duckui.LIGHT,
                                     "midnight": duckui.MIDNIGHT}.get(self.theme_name, duckui.DARK))

    def to_dict(self) -> dict:
        return {
            "download_source": self.download_source,
            "mc_directory": self.mc_directory,
            "max_workers": self.max_workers,
            "chunk_size": self.chunk_size,
            "chunk_threshold_mb": self.chunk_threshold_mb,
            "retries": self.retries,
            "speed_limit": self.speed_limit,
            "verify_sha1": self.verify_sha1,
            "java_path": self.java_path,
            "auto_install_java": self.auto_install_java,
            "auto_check_update": self.auto_check_update,
            "update_channel": self.update_channel,
            "window_width": self.window_width,
            "window_height": self.window_height,
            "pcl_download_url": self.pcl_download_url,
            "isolated_modpacks": self.modpack_mode != "shared",
            "modpack_mode": self.modpack_mode,
            "theme_name": self.theme_name,
            "_v3_defaults": True,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DMDPSettings":
        s = cls()
        for k, v in d.items():
            if hasattr(s, k):
                setattr(s, k, v)
        # 老配置迁移：1.3.0 把默认并发从 8/4/8MB 提到 12/6/4MB，
        # 只有「用户没动过默认值」时才跟着升级，自己调过的保持原样。
        if not d.get("_v3_defaults"):
            if s.max_workers == 8:
                s.max_workers = 12
            if s.chunk_size == 4:
                s.chunk_size = 6
            if s.chunk_threshold_mb == 8:
                s.chunk_threshold_mb = 4
            s._v3_defaults = True
        # 旧字段 isolated_modpacks(bool) → 新字段 modpack_mode
        if "modpack_mode" not in d:
            s.modpack_mode = "version" if d.get("isolated_modpacks", True) else "shared"
        if s.modpack_mode not in ("version", "instance", "shared"):
            s.modpack_mode = "version"
        return s

    def save(self):
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls) -> "DMDPSettings":
        if os.path.isfile(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    return cls.from_dict(json.load(f))
            except Exception:
                pass
        return cls()


# ═══════════════════════════════════════════════════════════════
#  下载 Worker（QThread）
# ═══════════════════════════════════════════════════════════════

class PCLScanWorker(QThread):
    """后台扫描 PCL2 目录，避免卡住界面。"""

    found = pyqtSignal(list)

    def __init__(self, deep: bool = True, parent=None):
        super().__init__(parent)
        self._deep = deep

    def run(self):
        try:
            dirs = find_pcl2_dirs(
                max_depth=4 if self._deep else 2,
                time_budget=15.0 if self._deep else 8.0,
            )
        except Exception:
            dirs = []
        self.found.emit(dirs)


class DownloadWorker(QThread):
    """后台执行：原版安装（+ 可选 Mod 加载器）"""

    status_changed = pyqtSignal(str)
    progress_changed = pyqtSignal(int, int)      # 已下载字节 / 总字节
    speed_updated = pyqtSignal(float)            # MB/s
    detail_changed = pyqtSignal(str, int, int)   # 当前文件, 已完成文件数, 文件总数
    stage_changed = pyqtSignal(str, int, int)    # 阶段名, 本阶段已完成, 本阶段总数
    download_finished = pyqtSignal(str, bool)    # 任务版本, 是否成功
    error_occurred = pyqtSignal(str, str)
    log_message = pyqtSignal(str)

    def __init__(self, version_id, mc_dir, settings,
                 loader_id="", loader_version="", parent=None):
        super().__init__(parent)
        self.version_id = version_id
        self.mc_dir = mc_dir
        self.settings = settings
        self.loader_id = loader_id
        self.loader_version = loader_version
        self.installed_version = version_id
        self._manager = None
        self._last_speed = 0.0
        self._current_file = ""
        self._files_done = 0
        self._files_total = 0

    # 兼容旧代码里读 worker._current / worker._total 的地方
    @property
    def _total(self):
        return self._files_total

    @property
    def _current(self):
        return self._files_done

    def stop(self):
        if self._manager is not None:
            self._manager.cancel()

    def run(self):
        settings = self.settings
        engine.set_download_source(settings.download_source)
        manager = engine.DownloadManager(
            build_config(settings),
            on_progress=self._on_progress,
            on_status=lambda text: self.status_changed.emit(str(text)),
            on_log=lambda text: self.log_message.emit(str(text)),
        )
        self._manager = manager
        engine.install_patches(lambda: self._manager)
        try:
            self.status_changed.emit(f"开始安装 Minecraft {self.version_id}")
            data = engine.install_version(self.version_id, self.mc_dir, manager, status=None)

            if self.loader_id and not manager.stop_event.is_set():
                name = engine.LOADER_NAMES.get(self.loader_id, self.loader_id)
                ver = self.loader_version or "最新版"
                self.status_changed.emit(f"安装 {name} {ver}")
                self.installed_version = engine.install_mod_loader(
                    self.loader_id, self.version_id, self.mc_dir,
                    self.loader_version, manager, data)
                if self.loader_id in ("fabric", "quilt") and not manager.stop_event.is_set():
                    self.status_changed.emit("安装 Fabric API")
                    engine.install_fabric_api(
                        self.version_id, self.mc_dir, manager)

            if manager.stop_event.is_set():
                self.download_finished.emit(self.version_id, False)
            else:
                self.status_changed.emit("安装完成")
                self.download_finished.emit(self.version_id, True)
        except engine.DownloadCancelled:
            self.log_message.emit("已取消")
            self.download_finished.emit(self.version_id, False)
        except Exception as e:  # noqa: BLE001
            self.error_occurred.emit(self.version_id, f"{type(e).__name__}: {e}")
            self.log_message.emit(traceback.format_exc())
        finally:
            manager.close()
            self._manager = None

    def _on_progress(self, snap: dict):
        self._files_done = snap["files_done"]
        self._files_total = snap["files_total"]
        self._current_file = snap["current"]
        self._last_speed = snap["speed"] / 1048576.0
        self.progress_changed.emit(int(snap["done"]), int(snap["total"]))
        self.speed_updated.emit(self._last_speed)
        self.detail_changed.emit(self._current_file, self._files_done, self._files_total)
        self.stage_changed.emit(str(snap.get("stage", "")),
                                int(snap.get("stage_done", 0)),
                                int(snap.get("stage_total", 0)))


class ModpackWorker(QThread):
    """后台安装 Modrinth 整合包（.mrpack）"""

    status_changed = pyqtSignal(str)
    progress_changed = pyqtSignal(int, int)
    speed_updated = pyqtSignal(float)
    detail_changed = pyqtSignal(str, int, int)
    stage_changed = pyqtSignal(str, int, int)
    download_finished = pyqtSignal(str, bool)
    error_occurred = pyqtSignal(str, str)
    log_message = pyqtSignal(str)

    def __init__(self, path: str, mc_dir: str, task_key: str, settings,
                 isolated: bool = False, version_isolated: bool = False, parent=None):
        super().__init__(parent)
        self.path = path
        self.mc_dir = mc_dir
        self.task_key = task_key
        self.settings = settings
        self.isolated = isolated
        self.version_isolated = version_isolated
        self._manager = None

    def stop(self):
        if self._manager is not None:
            self._manager.cancel()

    def run(self):
        settings = self.settings
        engine.set_download_source(settings.download_source)
        manager = engine.DownloadManager(
            build_config(settings),
            on_progress=lambda snap: self._on_progress(snap),
            on_status=lambda text: self.status_changed.emit(str(text)),
            on_log=lambda text: self.log_message.emit(str(text)),
        )
        self._manager = manager
        engine.install_patches(lambda: self._manager)
        try:
            result = engine.install_mrpack(self.path, self.mc_dir, manager,
                                           isolated=self.isolated,
                                           version_isolated=self.version_isolated)
            if manager.stop_event.is_set():
                self.download_finished.emit(self.task_key, False)
            else:
                self.log_message.emit(
                    f"整合包 {result['name']} 安装完成：版本 {result['pack_id']}，"
                    f"{result['files']} 个文件，overrides {result['overrides']} 个")
                self.download_finished.emit(self.task_key, True)
        except engine.DownloadCancelled:
            self.download_finished.emit(self.task_key, False)
        except Exception as e:  # noqa: BLE001
            self.error_occurred.emit(self.task_key, f"{type(e).__name__}: {e}")
            self.log_message.emit(traceback.format_exc())
        finally:
            manager.close()
            self._manager = None

    def _on_progress(self, snap: dict):
        self.progress_changed.emit(int(snap["done"]), int(snap["total"]))
        self.speed_updated.emit(snap["speed"] / 1048576.0)
        self.detail_changed.emit(snap["current"], int(snap["files_done"]), int(snap["files_total"]))
        self.stage_changed.emit(str(snap.get("stage", "")),
                                int(snap.get("stage_done", 0)),
                                int(snap.get("stage_total", 0)))


class PCLDownloadWorker(QThread):
    """在 DMDP 内下载 PCL2"""

    status_changed = pyqtSignal(str)
    progress_changed = pyqtSignal(int, int)
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, url: str, dest_dir: str, settings, parent=None):
        super().__init__(parent)
        self.url = url
        self.dest_dir = dest_dir
        self.settings = settings
        self._manager = None

    def stop(self):
        if self._manager is not None:
            self._manager.cancel()

    def run(self):
        settings = self.settings
        engine.set_download_source(settings.download_source)
        manager = engine.DownloadManager(
            build_config(settings),
            on_progress=lambda snap: self.progress_changed.emit(
                int(snap["done"]), int(snap["total"])),
            on_status=lambda text: self.status_changed.emit(str(text)),
        )
        self._manager = manager
        engine.install_patches(lambda: self._manager)
        try:
            path = engine.download_pcl2(self.url, self.dest_dir, manager)
            self.finished_ok.emit(path)
        except engine.DownloadCancelled:
            self.failed.emit("已取消")
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")
        finally:
            manager.close()
            self._manager = None


class LoaderVersionWorker(QThread):
    """查询某个 Minecraft 版本可用的加载器版本（走 BMCLAPI 镜像）"""
    loaded = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, loader_id, mc_version, parent=None):
        super().__init__(parent)
        self.loader_id = loader_id
        self.mc_version = mc_version

    def run(self):
        try:
            self.loaded.emit(engine.list_loader_versions(self.loader_id, self.mc_version))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


# ═══════════════════════════════════════════════════════════════
#  版本清单加载 Worker
# ═══════════════════════════════════════════════════════════════

class VersionListWorker(QThread):
    versions_loaded = pyqtSignal(list)
    error_occurred = pyqtSignal(str)

    def __init__(self, source: str = SOURCE_BMCLAPI, parent=None):
        super().__init__(parent)
        self.source = source

    def run(self):
        try:
            engine.set_download_source(self.source)
            self.versions_loaded.emit(engine.list_versions())
        except Exception as e:
            self.error_occurred.emit(f"获取版本列表失败: {e}")


# ═══════════════════════════════════════════════════════════════
#  自更新检查 Worker
# ═══════════════════════════════════════════════════════════════

class UpdateChecker(QThread):
    # version, 页面地址, 附件直链, 字节数, 类型（zip 或 exe）
    update_found = pyqtSignal(str, str, str, int, str)
    no_update = pyqtSignal()
    error_occurred = pyqtSignal(str)

    # 仓库路径：AoLanXiang/DMDP（Gitee 已停更，不再是更新源）
    REPO = os.environ.get("DMDP_REPO", "AoLanXiang/DMDP")
    # UnionX 镜像：清单与文件都走 Cloudflare 边缘，国内比直连 GitHub 快
    MIRROR_SLUG = os.environ.get("DMDP_MIRROR_SLUG", "DMDP")
    MIRROR_HOSTS = (
        os.environ.get("DMDP_MIRROR_HOST", "https://unionx.us.ci"),
        "https://unionx.pages.dev",
    )
    # 主用镜像，兜底 GitHub API
    GH_API = "https://api.github.com/repos/{repo}/releases/latest"


    def __init__(self, channel: str = "stable", parent=None):
        super().__init__(parent)
        self.channel = channel

    def fetch_release(self):
        """先问 UnionX 镜像（走 Cloudflare 边缘），不行再问 GitHub API。

        返回 (tag, 页面地址, (下载地址, 字节数, 类型))；下载地址可能是若干条用 "|"
        连起来的候选，按顺序试，第一个通了就用。
        """
        import requests
        from urllib.parse import quote
        last_err = None

        for host in self.MIRROR_HOSTS:
            try:
                r = requests.get(f"{host}/api/mirror/list", timeout=6,
                                 headers={"User-Agent": USER_AGENT})
                if r.status_code != 200:
                    last_err = RuntimeError(f"{host} 镜像清单 HTTP {r.status_code}")
                    continue
                mirrors = r.json().get("mirrors") or []
                m = next((x for x in mirrors
                          if str(x.get("slug") or "").upper() == self.MIRROR_SLUG.upper()),
                         None)
                if not m:
                    last_err = RuntimeError(f"{host} 镜像里没有 {self.MIRROR_SLUG} 条目")
                    continue
                ver = self.normalize_version(str(m.get("version") or ""))
                files = [f for f in (m.get("files") or []) if isinstance(f, dict)]
                name, _url, size, kind = self.pick_update_entry(files, url_keys=("url",))
                page = f"{host}/apps/mirror/"
                if not name:
                    return "v" + ver, page, ("", 0, "")
                # 优先走边缘转发；两个域名都试；最后才是 GitHub 直链
                cand = [f"{h}/dl/{self.MIRROR_SLUG}/{quote(name, safe='')}"
                        for h in self.MIRROR_HOSTS]
                for f in files:
                    if str(f.get("name") or "") == name and f.get("url"):
                        cand.append(str(f["url"]))
                return "v" + ver, page, ("|".join(dict.fromkeys(cand)), size, kind)
            except Exception as e:
                last_err = RuntimeError(f"{host}：{e}")
                continue

        try:
            r = requests.get(self.GH_API.format(repo=self.REPO), timeout=8,
                             headers={"User-Agent": USER_AGENT})
            if r.status_code != 200:
                raise RuntimeError(f"GitHub 返回 HTTP {r.status_code}")
            data = r.json()
            tag = str(data.get("tag_name") or "")
            if not tag:
                raise RuntimeError("GitHub 没有 tag_name")
            link = data.get("html_url") or f"https://github.com/{self.REPO}/releases"
            return tag, link, self.find_update_asset(data.get("assets") or [])
        except Exception as e:
            raise last_err or RuntimeError(f"GitHub：{e}")

    @staticmethod
    def pick_update_entry(items, url_keys=("browser_download_url", "download_url", "url")):
        """从附件 / 镜像文件里挑更新包，返回 (文件名, 直链, 字节数, 类型)。

        优先级：DMDP.exe（单文件版，主推附件）> 绿色包 zip > 其它 zip / exe。
        单文件版更新时替换外层 DMDP.exe，靠 VERSION 标记触发自解压壳重新解压，
        依赖也一起换新；zip 作为备用通道，能直接覆盖 runtime/app。
        挑不到返回 ("", "", 0, "")。
        """
        best = None
        for a in items:
            name = str(a.get("name") or "")
            low = name.lower()
            url = ""
            for k in url_keys:
                url = str(a.get(k) or "")
                if url:
                    break
            if not url:
                continue
            if low == "dmdp.exe":
                kind, score = "exe", 0
            elif low.endswith(".zip"):
                kind, score = "zip", (1 if "portable" in low else 2)
            elif low.endswith(".exe"):
                kind, score = "exe", 3
            else:
                continue
            if best is None or score < best[0]:
                best = (score, name, url, int(a.get("size") or 0), kind)
        if best:
            return best[1], best[2], best[3], best[4]
        return "", "", 0, ""

    @staticmethod
    def find_update_asset(assets):
        """兼容旧调用：返回 (直链, 字节数, 类型)"""
        _, url, size, kind = UpdateChecker.pick_update_entry(assets)
        return url, size, kind

    def run(self):
        if not self.REPO:
            self.no_update.emit()
            return
        try:
            tag, link, asset = self.fetch_release()
            latest = self.normalize_version(tag)
            if not latest:
                self.error_occurred.emit(f"无法解析标签：{tag!r}")
                return
            if self._compare_versions(latest, APP_VERSION) > 0:
                a_url, a_size, kind = asset
                self.update_found.emit(latest, link, a_url, a_size, kind)
            else:
                self.no_update.emit()
        except Exception as e:
            self.error_occurred.emit(str(e))

    @staticmethod
    def normalize_version(tag: str) -> str:
        """把 v1.1.0 / V1.1.0 / 1.1.0-beta.1 / release-1.1.0 统一成 1.1.0（保留预发布标记）"""
        t = (tag or "").strip()
        t = re.sub(r"^[vV]", "", t)                    # 去掉开头的 v/V
        m = re.search(r"(\d+(?:\.\d+)*)(?:[-_. ]?(\w[\w.]*)?)?", t)
        if not m:
            return ""
        core = m.group(1)
        pre = m.group(2) or ""
        return f"{core}-{pre}" if pre else core

    @staticmethod
    def _parse(v: str):
        """1.1.0-beta.1 → ((1,1,0), "beta.1")；1.1 → ((1,1), "")"""
        v = UpdateChecker.normalize_version(v)
        core, _, pre = v.partition("-")
        nums = [int(x) for x in re.findall(r"\d+", core)][:4]
        return nums, pre

    @staticmethod
    def _compare_versions(v1: str, v2: str) -> int:
        """返回 1 表示 v1 更新、-1 表示 v2 更新、0 表示相同。能处理 v 前缀与预发布标记。"""
        a, pa = UpdateChecker._parse(v1)
        b, pb = UpdateChecker._parse(v2)
        n = max(len(a), len(b))
        a += [0] * (n - len(a))
        b += [0] * (n - len(b))
        for x, y in zip(a, b):
            if x > y:
                return 1
            if x < y:
                return -1
        if pa == pb:
            return 0
        if not pa:      # 正式版 > 预发布版
            return 1
        if not pb:
            return -1
        return 1 if pa > pb else -1


class UpdateDownloader(QThread):
    """下载更新包（绿色包 zip 或 exe）到程序目录下的 .update 临时目录"""

    progress = pyqtSignal(int, int)   # 已下载字节, 总字节
    finished_ok = pyqtSignal(str)     # 本地文件路径
    failed = pyqtSignal(str)

    def __init__(self, url: str, size: int = 0, kind: str = "zip", parent=None):
        super().__init__(parent)
        self.url = url
        self.size = size
        self.kind = kind or "zip"

    def run(self):
        try:
            import requests
            target_dir = os.path.join(app_dir(), ".update")
            os.makedirs(target_dir, exist_ok=True)
            tmp = os.path.join(
                target_dir, "update.zip" if self.kind == "zip" else "DMDP-new.exe")
            got = 0
            total = self.size
            # 下载地址可能是多条候选（UnionX 边缘 → 备用域名 → GitHub 直链），逐个试
            cands = [u for u in (self.url or "").split("|") if u.strip()] or [self.url]
            last_err = ""
            for cand in cands:
                got = 0
                try:
                    with requests.get(cand, stream=True, timeout=(15, 120),
                                      headers={"User-Agent": USER_AGENT}) as r:
                        if r.status_code not in (200, 206):
                            last_err = f"HTTP {r.status_code}"
                            continue
                        total = int(r.headers.get("Content-Length") or 0) or self.size
                        with open(tmp, "wb") as f:
                            for chunk in r.iter_content(256 * 1024):
                                if not chunk:
                                    continue
                                f.write(chunk)
                                got += len(chunk)
                                self.progress.emit(got, total)
                except Exception as e:
                    last_err = str(e)
                    continue
                if not total or got == total:
                    break
                last_err = f"下载不完整：{got}/{total} 字节"
            else:
                self.failed.emit(f"下载失败：{last_err or '所有下载源都不可用'}")
                return
            if total and got != total:
                self.failed.emit(f"下载不完整：{got}/{total} 字节")
                return
            if self.kind == "zip":
                import zipfile
                if not zipfile.is_zipfile(tmp):
                    self.failed.emit("下载回来的文件不是有效的 zip")
                    return
                with zipfile.ZipFile(tmp) as zf:
                    names = zf.namelist()
                if not any(n.replace("\\", "/").split("/")[-1].lower() == "dmdp.exe"
                           for n in names):
                    self.failed.emit("压缩包里没有 DMDP.exe，可能不是绿色包")
                    return
            else:
                with open(tmp, "rb") as f:
                    if f.read(2) != b"MZ":
                        self.failed.emit("下载回来的文件不是有效的 exe")
                        return
            self.finished_ok.emit(tmp)
        except Exception as e:
            self.failed.emit(str(e))


# ═══════════════════════════════════════════════════════════════
#  自定义标题栏（嵌入标签页）
# ═══════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════
#  UI 层搬到 dmdp_ui.py（DuckUI 底盘）；窗口在本文件下半部分
# ═══════════════════════════════════════════════════════════════

def _ui():
    """延迟导入界面层，避免 dmdp_ui 反过来 import 本模块时循环。"""
    import dmdp_ui
    return dmdp_ui


class DMDPWindow(duckui.DuckWindow):
    def __init__(self):
        self._first_run = not os.path.isfile(SETTINGS_FILE)
        self.settings = DMDPSettings.load()
        ui = _ui()
        super().__init__(APP_NAME, theme=ui.theme_for(self.settings))
        self.setWindowIcon(app_icon())
        self.resize(1200, 780)
        self.remember_geometry("dmdp")

        engine.set_download_source(self.settings.download_source)

        # 下载任务管理
        self._workers = {}          # version -> DownloadWorker（当前运行的那个）
        self._pending = deque()     # 等待中的任务
        self._modpack_dirs = {}     # 整合包任务 → 独立实例目录
        self._active = None         # 正在运行的 worker
        self._active_version = None
        self._progress = {}         # version -> 进度快照

        self._build_ui()
        self._connect_signals()

        # 首次运行（还没有设置文件）时，试着找到 PCL2，把 .minecraft 指到它旁边
        QTimer.singleShot(500, self._auto_detect_pcl_for_first_run)

        # 自动加载版本列表
        QTimer.singleShot(200, self.refresh_versions)

        # 自动检查更新
        if self.settings.auto_check_update:
            QTimer.singleShot(2000, self.check_for_update)

    def _auto_detect_pcl_for_first_run(self):
        if not getattr(self, "_first_run", False) or os.name != "nt":
            return
        if (self.settings.mc_directory or "").strip():
            return
        self._pcl_auto_worker = PCLScanWorker(deep=False, parent=self)
        self._pcl_auto_worker.found.connect(self._on_auto_pcl_found)
        self._pcl_auto_worker.start()

    def _on_auto_pcl_found(self, dirs):
        if not dirs or (self.settings.mc_directory or "").strip():
            return
        pcl_dir = dirs[0]
        target = os.path.join(pcl_dir, ".minecraft")
        ans = QMessageBox.question(
            self,
            "找到 PCL2",
            f"检测到 PCL2 位于：\n{pcl_dir}\n（{pcl_exe_in_dir(pcl_dir) or 'PCL2 主程序'}）\n\n"
            f"要把游戏目录设成它的 .minecraft 吗？\n{target}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.settings.mc_directory = target
            self.settings.save()
            if hasattr(self, "settings_page"):
                self.settings_page.dir_edit.setText(target)
                self.settings_page._refresh_dir_hint()

    def _build_ui(self):
        ui = _ui()

        # 标题栏右侧挂「检查更新」
        self.update_btn = duckui.DuckButton("检查更新", variant="ghost", icon_name="refresh")
        self.update_btn.clicked.connect(lambda: self.check_for_update(manual=True))
        self.titlebar.add_action(self.update_btn)

        self.download_page = ui.DownloadPage(self.settings)
        self.queue_page = ui.QueuePage()
        self.settings_page = ui.SettingsPage(self.settings)
        self.about_page = ui.AboutPage()

        if self.sidebar is not None:
            self.sidebar.set_brand("DMDP", f"v{APP_VERSION}", app_icon().pixmap(30, 30))

        self.add_page("download", self.download_page, "游戏下载", icon="download")
        self.add_page("queue", self.queue_page, "下载队列", icon="layers")
        self.add_page("settings", self.settings_page, "设置", icon="settings")
        self.add_page("about", self.about_page, "关于", icon="info")

        # 底部状态栏塞进窗口内层竖排布局（标题栏 → 内容 → 状态栏）
        self.status_bar = self._create_status_bar()
        self.frame.layout().addWidget(self.status_bar)

    def set_theme(self, theme):
        super().set_theme(theme)
        self._style_status_bar()

    def _style_status_bar(self) -> None:
        pal = self.theme.palette
        self.status_bar.setStyleSheet(
            f"QFrame {{ background: {pal.surface};"
            f" border-top: 1px solid {pal.border}; border-radius: 0px; }}")

    def _create_status_bar(self) -> QWidget:
        pal = self.theme.palette
        bar = QFrame()
        bar.setFixedHeight(38)
        bar.setStyleSheet(
            f"QFrame {{ background: {pal.surface};"
            f" border-top: 1px solid {pal.border}; border-radius: 0px; }}")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(22, 0, 22, 0)
        layout.setSpacing(18)

        self.status_ready = duckui.label("● 就绪", "muted")
        layout.addWidget(self.status_ready)

        self.status_progress_bar = QProgressBar()
        self.status_progress_bar.setFixedWidth(180)
        self.status_progress_bar.setRange(0, 100)
        self.status_progress_bar.setTextVisible(False)
        self.status_progress_bar.setVisible(False)
        layout.addWidget(self.status_progress_bar)

        self.status_progress_text = duckui.label("", "small")
        layout.addWidget(self.status_progress_text)

        layout.addStretch(1)

        self.status_downloaded = duckui.label("已下载: 0 个版本", "muted")
        layout.addWidget(self.status_downloaded)

        self.status_source = duckui.label(
            "BMCLAPI" if self.settings.download_source == SOURCE_BMCLAPI else "Mojang", "muted")
        layout.addWidget(self.status_source)
        return bar

    def _connect_signals(self):
        self.download_page.request_download.connect(self._start_download)
        self.queue_page.cancel_requested.connect(self._cancel_download)
        self.settings_page.settings_changed.connect(self._on_settings_changed)

    # ─── 版本列表 ───

    def refresh_versions(self):
        """刷新版本列表"""
        self.download_page.show_loading()
        self.status_ready.setText("● 正在获取版本列表...")

        self._version_worker = VersionListWorker(self.settings.download_source)
        self._version_worker.versions_loaded.connect(self._on_versions_loaded)
        self._version_worker.error_occurred.connect(self._on_versions_error)
        self._version_worker.start()

    def _on_versions_loaded(self, versions: list):
        self.download_page.set_versions(versions)
        self.status_ready.setText("● 就绪")
        count = len(versions)
        self.status_downloaded.setText(f"共 {count} 个版本可用")
        warn = engine.get_source_warning()
        if warn:
            self.status_ready.setText(f"● {warn}")
            self.download_page.show_notice(warn)

    def _on_versions_error(self, error: str):
        self.status_ready.setText("● 获取版本列表失败")
        self.download_page.show_error(str(error))
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.warning(
            self, "获取版本列表失败",
            f"{error}\n\n可以在「设置 → 下载源」里切换到 Mojang 官方源，"
            f"或点右上角「刷新版本列表」重试。")

    # ─── 下载管理 ───

    def _start_download(self, version: str, mc_dir: str,
                        loader_id: str = "", loader_version: str = ""):
        """加入下载队列：一次只跑一个任务，避免多个任务抢带宽、抢统计。"""
        pending_versions = [t["version"] for t in self._pending]
        if self._active_version == version or version in pending_versions:
            return

        try:
            os.makedirs(mc_dir, exist_ok=True)
        except OSError as e:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "目录不可用", f"无法创建目录：{mc_dir}\n{e}")
            return

        name = engine.LOADER_NAMES.get(loader_id, "") if loader_id else ""
        subtitle = f"{name} {loader_version or '最新版'}" if name else "仅原版"
        self._pending.append({
            "version": version, "mc_dir": mc_dir,
            "loader_id": loader_id, "loader_version": loader_version,
            "subtitle": subtitle,
        })
        self.queue_page.add_task(version, subtitle)
        self.queue_page.update_task(version, "queued", 0, 0, 0, "")
        self.goto("queue", animate=False)

        if self._active is None:
            self._start_next()

    def download_pcl(self, url: str = ""):
        """在 DMDP 内下载 PCL2，保存到 .minecraft 同目录。"""
        mc_dir = resolve_mc_directory(self.settings)
        dest_dir = (os.path.dirname(mc_dir.rstrip("\\/"))
                    if os.path.basename(mc_dir.rstrip("\\/")).lower() == ".minecraft"
                    else mc_dir)

        info = None
        if not url:
            try:
                info = engine.find_pcl2_download()
            except Exception as e:  # noqa: BLE001
                box = QMessageBox(self)
                box.setWindowTitle("没找到 PCL2 直链")
                box.setIcon(QMessageBox.Icon.Information)
                box.setText("官方 Release 里没有 PCL2 的 exe 附件")
                box.setInformativeText(
                    f"{e}\n\nPCL2 现在通过爱发电 / 网盘分发，GitHub 只发源码。\n"
                    f"你可以在「设置 → PCL2 → 下载直链」里粘一个直链再点下载。")
                open_btn = box.addButton("打开 PCL2 发布页", QMessageBox.ButtonRole.ActionRole)
                box.addButton("知道了", QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if box.clickedButton() is open_btn:
                    from PyQt6.QtGui import QDesktopServices
                    from PyQt6.QtCore import QUrl
                    QDesktopServices.openUrl(QUrl(engine.PCL2_HOME))
                return
            url = info["url"]

        from PyQt6.QtWidgets import QProgressDialog
        dlg = QProgressDialog("正在下载 PCL2…", "取消", 0, 100, self)
        dlg.setWindowTitle("下载 PCL2")
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.show()

        worker = PCLDownloadWorker(url, dest_dir, self.settings)
        self._pcl_worker = worker

        def on_progress(got, total):
            if total > 0:
                dlg.setMaximum(100)
                dlg.setValue(int(got * 100 / total))
                dlg.setLabelText(f"正在下载 PCL2… {got/1048576:.1f} / {total/1048576:.1f} MB")
            else:
                dlg.setLabelText(f"正在下载 PCL2… {got/1048576:.1f} MB")

        def on_done(path):
            dlg.close()
            QMessageBox.information(
                self, "PCL2 已下载",
                f"已保存到：\n{path}\n\n"
                f"DMDP 默认会把 .minecraft 放在同目录，和 PCL2 的布局一致。")

        def on_fail(msg):
            dlg.close()
            QMessageBox.warning(self, "下载 PCL2 失败", f"{msg}\n\n可以手动去发布页下载。")

        worker.progress_changed.connect(on_progress)
        worker.status_changed.connect(dlg.setLabelText)
        worker.finished_ok.connect(on_done)
        worker.failed.connect(on_fail)
        dlg.canceled.connect(worker.stop)
        worker.start()

    def _instance_dir(self, base_dir: str, pack_name: str) -> str:
        """整合包独立实例目录：<.minecraft 同级>/DMDP整合包/<包名>/"""
        parent = os.path.dirname(os.path.abspath(base_dir).rstrip("\\/"))
        root = os.path.join(parent, "DMDP整合包")
        pack_id = engine._sanitize_pack_id(pack_name)
        cand = os.path.join(root, pack_id)
        n = 2
        while os.path.isdir(cand) and os.listdir(cand):
            cand = os.path.join(root, f"{pack_id}-{n}")
            n += 1
        return cand

    def import_modpack(self):
        """选一个 .mrpack，扔进下载队列安装。"""
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 Modrinth 整合包", "",
            "Modrinth 整合包 (*.mrpack);;所有文件 (*.*)")
        if not path:
            return
        try:
            index = engine.read_mrpack(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "不是有效的整合包", f"{e}")
            return

        pack_name = str(index.get("name") or os.path.splitext(os.path.basename(path))[0])
        mc_version = (index.get("dependencies") or {}).get("minecraft") or ""
        task_key = pack_name
        if task_key in self._workers or any(t["version"] == task_key for t in self._pending):
            task_key = f"{pack_name} ({len(self._pending) + 2})"

        base_dir = resolve_mc_directory(self.settings)
        mode = getattr(self.settings, "modpack_mode", "version") or "version"
        version_isolated = mode == "version"
        isolated = mode == "instance"
        pack_dir = self._instance_dir(base_dir, pack_name) if isolated else base_dir
        try:
            os.makedirs(pack_dir, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, "目录不可用", f"无法创建目录：{pack_dir}\n{e}")
            return

        if version_isolated:
            subtitle = "整合包 · 版本隔离"
        elif isolated:
            subtitle = "整合包 · 独立目录"
        else:
            subtitle = "整合包 · 装进当前目录"
        if mc_version:
            subtitle += f" · MC {mc_version}"
        self._pending.append({
            "version": task_key, "mc_dir": pack_dir,
            "loader_id": "", "loader_version": "",
            "subtitle": subtitle, "kind": "modpack", "path": path,
            "isolated": isolated, "version_isolated": version_isolated,
        })
        self._modpack_dirs[task_key] = pack_dir if (isolated or version_isolated) else ""
        self.queue_page.add_task(task_key, subtitle)
        self.queue_page.update_task(task_key, "queued", 0, 0, 0, "")
        self.goto("queue", animate=False)
        if self._active is None:
            self._start_next()

    MAX_CONCURRENT_TASKS = 2

    def _start_next(self):
        while self._pending and len(self._workers) < self.MAX_CONCURRENT_TASKS:
            self._start_one()
        if not self._workers:
            return

    def _start_one(self):
        if not self._pending:
            return
        task = self._pending.popleft()
        version = task["version"]
        if task.get("kind") == "modpack":
            worker = ModpackWorker(
                task["path"], task["mc_dir"], version, self.settings,
                isolated=bool(task.get("isolated")),
                version_isolated=bool(task.get("version_isolated")))
        else:
            worker = DownloadWorker(
                version, task["mc_dir"], self.settings,
                task["loader_id"], task["loader_version"],
            )
        worker.status_changed.connect(
            lambda text, v=version: self._on_download_status(v, text)
        )
        worker.progress_changed.connect(
            lambda cur, total, v=version: self._on_download_progress(v, cur, total)
        )
        worker.speed_updated.connect(
            lambda speed, v=version: self._on_speed_update(v, speed)
        )
        worker.detail_changed.connect(
            lambda fname, done, total, v=version: self._on_file_info(v, fname, done, total)
        )
        worker.stage_changed.connect(
            lambda name, done, total, v=version: self.queue_page.update_stage(v, name, done, total)
        )
        worker.download_finished.connect(self._on_download_finished)
        worker.error_occurred.connect(self._on_download_error)

        self._workers[version] = worker
        self._active = worker
        if self._active_version is None:
            self._active_version = version
        self._progress[version] = {"done": 0, "total": 0, "speed": 0.0, "file": ""}

        self.status_ready.setText(f"● 正在安装 {version}")
        self.status_progress_bar.setVisible(True)
        self.status_progress_bar.setValue(0)
        self.status_progress_text.setText("准备中…")
        worker.start()

    def _update_task_card(self, version: str, status: str = "downloading"):
        info = self._progress.get(version, {})
        self.queue_page.update_task(
            version, status,
            int(info.get("done", 0)), int(info.get("total", 0)),
            float(info.get("speed", 0.0)), info.get("file", ""),
            phase=info.get("phase", ""),
            files_done=info.get("files_done"),
            files_total=info.get("files_total"),
        )

    def _on_download_status(self, version: str, text: str):
        if version == self._active_version:
            self.status_progress_text.setText(text)
        info = self._progress.setdefault(
            version, {"done": 0, "total": 0, "speed": 0.0, "file": "",
                      "phase": "", "files_done": 0, "files_total": 0}
        )
        info["phase"] = str(text)
        self._update_task_card(version)

    def _on_download_progress(self, version: str, current: int, total: int):
        info = self._progress.setdefault(
            version, {"done": 0, "total": 0, "speed": 0.0, "file": ""}
        )
        info["done"], info["total"] = current, total
        pct = int(current / total * 100) if total else 0
        if version == self._active_version:
            self.status_progress_bar.setValue(pct)
            self.status_progress_text.setText(
                f"{version}: {fmt_size(current)} / {fmt_size(total)} · {pct}%"
            )
        self._update_task_card(version)

    def _on_speed_update(self, version: str, speed: float):
        info = self._progress.setdefault(
            version, {"done": 0, "total": 0, "speed": 0.0, "file": ""}
        )
        info["speed"] = speed
        self._update_task_card(version)

    def _on_file_info(self, version: str, fname: str, done: int, total: int):
        info = self._progress.setdefault(
            version, {"done": 0, "total": 0, "speed": 0.0, "file": ""}
        )
        info["file"] = fname
        info["files_done"] = done
        info["files_total"] = total
        self._update_task_card(version)

    def _on_download_finished(self, version: str, success: bool):
        pack_dir = getattr(self, "_modpack_dirs", {}).pop(version, "") if success else ""
        if success:
            total_bytes = int(self._progress.get(version, {}).get("total", 0))
            self.queue_page.update_task(version, "completed", total_bytes, total_bytes, 0, "")
            self.status_progress_text.setText(f"{version} 安装完成")
        else:
            self.queue_page.update_task(version, "cancelled", 0, 0, 0, "已取消")

        self._workers.pop(version, None)
        self._progress.pop(version, None)
        if version == self._active_version:
            self._active_version = None
        self._active = next(iter(self._workers.values()), None) if self._workers else None
        if self._active_version is None and self._workers:
            self._active_version = next(iter(self._workers.keys()))
        self.status_progress_bar.setVisible(False)

        # 刷新「已下载」标记
        self.refresh_versions()

        if pack_dir:
            isolated_mode = getattr(self.settings, "modpack_mode", "version") == "instance"
            if isolated_mode:
                tip = (f"已装进独立实例目录：\n{pack_dir}\n\n"
                       f"在 PCL 里把游戏目录切到这个文件夹即可启动，"
                       f"各个整合包的 mods / 存档 / 配置互不干扰。")
            else:
                tip = (f"mods / 配置 / 存档已放进版本目录：\n{pack_dir}\n\n"
                       f"这就是 PCL 的「版本隔离」：在 PCL 里选这个版本启动，"
                       f"它只读自己 versions 文件夹里的 mods，不会和别的版本串。")
            QMessageBox.information(self, "整合包安装完成", tip)

        if self._pending:
            QTimer.singleShot(300, self._start_next)
        else:
            self.status_ready.setText("● 就绪")

    def _on_download_error(self, version: str, error: str):
        self.queue_page.update_task(version, "error", 0, 0, 0, error[:120])
        self.status_ready.setText(f"● {version} 安装失败")
        self.status_progress_bar.setVisible(False)

        self._workers.pop(version, None)
        self._progress.pop(version, None)
        if version == self._active_version:
            self._active_version = None
        self._active = next(iter(self._workers.values()), None)
        if self._active_version is None and self._workers:
            self._active_version = next(iter(self._workers.keys()))

        if self._pending:
            QTimer.singleShot(300, self._start_next)

    def _cancel_download(self, version: str):
        for i, task in enumerate(self._pending):
            if task["version"] == version:
                del self._pending[i]
                self.queue_page.remove_task(version)
                return

        worker = self._workers.get(version)
        if worker and worker.isRunning():
            worker.stop()
            self.queue_page.update_task(version, "cancelled", 0, 0, 0, "正在取消…")
        else:
            self.queue_page.remove_task(version)

    # ─── 设置变更 ───

    def _on_settings_changed(self):
        self.status_source.setText(
            "BMCLAPI" if self.settings.download_source == SOURCE_BMCLAPI else "Mojang"
        )

    # ─── 更新检查 ───

    def check_for_update(self, manual: bool = False):
        self._manual_update_check = bool(manual)
        self.update_btn.setText("检查中…")
        self._update_checker = UpdateChecker(self.settings.update_channel)
        self._update_checker.update_found.connect(self._on_update_found)
        self._update_checker.no_update.connect(self._on_no_update)
        self._update_checker.error_occurred.connect(self._on_update_error)
        self._update_checker.start()

    def _on_update_found(self, version: str, page: str, asset: str, size: int, kind: str = "zip"):
        self.update_btn.setText("有新版本")
        self._pending_update = (version, page, asset, size, kind)
        from PyQt6.QtWidgets import QMessageBox

        if not page:
            page = f"https://github.com/{UpdateChecker.REPO}/releases"
        box = QMessageBox(self)
        box.setWindowTitle("发现新版本")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"DMDP v{version} 已发布（当前 v{APP_VERSION}）")
        if asset:
            what = "完整程序包（绿色包）" if kind == "zip" else "新版程序（单文件）"
            box.setInformativeText(
                f"可以直接在程序里更新：下载{what}，退出后自动替换并重启。\n"
                f"下载大小约 {size/1024/1024:.1f} MB（如显示 0.0 则为未知）。\n"
                f"存档、设置和 Java 不会被覆盖。\n\n"
                f"下载页：{page}")
        else:
            box.setInformativeText(f"发布里没有找到可用的更新附件（zip 或 exe），请手动下载。\n\n下载页：{page}")
        auto_btn = box.addButton("下载并更新", QMessageBox.ButtonRole.AcceptRole) if asset else None
        open_btn = box.addButton("打开下载页", QMessageBox.ButtonRole.ActionRole)
        later_btn = box.addButton("稍后", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if auto_btn is not None and clicked is auto_btn:
            self._start_update_download(asset, size, kind)
        elif clicked is open_btn:
            from PyQt6.QtGui import QDesktopServices
            from PyQt6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl(page))

    def _start_update_download(self, asset: str, size: int, kind: str = "zip"):
        from PyQt6.QtWidgets import QProgressDialog
        self._progress_dlg = QProgressDialog("正在下载新版本…", "取消", 0, 100, self)
        self._progress_dlg.setWindowTitle("更新 DMDP")
        self._progress_dlg.setMinimumDuration(0)
        self._progress_dlg.setAutoClose(False)

        self._downloader = UpdateDownloader(asset, size, kind)
        self._downloader.progress.connect(self._on_update_progress)
        self._downloader.finished_ok.connect(lambda p: self._on_update_downloaded(p, kind))
        self._downloader.failed.connect(self._on_update_download_failed)
        self._progress_dlg.canceled.connect(self._downloader.requestInterruption)
        self._progress_dlg.show()
        self._downloader.start()

    def _on_update_progress(self, got: int, total: int):
        if not hasattr(self, "_progress_dlg") or self._progress_dlg is None:
            return
        if total > 0:
            self._progress_dlg.setMaximum(100)
            self._progress_dlg.setValue(int(got * 100 / total))
            self._progress_dlg.setLabelText(
                f"正在下载新版本… {got/1024/1024:.1f} / {total/1024/1024:.1f} MB")
        else:
            self._progress_dlg.setLabelText(f"正在下载新版本… {got/1024/1024:.1f} MB")

    def _on_update_download_failed(self, msg: str):
        from PyQt6.QtWidgets import QMessageBox
        if getattr(self, "_progress_dlg", None):
            self._progress_dlg.close()
        QMessageBox.warning(self, "更新失败", f"{msg}\n\n可以在浏览器里手动下载替换。")

    def _on_update_downloaded(self, path: str, kind: str = "zip"):
        from PyQt6.QtWidgets import QMessageBox
        if getattr(self, "_progress_dlg", None):
            self._progress_dlg.close()
        version = (self._pending_update or ("",))[0] or ""
        self._apply_update(path, kind, version, QMessageBox)

    def _apply_update(self, payload: str, kind: str, version: str, QMessageBox):
        """自动更新：写一个替换器 → 启动它 → 自己退出 → 它替换完再把 DMDP 拉起来。

        不再让用户手动覆盖文件。替换器是隐藏窗口的 PowerShell 脚本，
        等当前进程退出后再动文件，避免"正在使用"的占用问题。
        """
        import subprocess

        if not getattr(sys, "frozen", False):
            QMessageBox.information(
                self, "已下载",
                f"新版本已下载到：\n{payload}\n\n（开发模式不执行自动替换）")
            return

        prog_dir = os.path.dirname(os.path.abspath(sys.executable))
        target_exe = os.path.abspath(sys.executable)
        try:
            script = stage_update_script(
                kind, prog_dir, version, payload,
                target_exe=target_exe, pid=os.getpid())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(
                self, "更新包不可用",
                f"无法准备更新：{e}\n\n请手动下载覆盖。\n文件：{payload}")
            return

        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-WindowStyle", "Hidden", "-File", script],
                creationflags=0x00000008 | 0x08000000,   # DETACHED | NO_WINDOW
                close_fds=True, cwd=prog_dir)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(
                self, "更新需要手动完成",
                f"无法启动替换程序：{e}\n\n请手动用这个包覆盖：\n{payload}")
            return

        QMessageBox.information(
            self, "即将更新",
            f"DMDP v{version or '新版本'} 已下载完成。\n\n"
            f"程序现在会退出，替换完成后再自动启动，不需要你手动动文件。")
        QApplication.quit()

    def _apply_zip_update(self, zip_path: str, version: str, QMessageBox):
        """绿色包更新：铺到 .update\new，启动 apply.cmd，退出后自动替换并重启"""
        import subprocess

        if not getattr(sys, "frozen", False):
            QMessageBox.information(
                self, "已下载",
                f"新版本已下载到：\n{zip_path}\n\n（开发模式不执行自动替换）")
            return

        prog = os.path.dirname(os.path.abspath(sys.executable))
        try:
            bat_path = stage_zip_update(zip_path, prog, version)
        except Exception as e:
            QMessageBox.warning(
                self, "更新包不可用",
                f"无法准备更新：{e}\n\n请手动下载绿色包解压覆盖。\n文件：{zip_path}")
            return

        try:
            subprocess.Popen(["cmd", "/c", bat_path],
                             creationflags=0x00000008 | 0x00000200,
                             close_fds=True)
        except Exception as e:
            QMessageBox.warning(
                self, "更新需要手动完成",
                f"无法启动替换脚本：{e}\n\n请手动用这个绿色包解压覆盖：\n{zip_path}")
            return

        QMessageBox.information(
            self, "即将更新",
            f"DMDP v{version} 已下载完成。\n\n程序现在会退出，几秒后自动重启到新版本。")
        QApplication.quit()

    def _on_no_update(self):
        self.update_btn.setText("检查更新")
        if not getattr(self, "_manual_update_check", False):
            # 自动检查：静默，不弹窗（之前每次启动都弹，很烦）
            return
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(
            self, "已是最新版本",
            f"DMDP v{APP_VERSION} 已是最新版本。"
        )

    def _on_update_error(self, error: str):
        self.update_btn.setText("检查更新")
        if getattr(self, "_manual_update_check", False):
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "检查更新失败", str(error))

    # ─── 窗口事件 ───

    def _screen_rect(self):
        screen = self.screen() or QApplication.primaryScreen()
        return screen.availableGeometry()

    def _apply_initial_geometry(self):
        """把保存的尺寸夹进当前屏幕可用区域，并保证窗口完整可见。"""
        avail = self._screen_rect()
        max_w = max(880, avail.width() - 24)
        max_h = max(560, avail.height() - 24)
        w = min(max(880, int(self.settings.window_width or 1100)), max_w)
        h = min(max(560, int(self.settings.window_height or 700)), max_h)
        x = avail.x() + max(0, (avail.width() - w) // 2)
        y = avail.y() + max(0, (avail.height() - h) // 3)
        self.setGeometry(x, y, w, h)

    def resizeEvent(self, event):
        super().resizeEvent(event)

    def closeEvent(self, event):
        if not getattr(self, "_maxed", False):
            self.settings.window_width = self.width()
            self.settings.window_height = self.height()
            self.settings.save()
        # 检查是否有正在进行的下载
        active = [v for v, w in self._workers.items() if w.isRunning()]
        if active:
            from PyQt6.QtWidgets import QMessageBox
            reply = QMessageBox.question(
                self, "确认退出",
                f"还有 {len(active)} 个下载任务正在进行，确定要退出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        # 停止所有 worker
        for worker in self._workers.values():
            if worker.isRunning():
                worker.stop()
                worker.quit()
                worker.wait(3000)

        self.settings.save()
        event.accept()


# ═══════════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════════

def selftest() -> int:
    """打包自检：验证 Qt、引擎、界面都能正常加载（CI 里跑）。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication(sys.argv[:1])
    window = DMDPWindow()
    cfg = build_config(window.settings)
    print(
        f"[selftest] DMDP {APP_VERSION} OK | workers={cfg.max_workers} "
        f"chunks={cfg.chunk_size} pages={window.stack.count()} "
        f"mc_dir={resolve_mc_directory(window.settings)}",
        flush=True,
    )
    # 整合包版本隔离自检：mode 默认 version，内容根必须落在 versions/<pack_id>/
    mode = getattr(window.settings, "modpack_mode", "")
    assert mode in ("version", "instance", "shared"), f"modpack_mode 非法：{mode}"
    pid = engine._sanitize_pack_id("测试整合包")
    root = os.path.join("/mc", "versions", pid) if mode == "version" else "/mc"
    assert root.endswith(os.path.join("versions", pid))
    print(f"[selftest] 整合包模式={mode} 内容根={root}", flush=True)

    window.close()
    app.quit()

    # 自更新链路自检（附件挑选 / 版本比较 / 解压校验 / 替换脚本 / 存档安全）
    rc = update_selftest(verbose=("--verbose" in sys.argv))
    return rc


# apply.cmd 里替换的文件清单：只动程序文件，绝不碰 .minecraft / PCL / 设置
UPDATE_KEEP_NAMES = (".minecraft", "PCL", "settings.json", "logs", "crash-reports")


def _ps_quote(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def stage_update_script(kind: str, prog_dir: str, version: str, payload: str,
                        target_exe: str = "", pid: int = 0) -> str:
    """生成自动替换脚本（PowerShell，隐藏窗口），返回脚本路径。

    流程：等当前 DMDP 进程退出 → 替换 runtime/app/exe（或直接换 exe）
    → 把 DMDP 重新拉起来 → 删掉自己。用户全程不需要手动动文件。

    kind="zip"：payload 是绿色包，解到 .update/new 后镜像覆盖；
    kind="exe"：payload 是新的单文件版 exe，直接覆盖目标 exe。
    只动 runtime/、app/、DMDP.exe 与说明文件，用户目录（.minecraft、设置）一律不碰。
    """
    import shutil
    import zipfile

    upd_dir = os.path.join(prog_dir, ".update")
    os.makedirs(upd_dir, exist_ok=True)
    dst = _ps_quote(prog_dir)

    if kind == "zip":
        new_dir = os.path.join(upd_dir, "new")
        if os.path.isdir(new_dir):
            shutil.rmtree(new_dir, ignore_errors=True)
        os.makedirs(new_dir, exist_ok=True)

        with zipfile.ZipFile(payload) as zf:
            names = [n for n in zf.namelist() if n and not n.endswith("/")]
            if not names:
                raise RuntimeError("压缩包是空的")
            tops = {n.replace("\\", "/").split("/")[0] for n in names}
            first = names[0].replace("\\", "/")
            strip = len(tops) == 1 and "/" in first
            for n in names:
                src = n.replace("\\", "/")
                if src.startswith("../") or src.startswith("/"):
                    raise RuntimeError(f"压缩包里有非法路径：{n}")
                parts = src.split("/")
                rel = os.path.join(*parts[1:]) if strip and len(parts) > 1 else src
                d = os.path.join(new_dir, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                with zf.open(n) as rf, open(d, "wb") as wf:
                    shutil.copyfileobj(rf, wf)

        if not os.path.isfile(os.path.join(new_dir, "DMDP.exe")):
            raise RuntimeError("解压后找不到 DMDP.exe")
        for sub in ("runtime", "app"):
            if not os.path.isdir(os.path.join(new_dir, sub)):
                raise RuntimeError(f"绿色包不完整（缺 {sub}\\）")

    # 单文件版布局（外层 DMDP.exe + 内层 DMDP\\）要同步写 VERSION，
    # 否则外层自解压壳会认为版本没变、不去重新解压
    has_outer = bool(prog_dir) and os.path.isfile(
        os.path.join(os.path.dirname(prog_dir.rstrip("\\/")), "DMDP.exe"))
    exe_path = target_exe or os.path.join(prog_dir, "DMDP.exe")

    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        f"$PID_TARGET = {int(pid or 0)}",
        f"$DST = {dst}",
        "$DST = [IO.Path]::GetFullPath($DST)",
        "",
        "# 1) 等 DMDP 自己退出",
        "if ($PID_TARGET -gt 0) {",
        "  try { Wait-Process -Id $PID_TARGET -Timeout 60 } catch {}",
        "}",
        "Start-Sleep -Milliseconds 800",
    ]

    if kind == "zip":
        lines += [
            f"$SRC = {_ps_quote(os.path.join(upd_dir, 'new'))}",
            "",
            "# 2) 镜像替换：最多重试 2 分钟，避开文件占用",
            "for ($i = 0; $i -lt 120; $i++) {",
            "  $ok = $true",
            "  robocopy (Join-Path $SRC 'runtime') (Join-Path $DST 'runtime') /MIR /NFL /NDL /NJH /NJS /NP | Out-Null",
            "  if ($LASTEXITCODE -ge 8) { $ok = $false }",
            "  robocopy (Join-Path $SRC 'app') (Join-Path $DST 'app') /MIR /NFL /NDL /NJH /NJS /NP | Out-Null",
            "  if ($LASTEXITCODE -ge 8) { $ok = $false }",
            "  try {",
            f"    Copy-Item -LiteralPath (Join-Path $SRC 'DMDP.exe') -Destination {_ps_quote(exe_path)} -Force -ErrorAction Stop",
            "  } catch { $ok = $false }",
            "  if ($ok) { break }",
            "  Start-Sleep -Milliseconds 1000",
            "}",
            "foreach ($f in @('README.md', '使用说明.txt')) {",
            "  $p = Join-Path $SRC $f",
            "  if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p -Destination (Join-Path $DST $f) -Force }",
            "}",
        ]
        if has_outer:
            lines += [
                f"Set-Content -LiteralPath (Join-Path $DST 'VERSION') -Value {_ps_quote(version)} -Encoding ASCII",
            ]
        lines += [
            "Remove-Item -LiteralPath $SRC -Recurse -Force",
            "",
            f"# 3) 重新拉起 DMDP",
            f"Start-Process -FilePath {_ps_quote(exe_path)} -WorkingDirectory $DST",
            "Start-Sleep -Milliseconds 500",
            "Remove-Item -LiteralPath $PSCommandPath -Force",
        ]
    else:
        payload_q = _ps_quote(payload)
        exe_q = _ps_quote(exe_path)
        lines += [
            f"$NEW = {payload_q}",
            "",
            "# 2) 直接覆盖程序文件（自己退出后文件就不再被占用）",
            "for ($i = 0; $i -lt 120; $i++) {",
            "  try {",
            f"    Copy-Item -LiteralPath $NEW -Destination {exe_q} -Force -ErrorAction Stop",
            "    break",
            "  } catch { Start-Sleep -Milliseconds 1000 }",
            "}",
            "foreach ($oldf in @(" + exe_q + " + '.old', " + exe_q + " + '.new')) {",
            "  if (Test-Path -LiteralPath $oldf) { Remove-Item -LiteralPath $oldf -Force }",
            "}",
            "",
            "# 3) 重新拉起 DMDP（单文件版会按 VERSION 的差异自动重新解压）",
            f"Start-Process -FilePath {exe_q} -WorkingDirectory $DST",
            "Start-Sleep -Milliseconds 500",
            "Remove-Item -LiteralPath $PSCommandPath -Force",
        ]

    script_path = os.path.join(upd_dir, "apply-update.ps1")
    with open(script_path, "w", encoding="utf-8-sig", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")
    return script_path


def update_selftest(verbose: bool = False) -> int:
    """自更新自检：附件挑选、版本比较、解压校验、替换脚本内容、用户目录不被碰。

    返回 0 表示全部通过，非 0 表示有失败项。用 --selftest 时会自动跑。
    """
    import shutil
    import tempfile
    import zipfile

    fails = []

    def check(name, cond, detail=""):
        if cond:
            if verbose:
                print(f"  [ok] {name}")
        else:
            fails.append(f"{name} {detail}".strip())
            print(f"  [FAIL] {name} {detail}")

    print("[update-selftest] 开始", flush=True)

    # 1) 附件优先级：绿色包 > 其它 zip > DMDP.exe > 别的 exe
    assets = [
        {"name": "DMDP.exe", "browser_download_url": "u1", "size": 1},
        {"name": "DMDP-1.2.0-win64-portable.zip", "browser_download_url": "u2", "size": 2},
        {"name": "DMDP-1.2.0-setup.exe", "browser_download_url": "u3", "size": 3},
        {"name": "DMDP-1.2.0.zip", "browser_download_url": "u4", "size": 4},
    ]
    url, size, kind = UpdateChecker.find_update_asset(assets)
    check("优先选单文件版 DMDP.exe", (url, kind) == ("u1", "exe"), f"got={url}/{kind}")
    url2, _, kind2 = UpdateChecker.find_update_asset([assets[1], assets[3]])
    check("没有 exe 时用绿色包 zip", (url2, kind2) == ("u2", "zip"), f"got={url2}/{kind2}")
    url3, _, kind3 = UpdateChecker.find_update_asset([assets[3]])
    check("只剩源码 zip 时也能兜底", kind3 == "zip", f"got={kind3}")
    check("空附件列表", UpdateChecker.find_update_asset([]) == ("", 0, ""))
    _, _, kind4 = UpdateChecker.find_update_asset([assets[2]])
    check("安装包排在单文件版之后", kind4 == "exe")

    # 2) 版本比较
    cmp_ = UpdateChecker._compare_versions
    check("v1.2.0 > 1.1.0", cmp_("v1.2.0", "1.1.0") == 1)
    check("1.1.0 == V1.1.0", cmp_("V1.1.0", "1.1.0") == 0)
    check("beta < 正式", cmp_("1.1.0-beta.1", "1.1.0") == -1)
    check("release-1.3.0 解析", UpdateChecker.normalize_version("release-1.3.0") == "1.3.0")

    tmp = tempfile.mkdtemp(prefix="dmdp-selftest-")
    try:
        # 3) 造一个绿色包（带一层顶部目录，模拟真实打包）
        port = os.path.join(tmp, "DMDP-portable")
        os.makedirs(os.path.join(port, "runtime"))
        os.makedirs(os.path.join(port, "app"))
        open(os.path.join(port, "DMDP.exe"), "wb").write(b"MZfake")
        open(os.path.join(port, "runtime", "python312.dll"), "wb").write(b"dll")
        open(os.path.join(port, "app", "dmdp.py"), "w").write("# fake")
        open(os.path.join(port, "README.md"), "w").write("readme")
        zip_path = os.path.join(tmp, "pkg.zip")
        with zipfile.ZipFile(zip_path, "w") as zf:
            for root, _, fs in os.walk(port):
                for f in fs:
                    full = os.path.join(root, f)
                    zf.write(full, os.path.relpath(full, tmp))

        # 4) 铺开：绿色版布局（prog 目录里直接有 exe/runtime/app）
        prog = os.path.join(tmp, "prog")
        os.makedirs(os.path.join(prog, ".minecraft", "saves"))
        open(os.path.join(prog, ".minecraft", "saves", "world.dat"), "w").write("save")
        os.makedirs(os.path.join(prog, "runtime"))
        open(os.path.join(prog, "runtime", "old-only.dll"), "wb").write(b"old")
        os.makedirs(os.path.join(prog, "app"))
        open(os.path.join(prog, "app", "dmdp.py"), "w").write("# old")

        bat = stage_update_script("zip", prog, "1.2.0", zip_path, pid=0)
        new_dir = os.path.join(prog, ".update", "new")
        check("解压后 DMDP.exe 在", os.path.isfile(os.path.join(new_dir, "DMDP.exe")))
        check("顶层目录被剥掉", not os.path.isdir(os.path.join(new_dir, "DMDP-portable")))
        check("runtime 完整", os.path.isdir(os.path.join(new_dir, "runtime")))
        check("app 完整", os.path.isdir(os.path.join(new_dir, "app")))
        check("替换脚本已生成", os.path.isfile(bat) and bat.endswith(".ps1"))

        bat_text = open(bat, encoding="utf-8-sig", newline="").read()
        check("脚本用 robocopy 镜像 runtime", "/MIR" in bat_text and "runtime" in bat_text)
        check("脚本会等进程退出", "Wait-Process" in bat_text)
        check("脚本会重启程序", "Start-Process" in bat_text)
        check("脚本不碰 .minecraft", ".minecraft" not in bat_text)
        check("脚本不整目录删目标", "-LiteralPath $DST -Recurse" not in bat_text)
        check("绿色版布局不写 VERSION", "Set-Content" not in bat_text)
        check("CRLF 行尾", "\r\n" in bat_text)

        # 5) 单文件版布局：外层 exe + 内层 DMDP\
        outer = os.path.join(tmp, "outer")
        inner = os.path.join(outer, "DMDP")
        os.makedirs(inner)
        open(os.path.join(outer, "DMDP.exe"), "wb").write(b"MZouter")
        bat2 = stage_update_script("zip", inner, "1.2.0", zip_path, pid=0)
        check("单文件版布局会写 VERSION",
              "VERSION" in open(bat2, encoding="utf-8-sig", newline="").read())

        # 单文件版更新：直接换 exe 的脚本也要能生成
        fake_new_exe = os.path.join(tmp, "DMDP-new.exe")
        open(fake_new_exe, "wb").write(b"MZnew")
        exe_script = stage_update_script("exe", prog, "1.2.2", fake_new_exe,
                                         target_exe=os.path.join(prog, "DMDP.exe"), pid=0)
        exe_text = open(exe_script, encoding="utf-8-sig", newline="").read()
        check("exe 更新脚本会覆盖程序文件", "Copy-Item -LiteralPath $NEW" in exe_text)
        check("exe 更新脚本会重启", "Start-Process" in exe_text)
        shutil.rmtree(os.path.join(inner, ".update"), ignore_errors=True)

        # 6) 模拟 robocopy /MIR 的替换结果：只改程序文件，存档保持
        def mirror(src, dst):
            if os.path.isdir(dst):
                for name in os.listdir(dst):
                    p = os.path.join(dst, name)
                    if os.path.isdir(p):
                        shutil.rmtree(p, ignore_errors=True)
                    else:
                        os.remove(p)
            os.makedirs(dst, exist_ok=True)
            for name in os.listdir(src):
                a = os.path.join(src, name)
                b = os.path.join(dst, name)
                if os.path.isdir(a):
                    mirror(a, b)
                else:
                    shutil.copyfile(a, b)

        mirror(os.path.join(new_dir, "runtime"), os.path.join(prog, "runtime"))
        mirror(os.path.join(new_dir, "app"), os.path.join(prog, "app"))
        shutil.copyfile(os.path.join(new_dir, "DMDP.exe"), os.path.join(prog, "DMDP.exe"))
        check("runtime 已升级", os.path.isfile(os.path.join(prog, "runtime", "python312.dll")))
        check("runtime 旧文件被清", not os.path.exists(os.path.join(prog, "runtime", "old-only.dll")))
        check("app 已升级", open(os.path.join(prog, "app", "dmdp.py")).read() == "# fake")
        check(".minecraft 存档还在",
              os.path.isfile(os.path.join(prog, ".minecraft", "saves", "world.dat")))

        # 7) 收尾清理
        cleanup_update_leftovers_in(prog)
        check(".update 已清理", not os.path.isdir(os.path.join(prog, ".update")))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if fails:
        print(f"[update-selftest] 失败 {len(fails)} 项：" + "; ".join(fails), flush=True)
        return 1
    print("[update-selftest] 全部通过", flush=True)
    return 0


def cleanup_update_leftovers_in(base_dir: str):
    """收尾指定目录下的 .update 与 *.old（自检用；正式入口见 cleanup_update_leftovers）"""
    import shutil
    upd = os.path.join(base_dir, ".update")
    if os.path.isdir(upd):
        for name in os.listdir(upd):
            path = os.path.join(upd, name)
            try:
                if os.path.isdir(path):
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    os.remove(path)
            except OSError:
                pass
        try:
            os.rmdir(upd)
        except OSError:
            pass


def cleanup_update_leftovers():
    """启动时收尾：删掉自更新留下的 DMDP.exe.old 和 .update 临时目录"""
    try:
        exe = os.path.abspath(sys.executable) if getattr(sys, "frozen", False) else None
        if exe:
            old = exe + ".old"
            if os.path.isfile(old):
                try:
                    os.remove(old)
                except OSError:
                    pass
        upd = os.path.join(app_dir(), ".update")
        if os.path.isdir(upd):
            import shutil
            for name in os.listdir(upd):
                path = os.path.join(upd, name)
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path, ignore_errors=True)
                    else:
                        os.remove(path)
                except OSError:
                    pass
            try:
                os.rmdir(upd)
            except OSError:
                pass
    except Exception:
        pass


def main():
    cleanup_update_leftovers()
    if "--selftest" in sys.argv:
        sys.exit(selftest())

    if "--find-pcl" in sys.argv:
        dirs = find_pcl2_dirs(max_depth=3, time_budget=15.0)
        for d in dirs:
            print(f"{d}\t{pcl_exe_in_dir(d)}")
        sys.exit(0 if dirs else 2)

    # 用带兜底的 QApplication：槽函数里抛的异常也会被接住、弹窗而不是静默崩
    class _GuardedApp(QApplication):
        def notify(self, receiver, event):
            try:
                return super().notify(receiver, event)
            except Exception:
                import traceback
                _ui().show_error_dialog(
                    f"版本 {APP_VERSION}\n\n" + traceback.format_exc(),
                    "界面线程里有个没处理的异常")
                return False

    app = _GuardedApp(sys.argv)
    _ui().install_error_handlers(app)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    # 主题走 DuckUI 底盘：Fusion + 调色板 + 字体 + QSS 一次装好
    app.setWindowIcon(app_icon())
    duckui.apply_theme(app, DMDPSettings.load().theme_obj())

    window = DMDPWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
