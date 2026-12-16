"""DuckUI —— 自用 PyQt6 底盘。

    from duckui import DARK, DuckWindow, Theme, apply_theme

    apply_theme(app, Theme(palette=DARK))
    win = DuckWindow("MyApp")
    win.add_page("home", MyPage(), "总览", icon="grid")
    win.show()
"""
from . import icons
from .theme import (
    DARK, DEFAULT_THEME, LIGHT, MIDNIGHT, PALETTES, Palette, Theme, apply_theme,
    build_qss, current_theme, theme_hub, tune,
)
from .widgets import (
    Badge, Divider, DuckButton, DuckCard, DuckComboBox, DuckPage, DuckSwitch, DuckToast,
    IconButton, NavItem, NavSidebar, PageStack, SettingRow, StatRow, Themed,
    WindowButton, hrow, label, repolish, spacer, vcol,
)
from .window import DuckWindow, TitleBar

__all__ = [
    "icons",
    "DARK", "LIGHT", "MIDNIGHT", "PALETTES", "DEFAULT_THEME",
    "Palette", "Theme", "apply_theme", "build_qss", "current_theme", "theme_hub", "tune",
    "DuckWindow", "TitleBar",
    "DuckButton", "IconButton", "WindowButton",
    "DuckCard", "Divider", "StatRow", "SettingRow", "Badge", "label",
    "hrow", "vcol", "spacer",
    "NavSidebar", "NavItem", "DuckPage", "PageStack",
    "DuckSwitch", "DuckToast", "DuckComboBox", "Themed", "repolish",
]

__version__ = "0.2.0"