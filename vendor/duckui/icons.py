"""矢量图标：全部用 QPainter 在 24×24 坐标系里画，按设备像素比渲染。

不引外部资源、不依赖 emoji 字体，缩放和高分屏都清晰；颜色随主题传入，
切主题时重新渲染即可。
"""
from __future__ import annotations

import math
from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

UNITS = 24.0
_DRAWERS: dict[str, Callable[[QPainter], None]] = {}


def _drawer(name: str):
    def deco(fn: Callable[[QPainter], None]):
        _DRAWERS[name] = fn
        return fn

    return deco


# --------------------------------------------------------------------------- 图标
@_drawer("grid")
def _grid(p: QPainter) -> None:
    for x, y in ((4, 4), (14, 4), (4, 14), (14, 14)):
        p.drawRoundedRect(QRectF(x, y, 6, 6), 1.6, 1.6)


@_drawer("layers")
def _layers(p: QPainter) -> None:
    for dy, alpha in ((0, 1.0), (6.2, 0.55), (12.4, 0.3)):
        p.setOpacity(alpha)
        path = QPainterPath(QPointF(12, 3.6 + dy))
        path.lineTo(20, 7.6 + dy)
        path.lineTo(12, 11.6 + dy)
        path.lineTo(4, 7.6 + dy)
        path.closeSubpath()
        p.drawPath(path)
    p.setOpacity(1.0)


@_drawer("download")
def _download(p: QPainter) -> None:
    p.drawLine(QPointF(12, 3.5), QPointF(12, 15))
    p.drawPolyline([QPointF(7.5, 10.5), QPointF(12, 15), QPointF(16.5, 10.5)])
    p.drawPolyline([QPointF(4.5, 16.5), QPointF(4.5, 20), QPointF(19.5, 20), QPointF(19.5, 16.5)])


@_drawer("settings")
def _settings(p: QPainter) -> None:
    for y, knob in ((6.5, 9.0), (12.0, 15.5), (17.5, 8.5)):
        p.drawLine(QPointF(4, y), QPointF(20, y))
        p.setBrush(p.pen().color())
        p.drawEllipse(QPointF(knob, y), 2.2, 2.2)
        p.setBrush(Qt.BrushStyle.NoBrush)


@_drawer("sun")
def _sun(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 4.0, 4.0)
    for i in range(8):
        a = math.radians(i * 45)
        dx, dy = math.cos(a), math.sin(a)
        p.drawLine(QPointF(12 + dx * 7.0, 12 + dy * 7.0),
                   QPointF(12 + dx * 9.2, 12 + dy * 9.2))


@_drawer("moon")
def _moon(p: QPainter) -> None:
    main = QPainterPath()
    main.addEllipse(QRectF(3.5, 3.0, 16.0, 16.0))
    bite = QPainterPath()
    bite.addEllipse(QRectF(9.5, 1.0, 16.0, 16.0))
    p.fillPath(main.subtracted(bite), p.pen().color())


@_drawer("check")
def _check(p: QPainter) -> None:
    p.drawPolyline([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 6.5)])


@_drawer("info")
def _info(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 8.0), 1.1, 1.1)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(12, 11.2), QPointF(12, 16.6))


@_drawer("warn")
def _warn(p: QPainter) -> None:
    path = QPainterPath(QPointF(12, 3.5))
    path.lineTo(21, 19.5)
    path.lineTo(3, 19.5)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(12, 9.5), QPointF(12, 14.0))
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 16.8), 1.0, 1.0)
    p.setBrush(Qt.BrushStyle.NoBrush)


@_drawer("close")
def _close(p: QPainter) -> None:
    p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
    p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))


@_drawer("min")
def _min(p: QPainter) -> None:
    p.drawLine(QPointF(5.5, 12), QPointF(18.5, 12))


@_drawer("max")
def _max(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(5.5, 5.5, 13, 13), 2.0, 2.0)


@_drawer("restore")
def _restore(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(4.5, 8.5, 11, 11), 2.0, 2.0)
    path = QPainterPath(QPointF(8.0, 8.5))
    path.lineTo(8.0, 5.5)
    path.quadTo(8.0, 4.5, 9.0, 4.5)
    path.lineTo(18.0, 4.5)
    path.quadTo(19.5, 4.5, 19.5, 6.0)
    path.lineTo(19.5, 15.0)
    path.quadTo(19.5, 16.0, 18.5, 16.0)
    path.lineTo(15.5, 16.0)
    p.drawPath(path)


@_drawer("chevron-right")
def _chevron_right(p: QPainter) -> None:
    p.drawPolyline([QPointF(9.5, 5.5), QPointF(16.0, 12), QPointF(9.5, 18.5)])


@_drawer("chevron-down")
def _chevron_down(p: QPainter) -> None:
    p.drawPolyline([QPointF(5.5, 9.5), QPointF(12, 16.0), QPointF(18.5, 9.5)])


@_drawer("folder")
def _folder(p: QPainter) -> None:
    path = QPainterPath(QPointF(3.5, 7.0))
    path.lineTo(9.0, 7.0)
    path.lineTo(11.0, 9.5)
    path.lineTo(20.5, 9.5)
    path.lineTo(20.5, 18.5)
    path.lineTo(3.5, 18.5)
    path.closeSubpath()
    p.drawPath(path)


@_drawer("refresh")
def _refresh(p: QPainter) -> None:
    p.drawArc(QRectF(4.5, 4.5, 15, 15), 60 * 16, 270 * 16)
    p.drawPolyline([QPointF(17.2, 3.0), QPointF(18.4, 9.0), QPointF(12.6, 8.2)])


@_drawer("search")
def _search(p: QPainter) -> None:
    p.drawEllipse(QPointF(10.5, 10.5), 6.0, 6.0)
    p.drawLine(QPointF(15.0, 15.0), QPointF(20.0, 20.0))


@_drawer("trash")
def _trash(p: QPainter) -> None:
    p.drawLine(QPointF(4.5, 7.0), QPointF(19.5, 7.0))
    p.drawLine(QPointF(9.5, 7.0), QPointF(9.5, 4.5))
    p.drawLine(QPointF(14.5, 7.0), QPointF(14.5, 4.5))
    p.drawPolyline([QPointF(6.5, 7.0), QPointF(7.5, 20.0), QPointF(16.5, 20.0), QPointF(17.5, 7.0)])
    p.drawLine(QPointF(10.8, 11.0), QPointF(10.8, 16.5))
    p.drawLine(QPointF(13.2, 11.0), QPointF(13.2, 16.5))


@_drawer("plus")
def _plus(p: QPainter) -> None:
    p.drawLine(QPointF(12, 5), QPointF(12, 19))
    p.drawLine(QPointF(5, 12), QPointF(19, 12))


@_drawer("play")
def _play(p: QPainter) -> None:
    path = QPainterPath(QPointF(7.5, 4.8))
    path.lineTo(18.5, 12.0)
    path.lineTo(7.5, 19.2)
    path.closeSubpath()
    p.fillPath(path, p.pen().color())


@_drawer("pause")
def _pause(p: QPainter) -> None:
    p.setBrush(p.pen().color())
    p.drawRoundedRect(QRectF(7.5, 5.0, 3.4, 14.0), 1.2, 1.2)
    p.drawRoundedRect(QRectF(13.1, 5.0, 3.4, 14.0), 1.2, 1.2)
    p.setBrush(Qt.BrushStyle.NoBrush)


@_drawer("power")
def _power(p: QPainter) -> None:
    p.drawArc(QRectF(4.5, 5.0, 15, 15), 55 * 16, 250 * 16)
    p.drawLine(QPointF(12, 3.5), QPointF(12, 10.0))


@_drawer("user")
def _user(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 8.5), 4.0, 4.0)
    path = QPainterPath(QPointF(4.8, 20.0))
    path.quadTo(6.0, 14.5, 12.0, 14.5)
    path.quadTo(18.0, 14.5, 19.2, 20.0)
    p.drawPath(path)


@_drawer("bell")
def _bell(p: QPainter) -> None:
    path = QPainterPath(QPointF(6.0, 16.5))
    path.lineTo(6.0, 11.0)
    path.quadTo(6.0, 5.5, 12.0, 5.5)
    path.quadTo(18.0, 5.5, 18.0, 11.0)
    path.lineTo(18.0, 16.5)
    p.drawPath(path)
    p.drawLine(QPointF(4.5, 16.5), QPointF(19.5, 16.5))
    p.drawArc(QRectF(9.8, 16.5, 4.4, 4.0), 200 * 16, 140 * 16)


ICON_NAMES = tuple(sorted(_DRAWERS))


# --------------------------------------------------------------------------- 渲染
def pixmap(name: str, color: str | QColor, size: int = 18, stroke: float = 1.7,
           dpr: float = 2.0) -> QPixmap:
    """把图标渲染成 QPixmap（带 DPR，高分屏不糊）。"""
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(px / UNITS, px / UNITS)
    pen = QPen(QColor(color))
    pen.setWidthF(stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    drawer = _DRAWERS.get(name)
    if drawer is not None:
        drawer(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name: str, color: str | QColor, size: int = 18, stroke: float = 1.7,
         dpr: float = 2.0) -> QIcon:
    return QIcon(pixmap(name, color, size, stroke, dpr))


# --------------------------------------------------------------------------- 品牌标
def paint_duck(p: QPainter, rect: QRectF, accent: str | QColor, on_accent: str | QColor,
               radius: float | None = None) -> None:
    """在 rect 里画 DuckUI 标记：黄底圆角块 + 剪影鸭头。"""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(accent))
    rr = radius if radius is not None else rect.width() * 0.3
    p.drawRoundedRect(rect, rr, rr)

    s = rect.width() * 0.78 / UNITS
    p.translate(rect.center())
    p.scale(s, s)
    p.translate(-12, -12)

    col = QColor(on_accent)
    body = QPainterPath()
    body.addEllipse(QRectF(3.0, 10.4, 14.6, 9.6))
    tail = QPainterPath(QPointF(5.4, 12.8))
    tail.lineTo(2.2, 7.6)
    tail.lineTo(8.2, 10.8)
    tail.closeSubpath()
    head = QPainterPath()
    head.addEllipse(QRectF(12.2, 4.0, 8.0, 8.0))
    beak = QPainterPath(QPointF(19.2, 7.8))
    beak.lineTo(23.4, 9.1)
    beak.lineTo(19.2, 10.4)
    beak.closeSubpath()
    p.fillPath(body.united(tail).united(head).united(beak), col)

    p.setBrush(QColor(accent))
    p.drawEllipse(QPointF(17.2, 7.7), 0.85, 0.85)
    p.restore()


def logo(size: int = 28, accent: str = "#F5C542", on_accent: str = "#1A1710",
         dpr: float = 2.0) -> QPixmap:
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.scale(px / size, px / size)
    paint_duck(p, QRectF(0, 0, size, size), accent, on_accent)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm