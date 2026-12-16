"""设计令牌与全局样式。

三件事：
1. Palette —— 纯颜色，换皮肤只需新增一个实例；
2. Theme   —— 颜色 + 尺度（圆角/间距/字号/窗口结构尺寸）；
3. apply_theme() —— 一次性把 QPalette、字体、QSS 装到 QApplication，
   并广播给所有自绘控件（theme_hub），避免切主题后图标不跟着变色。
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from PyQt6.QtCore import QObject, pyqtSignal


# --------------------------------------------------------------------------- 调色板
@dataclass(frozen=True)
class Palette:
    bg: str
    surface: str
    surface_alt: str
    border: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_press: str
    on_accent: str
    danger: str
    success: str
    info: str
    shadow: str
    is_dark: bool = True


DARK = Palette(
    bg="#141619",
    surface="#1A1D22",
    surface_alt="#23272E",
    border="#2C313A",
    text="#EAEDF3",
    text_muted="#929BA8",
    accent="#F5C542",
    accent_hover="#FFD666",
    accent_press="#DCA92B",
    on_accent="#1A1710",
    danger="#F2706A",
    success="#5EC98D",
    info="#6AA9F5",
    shadow="#000000",
    is_dark=True,
)

LIGHT = Palette(
    bg="#EEF0F4",
    surface="#FFFFFF",
    surface_alt="#F2F4F8",
    border="#DFE3EA",
    text="#1E2228",
    text_muted="#6B7480",
    accent="#F2C230",
    accent_hover="#FFD44A",
    accent_press="#D9A81F",
    on_accent="#241C05",
    danger="#D7413A",
    success="#2F9A62",
    info="#2F6FDB",
    shadow="#8A8F99",
    is_dark=False,
)

MIDNIGHT = replace(
    DARK, bg="#0C0E11", surface="#14171B", surface_alt="#1C2026",
    border="#262B33", accent="#FFCB3D",
)

PALETTES = {"dark": DARK, "light": LIGHT, "midnight": MIDNIGHT}


def tune(p: Palette, **overrides) -> Palette:
    """在现有皮肤上微调个别颜色：tune(DARK, accent="#7BD88F")。"""
    return replace(p, **overrides)


# --------------------------------------------------------------------------- 主题
@dataclass(frozen=True)
class Theme:
    palette: Palette = DARK
    fs: int = 13              # 正文字号，其余字号按它推导
    radius_sm: int = 8
    radius: int = 12
    radius_lg: int = 16
    gap: int = 12
    pad: int = 18
    titlebar_h: int = 48
    sidebar_w: int = 204
    shadow: int = 26          # 窗口外阴影半径，同时是缩放热区宽度
    fonts: tuple[str, ...] = (
        "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", "sans-serif",
    )
    mono_fonts: tuple[str, ...] = ("Cascadia Mono", "Consolas", "SF Mono", "monospace")

    @property
    def fs_small(self) -> int:
        return max(10, self.fs - 1)

    @property
    def fs_h1(self) -> int:
        return self.fs + 9

    @property
    def fs_h2(self) -> int:
        return self.fs + 2

    def with_palette(self, palette: Palette) -> "Theme":
        return replace(self, palette=palette)

    def with_(self, **overrides) -> "Theme":
        return replace(self, **overrides)


DEFAULT_THEME = Theme()


# --------------------------------------------------------------------------- 主题广播
class _ThemeHub(QObject):
    """全局主题信号总线。自绘控件订阅它，切主题时自动重绘。"""

    changed = pyqtSignal(object)  # Theme


_HUB: _ThemeHub | None = None
_CURRENT: Theme = DEFAULT_THEME


def theme_hub() -> _ThemeHub:
    global _HUB
    if _HUB is None:
        _HUB = _ThemeHub()
    return _HUB


def current_theme() -> Theme:
    return _CURRENT


# --------------------------------------------------------------------------- QSS
def build_qss(t: Theme) -> str:
    p = t.palette
    r, rs, rl = t.radius, t.radius_sm, t.radius_lg
    fs, fss = t.fs, t.fs_small
    font = ", ".join(f'"{f}"' for f in t.fonts)
    mono = ", ".join(f'"{f}"' for f in t.mono_fonts)

    return f"""
/* ---------------------------------------------------------------- 基础 */
* {{
    font-family: {font};
    font-size: {fs}px;
    color: {p.text};
    outline: none;
}}
QWidget {{ background: transparent; }}
QToolTip {{
    background: {p.surface_alt}; color: {p.text};
    border: 1px solid {p.border}; border-radius: {rs}px; padding: 5px 8px;
}}

/* ---------------------------------------------------------------- 窗口 */
QFrame#duckFrame {{
    background: {p.bg};
    border: 1px solid {p.border};
    border-radius: {rl}px;
}}
QFrame#duckFrame[maximized="true"] {{ border-radius: 0px; border: none; }}
QFrame#titleBar {{ background: transparent; border: none; }}
QLabel#titleText {{ font-size: {fs}px; font-weight: 600; }}
QLabel#titleSub  {{ font-size: {fss}px; color: {p.text_muted}; }}

QToolButton#winBtn {{
    background: transparent; border: none; border-radius: {rs}px; padding: 0px;
}}
QToolButton#winBtn:hover {{ background: {p.surface_alt}; }}
QToolButton#winClose:hover {{ background: {p.danger}; }}

/* ---------------------------------------------------------------- 文字 */
QLabel[role="h1"]    {{ font-size: {t.fs_h1}px; font-weight: 700; }}
QLabel[role="h2"]    {{ font-size: {t.fs_h2}px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {p.text_muted}; }}
QLabel[role="small"] {{ font-size: {fss}px; color: {p.text_muted}; }}
QLabel[role="mono"]  {{ font-family: {mono}; font-size: {fss}px; color: {p.text_muted}; }}
QLabel[role="accent"] {{ color: {p.accent}; }}
QLabel[role="stat"]  {{ font-size: {t.fs + 11}px; font-weight: 700; }}

/* ---------------------------------------------------------------- 按钮 */
QPushButton {{
    background: {p.surface_alt}; color: {p.text};
    border: 1px solid {p.border}; border-radius: {rs}px;
    padding: 7px 16px; font-weight: 500;
}}
QPushButton:hover  {{ border-color: {p.accent}; }}
QPushButton:pressed {{ background: {p.surface}; }}
QPushButton:disabled {{ color: {p.text_muted}; border-color: {p.border}; background: {p.surface_alt}; }}

QPushButton[variant="primary"] {{
    background: {p.accent}; color: {p.on_accent}; border: 1px solid {p.accent}; font-weight: 600;
}}
QPushButton[variant="primary"]:hover   {{ background: {p.accent_hover}; border-color: {p.accent_hover}; }}
QPushButton[variant="primary"]:pressed {{ background: {p.accent_press}; border-color: {p.accent_press}; }}

QPushButton[variant="ghost"] {{ background: transparent; }}
QPushButton[variant="ghost"]:hover {{ border-color: {p.accent}; color: {p.accent}; }}

QPushButton[variant="danger"] {{ background: transparent; border-color: {p.danger}; color: {p.danger}; }}
QPushButton[variant="danger"]:hover {{ background: {p.danger}; color: #FFFFFF; }}

QPushButton[variant="link"] {{
    background: transparent; border: none; padding: 4px 2px; color: {p.accent};
}}
QPushButton[variant="link"]:hover {{ color: {p.accent_hover}; }}

/* ---------------------------------------------------------------- 卡片 */
QFrame#card {{
    background: {p.surface}; border: 1px solid {p.border}; border-radius: {r}px;
}}
QFrame#cardInner {{
    background: {p.surface_alt}; border: 1px solid transparent; border-radius: {rs}px;
}}
QFrame#divider {{ background: {p.border}; border: none; }}

/* ---------------------------------------------------------------- 输入 */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: {rs}px;
    padding: 7px 10px;
    selection-background-color: {p.accent}; selection-color: {p.on_accent};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QComboBox:focus, QSpinBox:focus {{ border-color: {p.accent}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {p.text_muted}; }}
QComboBox {{ padding-right: 26px; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView::item {{ min-height: 26px; padding: 2px 8px; }}
QComboBox QAbstractItemView {{
    background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: {rs}px;
    padding: 4px; selection-background-color: {p.accent}; selection-color: {p.on_accent};
}}

/* ---------------------------------------------------------------- 进度 */
QProgressBar {{
    background: {p.surface_alt}; border: none; border-radius: 4px;
    max-height: 8px; min-height: 8px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 4px; }}

/* ---------------------------------------------------------------- 表格 */
QTableView {{
    background: {p.surface}; alternate-background-color: {p.surface_alt};
    border: 1px solid {p.border}; border-radius: {r}px;
    gridline-color: transparent; selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
QTableView::item {{ padding: 7px 10px; border: none; }}
QHeaderView::section {{
    background: transparent; color: {p.text_muted};
    border: none; border-bottom: 1px solid {p.border};
    padding: 8px 10px; font-weight: 600;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

/* ---------------------------------------------------------------- 滚动 */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {p.border}; border-radius: 3px; }}
QScrollBar::handle:hover {{ background: {p.text_muted}; }}
QScrollBar::handle:vertical {{ min-height: 32px; }}
QScrollBar::handle:horizontal {{ min-width: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; height: 0px; width: 0px; }}

/* ---------------------------------------------------------------- 菜单 */
QMenu {{
    background: {p.surface_alt}; border: 1px solid {p.border};
    border-radius: {rs}px; padding: 6px;
}}
QMenu::item {{ padding: 7px 22px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
QMenu::separator {{ height: 1px; background: {p.border}; margin: 4px 8px; }}
"""


# --------------------------------------------------------------------------- 装配
def apply_theme(app, theme: Theme = DEFAULT_THEME) -> Theme:
    """把主题装到 QApplication：Fusion + QPalette + 字体 + QSS，然后广播。"""
    global _CURRENT
    from PyQt6.QtGui import QColor, QFont, QPalette

    p = theme.palette
    app.setStyle("Fusion")  # 统一各平台原生控件行为，QSS 才好覆盖

    qp = QPalette()
    c = QColor
    qp.setColor(QPalette.ColorRole.Window, c(p.bg))
    qp.setColor(QPalette.ColorRole.WindowText, c(p.text))
    qp.setColor(QPalette.ColorRole.Base, c(p.surface_alt))
    qp.setColor(QPalette.ColorRole.AlternateBase, c(p.surface))
    qp.setColor(QPalette.ColorRole.Text, c(p.text))
    qp.setColor(QPalette.ColorRole.Button, c(p.surface_alt))
    qp.setColor(QPalette.ColorRole.ButtonText, c(p.text))
    qp.setColor(QPalette.ColorRole.Highlight, c(p.accent))
    qp.setColor(QPalette.ColorRole.HighlightedText, c(p.on_accent))
    qp.setColor(QPalette.ColorRole.ToolTipBase, c(p.surface_alt))
    qp.setColor(QPalette.ColorRole.ToolTipText, c(p.text))
    qp.setColor(QPalette.ColorRole.PlaceholderText, c(p.text_muted))
    qp.setColor(QPalette.ColorRole.Mid, c(p.border))
    app.setPalette(qp)

    f = QFont()
    f.setFamilies(list(theme.fonts))
    f.setPixelSize(theme.fs)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(f)

    app.setStyleSheet(build_qss(theme))

    _CURRENT = theme
    theme_hub().changed.emit(theme)
    return theme