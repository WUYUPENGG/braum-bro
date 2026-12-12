"""英雄联盟主题选取框矢量渲染器（PySide6 QPainter）。

为局内商店装备框选（ShopLayer）与海克斯三选一 OCR 标注框（BadgeLayer）提供多套
LoL 宇宙主题矢量风格与轻量动态特效：
- prismatic（棱彩圣殿 · 默认）：悬浮能量爪 + 虹彩流光环绕 + 斜向镜面扫光
- hextech（海克斯精工）：暗金八角切角双层框 + 四角铆钉 + 顶心棱钻 + 沿边鎏金流光
- freljord（极地霜刻）：嚎哭深渊冰棱尖刺护角 + 极光流动 + 星芒冰晶闪点
- tactical（战术战徽）：源计划断边重甲准星 + 脉冲微缩 + 左侧胜率刻度条
- classic（极简经典）：原始单线圆角磨砂卡片

设计红线：
1. 商店选取框严格只绘制装备图标外围边框与底部标签，中心图标区域零遮罩/零覆盖，
   保证 ItemIconBank 持续稳定识别。
2. 所有动效通过单一 phase ∈ [0, 1) 驱动；开启低配省电模式或静态渲染时传
   animated=False，自动退化为零额外 CPU 占用的静态精雕边框。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

FRAME_STYLES: tuple[tuple[str, str], ...] = (
    ("prismatic", "棱彩圣殿（默认 · 双星环流）"),
    ("hextech", "海克斯精工（羽翼冠冕）"),
    ("freljord", "极地霜刻（冰棱护角 · 星芒）"),
    ("tactical", "战术战徽（瞬时锁定）"),
    ("classic", "极简经典（单线磨砂）"),
)

VALID_FRAME_STYLES: frozenset[str] = frozenset(code for code, _ in FRAME_STYLES)
DEFAULT_FRAME_STYLE = "prismatic"


def normalize_frame_style(style: object) -> str:
    s = str(style or "").strip().lower()
    return s if s in VALID_FRAME_STYLES else DEFAULT_FRAME_STYLE


def _rgba(c: QColor, alpha: int) -> QColor:
    return QColor(c.red(), c.green(), c.blue(), max(0, min(255, int(alpha))))


def _chamfer_path(rect: QRectF, cut: float) -> QPainterPath:
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    c = max(1.0, min(cut, w * 0.35, h * 0.35))
    path = QPainterPath()
    path.moveTo(x + c, y)
    path.lineTo(x + w - c, y)
    path.lineTo(x + w, y + c)
    path.lineTo(x + w, y + h - c)
    path.lineTo(x + w - c, y + h)
    path.lineTo(x + c, y + h)
    path.lineTo(x, y + h - c)
    path.lineTo(x, y + c)
    path.closeSubpath()
    return path


def _diamond_path(cx: float, cy: float, rx: float, ry: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(cx, cy - ry)
    path.lineTo(cx + rx, cy)
    path.lineTo(cx, cy + ry)
    path.lineTo(cx - rx, cy)
    path.closeSubpath()
    return path


def _perimeter_point(rect: QRectF, t: float) -> QPointF:
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    perim = 2.0 * (w + h)
    if perim <= 0:
        return QPointF(x, y)
    d = (t % 1.0) * perim
    if d < w:
        return QPointF(x + d, y)
    d -= w
    if d < h:
        return QPointF(x + w, y + d)
    d -= h
    if d < w:
        return QPointF(x + w - d, y + h)
    d -= w
    return QPointF(x, y + h - d)


def _prismatic_gradient(rect: QRectF, base_color: QColor, phase: float, iridescent: bool) -> QLinearGradient:
    angle = phase * math.tau
    cx, cy = rect.center().x(), rect.center().y()
    rx, ry = rect.width() * 0.68, rect.height() * 0.68
    dx, dy = math.cos(angle) * rx, math.sin(angle) * ry
    grad = QLinearGradient(cx + dx, cy + dy, cx - dx, cy - dy)
    if iridescent:
        grad.setColorAt(0.0, QColor(253, 224, 71))   # 棱彩金
        grad.setColorAt(0.34, base_color)            # 推荐主色（绿/紫/琥珀）
        grad.setColorAt(0.68, QColor(56, 189, 248))  # 海克斯青
        grad.setColorAt(1.0, QColor(232, 121, 249))  # 棱彩洋红
    else:
        grad.setColorAt(0.0, QColor(240, 246, 255))
        grad.setColorAt(0.5, base_color)
        grad.setColorAt(1.0, _rgba(base_color, 155))
    return grad


def _draw_corner_claw(p: QPainter, cx: float, cy: float, dx: float, dy: float, arm: float, bevel: float = 3.0) -> None:
    path = QPainterPath()
    path.moveTo(cx + dx * arm, cy)
    path.lineTo(cx + dx * bevel, cy)
    path.lineTo(cx, cy + dy * bevel)
    path.lineTo(cx, cy + dy * arm)
    p.drawPath(path)


def _paint_classic_glass(
    p: QPainter,
    rect: QRect,
    *,
    radius: int = 8,
    border_color: QColor | None = None,
    border_width: float = 1.0,
    alpha: int = 228,
    glow: bool = False,
) -> None:
    if glow and border_color is not None:
        glow_col = _rgba(border_color, 58)
        p.setPen(QPen(glow_col, 4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), radius + 1, radius + 1)

    grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
    grad.setColorAt(0.0, QColor(22, 29, 44, min(250, alpha)))
    grad.setColorAt(1.0, QColor(10, 14, 22, min(255, alpha + 16)))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(rect, radius, radius)

    if rect.width() > 24 and rect.height() > 16:
        p.setPen(QPen(QColor(255, 255, 255, 42), 1))
        p.drawLine(rect.left() + radius, rect.top() + 1, rect.right() - radius, rect.top() + 1)

    if border_color is not None and border_width > 0:
        p.setPen(QPen(border_color, border_width))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)


# ---------------------------------------------------------------------------
# 商店装备选取框 & 底部铭牌（图标中心 100% 透明不遮挡）
# ---------------------------------------------------------------------------

SHOP_CYCLE_SECONDS = 2.4
LOCK_SECONDS = 0.68


def _flare(p: QPainter, point: QPointF, color: QColor, size: float) -> None:
    p.save()
    p.translate(point)
    p.scale(size, size)
    halo = QRadialGradient(0, 0, 1.75)
    halo.setColorAt(0, QColor(255, 255, 255, 235))
    halo.setColorAt(0.3, _rgba(color, 156))
    halo.setColorAt(1, _rgba(color, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(), 1.75, 1.75)
    star = QPainterPath(QPointF(0, -1))
    star.cubicTo(0.1, -0.13, 0.13, -0.1, 1, 0)
    star.cubicTo(0.13, 0.1, 0.1, 0.13, 0, 1)
    star.cubicTo(-0.1, 0.13, -0.13, 0.1, -1, 0)
    star.cubicTo(-0.13, -0.1, -0.1, -0.13, 0, -1)
    p.fillPath(star, QColor(248, 255, 255))
    p.restore()


def _paint_orbit(p: QPainter, rect: QRectF, color: QColor, phase: float) -> None:
    side = min(rect.width(), rect.height())
    radius = side / 6
    scale = min(1.6, side / 30)
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    path.setCachingEnabled(True)
    center = rect.center()
    # Locate the stars by distance, keeping their speed constant across rounded corners.
    head = path.pointAtPercent(path.percentAtLength(phase * path.length()))
    angle = math.degrees(math.atan2(center.y() - head.y(), head.x() - center.x()))
    # Qt sweeps counterclockwise from the head. Duplicate the falloff half a turn away.
    tail = QConicalGradient(center, angle)
    core = QConicalGradient(center, angle)
    for offset in (0.0, 0.5):
        for pos, alpha in ((0, 255), (0.07, 224), (0.17, 110), (0.26, 26),
                           (0.33, 0), (0.45, 0), (0.48, 144), (0.5, 255)):
            tail.setColorAt(offset + pos, _rgba(color, alpha))
        for pos, alpha in ((0, 255), (0.06, 173), (0.15, 0), (0.48, 0), (0.5, 255)):
            core.setColorAt(offset + pos, QColor(245, 255, 255, alpha))

    p.strokePath(path, QPen(QColor(0, 18, 29, 215), 2.4))
    p.strokePath(path, QPen(_rgba(color, 228), max(1.4, 1.15 * scale)))
    # Layer complete strokes so individual line caps never break the trail.
    base_opacity = p.opacity()
    for width, opacity in ((6.3, 0.045), (5.1, 0.07), (4.1, 0.11), (3.2, 0.18),
                           (2.55, 0.29), (1.9, 0.75)):
        p.setOpacity(base_opacity * opacity)
        p.strokePath(path, QPen(tail, width * scale))
    p.setOpacity(base_opacity)
    p.strokePath(path, QPen(core, 1.05 * scale))
    pulse = 0.15 * math.sin(phase * math.tau)
    _flare(p, head, color, (2.45 + pulse) * scale)
    _flare(p, center * 2 - head, color, (2.45 - pulse) * scale)


def _paint_crown(p: QPainter, rect: QRectF, color: QColor, phase: float) -> None:
    p.translate(rect.center())
    p.scale(rect.width() / 30, rect.height() / 30)
    breath = 0.5 - 0.5 * math.cos(phase * math.tau)
    metal = QLinearGradient(0, -18, 0, 15)
    gold = QColor(255, 233, 172)
    for pos, shade in ((0, gold), (0.14, color), (0.5, color.darker(143)), (0.85, color), (1, gold)):
        metal.setColorAt(pos, shade)
    path = _chamfer_path(QRectF(-15, -15, 30, 30), 3.5)
    p.strokePath(path, QPen(_rgba(color, 66), 3.4))
    p.strokePath(path, QPen(metal, 1.6))
    for direction in (-1, 1):
        p.save()
        p.scale(direction, 1)
        wing = QPainterPath()
        for points in (
            [(1, -15), (16, -17 - breath), (11, -14), (5, -14)],
            [(13.5, -11), (18 + breath, -15), (15, -4)],
            [(14.5, -5), (17.5, -9 + breath), (15, 1)],
            [(15, 6), (16, 11), (11, 16), (6, 15), (12, 13)],
        ):
            wing.moveTo(*points[0])
            for point in points[1:]:
                wing.lineTo(*point)
            wing.closeSubpath()
        p.fillPath(wing, metal)
        p.restore()
    stone = QPointF(0, -15 - 0.7 * breath)
    gem = _diamond_path(stone.x(), stone.y(), 3.5, 3.1)
    p.fillPath(gem, color.darker(125))
    p.strokePath(gem, QPen(gold, 0.8))
    _flare(p, stone, color, 1.1 + breath)


def _paint_lock(p: QPainter, rect: QRectF, color: QColor, progress: float) -> None:
    u = 1 - (1 - progress) ** 3
    pulse = math.exp(-(((progress - 0.46) / 0.26) ** 2))
    outer = 1.95 * (1 - u) - 0.56 * math.sin(math.pi * u) ** 2
    p.translate(rect.center())
    p.scale(rect.width() / 30, rect.height() / 30)
    path = _chamfer_path(QRectF(-15, -15, 30, 30), 3)
    p.strokePath(path, QPen(_rgba(color, 145), 0.75))
    p.strokePath(path, QPen(QColor(255, 255, 255, int(245 * pulse)), 1.4))
    for _ in range(4):
        corner = QPainterPath()
        edge = 15 + outer
        arm = 3.5 + 5 * u
        corner.moveTo(edge - arm, edge)
        corner.lineTo(edge - 3, edge)
        corner.lineTo(edge, edge - 3)
        corner.lineTo(edge, edge - arm)
        for shade, width in ((_rgba(color, 75), 3.2), (color, 2), (QColor(230, 255, 255, 165), 0.7)):
            p.strokePath(corner, QPen(shade, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        marker = QPainterPath(QPointF(15, -2))
        marker.lineTo(13, 0)
        marker.lineTo(15, 2)
        p.fillPath(marker, color)
        p.rotate(90)


def paint_shop_slot_frame(
    p: QPainter,
    frame: QRect,
    border: QColor,
    *,
    style: str = DEFAULT_FRAME_STYLE,
    hot: bool = False,
    iridescent: bool = False,
    owned: bool = False,
    phase: float = 0.0,
    animated: bool = True,
) -> None:
    """绘制商店装备外框；严格不填充中心，确保 ItemIconBank 读取无干扰。"""
    st = normalize_frame_style(style)
    if frame.isEmpty():
        return
    rf = QRectF(frame)
    p.save()
    p.setBrush(Qt.NoBrush)

    if st == "classic":
        p.setPen(QPen(border, 2.0))
        p.drawRoundedRect(frame, 4, 4)
        p.restore()
        return

    ph = (phase % 1.0) if animated else 0.18
    pulse = (0.5 + 0.5 * math.sin(ph * math.tau)) if animated else 0.72
    arm = max(7.0, min(14.0, min(rf.width(), rf.height()) * 0.23))

    if hot and not owned and st == "prismatic":
        _paint_orbit(p, rf, border.lighter(111) if iridescent else border, ph)
    elif hot and not owned and st == "hextech":
        _paint_crown(p, rf, border, ph)
    elif hot and not owned and st == "tactical":
        _paint_lock(p, rf, border, max(0.0, min(1.0, phase)) if animated else 1.0)
    elif st == "prismatic":
        outer = rf.adjusted(-2.0, -2.0, 2.0, 2.0)
        grad = _prismatic_gradient(outer, border, ph, iridescent=False)
        tether_path = _chamfer_path(rf, 5.0)

        tether_grad = QLinearGradient(rf.topLeft(), rf.bottomRight())
        tether_grad.setColorAt(0.0, border.lighter(118) if not owned else _rgba(border, 170))
        tether_grad.setColorAt(0.5, border if not owned else _rgba(border, 170))
        tether_grad.setColorAt(1.0, border.lighter(110) if not owned else _rgba(border, 160))
        tether_pen = QPen(tether_grad, 1.5)
        tether_pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(tether_pen)
        p.drawPath(tether_path)

        claw_pen = QPen(grad if not owned else _rgba(border, 185), 1.8)
        claw_pen.setCapStyle(Qt.RoundCap)
        claw_pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(claw_pen)
        _draw_corner_claw(p, outer.left(), outer.top(), 1.0, 1.0, arm, 3.0)
        _draw_corner_claw(p, outer.right(), outer.top(), -1.0, 1.0, arm, 3.0)
        _draw_corner_claw(p, outer.right(), outer.bottom(), -1.0, -1.0, arm, 3.0)
        _draw_corner_claw(p, outer.left(), outer.bottom(), 1.0, -1.0, arm, 3.0)

    elif st == "hextech":
        path = _chamfer_path(rf, 6.0)
        grad = QLinearGradient(rf.topLeft(), rf.bottomRight())
        grad.setColorAt(0.0, QColor(240, 230, 210) if not owned else _rgba(border, 180))
        grad.setColorAt(0.35, border)
        grad.setColorAt(0.7, QColor(200, 170, 110))
        grad.setColorAt(1.0, border)
        p.setPen(QPen(grad if not owned else _rgba(border, 170), 1.5))
        p.drawPath(path)

        # 四角黄铜护角
        brass = QPen(QColor(245, 230, 196) if not owned else QColor(147, 197, 253), 2.0)
        brass.setCapStyle(Qt.SquareCap)
        p.setPen(brass)
        br = rf.adjusted(-1.0, -1.0, 1.0, 1.0)
        _draw_corner_claw(p, br.left(), br.top(), 1.0, 1.0, arm * 0.85, 4.5)
        _draw_corner_claw(p, br.right(), br.top(), -1.0, 1.0, arm * 0.85, 4.5)
        _draw_corner_claw(p, br.right(), br.bottom(), -1.0, -1.0, arm * 0.85, 4.5)
        _draw_corner_claw(p, br.left(), br.bottom(), 1.0, -1.0, arm * 0.85, 4.5)

        # 顶心海克斯棱钻
        if not owned:
            cx, ty = rf.center().x(), rf.top()
            p.setPen(QPen(QColor(240, 230, 210), 1.2))
            p.setBrush(QColor(9, 20, 40))
            p.drawPath(_diamond_path(cx, ty, 5.2, 4.2))
            p.setPen(Qt.NoPen)
            p.setBrush(border)
            p.drawPath(_diamond_path(cx, ty, 2.6, 2.0))

    elif st == "freljord":
        path = _chamfer_path(rf, 7.0)
        if hot:
            p.setPen(QPen(_rgba(border, int(52 + 28 * pulse)), 4.5))
            p.drawPath(path)

        shift = (math.sin(ph * math.tau) * 0.25) if animated else 0.0
        ag = QLinearGradient(rf.topLeft(), rf.bottomRight())
        ag.setColorAt(0.0, QColor(224, 242, 254))
        ag.setColorAt(max(0.1, min(0.9, 0.45 + shift)), border)
        ag.setColorAt(1.0, QColor(125, 211, 252) if not owned else _rgba(border, 160))
        p.setPen(QPen(ag, 2.1 if hot else 1.5))
        p.drawPath(path)

        # 四角冰棱尖刺
        for sx, sy, dx, dy in (
            (rf.left() + 1, rf.top() + 1, -1.0, -1.0),
            (rf.right() - 1, rf.top() + 1, 1.0, -1.0),
            (rf.right() - 1, rf.bottom() - 1, 1.0, 1.0),
            (rf.left() + 1, rf.bottom() - 1, -1.0, 1.0),
        ):
            sp = QPainterPath()
            sp.moveTo(sx + dx * 5.5, sy + dy * 5.5)
            sp.lineTo(sx - dx * 1.8, sy + dy * 2.2)
            sp.lineTo(sx - dx * 4.5, sy - dy * 4.5)
            sp.lineTo(sx + dx * 2.2, sy - dy * 1.8)
            sp.closeSubpath()
            p.setPen(QPen(border, 0.9))
            p.setBrush(QColor(224, 242, 254, 220 if not owned else 140))
            p.drawPath(sp)

        # 星芒冰晶闪点
        if hot:
            stars = (
                (rf.left() + rf.width() * 0.22, rf.top() - 1.0, 0.0),
                (rf.right() + 1.0, rf.top() + rf.height() * 0.35, 1.8),
                (rf.left() - 1.0, rf.top() + rf.height() * 0.72, 3.6),
            )
            for sx, sy, off in stars:
                tw = max(0.0, math.sin(ph * math.tau * 1.2 + off)) if animated else 0.8
                if tw < 0.2:
                    continue
                r = 2.0 + tw * 2.8
                p.setPen(QPen(QColor(224, 242, 254, int(240 * tw)), 1.2))
                p.drawLine(QPointF(sx - r, sy), QPointF(sx + r, sy))
                p.drawLine(QPointF(sx, sy - r), QPointF(sx, sy + r))

    elif st == "tactical":
        tr = rf
        p.setPen(QPen(_rgba(border, 55), 1.0, Qt.DashLine))
        p.drawRect(rf)
        arm_pen = QPen(_rgba(border, 185) if owned else border, 1.8)
        arm_pen.setCapStyle(Qt.SquareCap)
        p.setPen(arm_pen)
        _draw_corner_claw(p, tr.left(), tr.top(), 1.0, 1.0, arm, 3.5)
        _draw_corner_claw(p, tr.right(), tr.top(), -1.0, 1.0, arm, 3.5)
        _draw_corner_claw(p, tr.right(), tr.bottom(), -1.0, -1.0, arm, 3.5)
        _draw_corner_claw(p, tr.left(), tr.bottom(), 1.0, -1.0, arm, 3.5)

    p.restore()


def paint_shop_tag_pill(
    p: QPainter,
    rect: QRect,
    border: QColor,
    *,
    style: str = DEFAULT_FRAME_STYLE,
    alpha: int = 218,
    hot: bool = False,
    owned: bool = False,
    phase: float = 0.0,
    animated: bool = True,
) -> None:
    """绘制商店装备底部的标签铭牌。"""
    st = normalize_frame_style(style)
    if st == "classic":
        _paint_classic_glass(
            p,
            rect,
            radius=5,
            border_color=_rgba(border, 145),
            border_width=1.0,
            alpha=alpha,
            glow=False,
        )
        return

    rf = QRectF(rect)
    ph = (phase % 1.0) if animated else 0.18
    p.save()

    bg = QLinearGradient(rf.left(), rf.top(), rf.left(), rf.bottom())
    bg.setColorAt(0.0, QColor(18, 26, 40, min(246, alpha + 12)))
    bg.setColorAt(1.0, QColor(8, 12, 20, min(252, alpha + 22)))

    if st == "prismatic":
        rad = min(9.0, rf.height() * 0.48)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rf, rad, rad)
        outline = _rgba(border, 145) if owned else _rgba(border, 195)
        if not hot and not owned:
            outline = _prismatic_gradient(rf, border, ph, iridescent=False)
        p.setPen(QPen(outline, 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rf.adjusted(0.6, 0.6, -0.6, -0.6), rad, rad)

    elif st == "hextech":
        x, y, w, h = rf.x(), rf.y(), rf.width(), rf.height()
        tip = min(5.0, h * 0.45)
        plaque = QPainterPath()
        plaque.moveTo(x + tip, y)
        plaque.lineTo(x + w - tip, y)
        plaque.lineTo(x + w, y + h / 2.0)
        plaque.lineTo(x + w - tip, y + h)
        plaque.lineTo(x + tip, y + h)
        plaque.lineTo(x, y + h / 2.0)
        plaque.closeSubpath()
        p.setPen(QPen(QColor(200, 170, 110) if not owned else _rgba(border, 145), 1.1))
        p.setBrush(bg)
        p.drawPath(plaque)

    elif st == "freljord":
        path = _chamfer_path(rf, 4.5)
        p.setPen(QPen(_rgba(border, 200 if not owned else 140), 1.1))
        p.setBrush(QColor(10, 22, 36, min(246, alpha + 14)))
        p.drawPath(path)

    elif st == "tactical":
        x, y, w, h = rf.x(), rf.y(), rf.width(), rf.height()
        sl = min(4.0, w * 0.1)
        path = QPainterPath()
        path.moveTo(x + sl, y)
        path.lineTo(x + w, y)
        path.lineTo(x + w - sl, y + h)
        path.lineTo(x, y + h)
        path.closeSubpath()
        p.setPen(QPen(_rgba(border, 165), 1.0))
        p.setBrush(QColor(10, 14, 22, min(248, alpha + 16)))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(border)
        p.drawRect(QRectF(x + sl * 0.5, y + 2.0, 2.5, max(2.0, h - 4.0)))

    p.restore()


# ---------------------------------------------------------------------------
# 海克斯三选一 OCR 标注框（BadgeLayer）
# ---------------------------------------------------------------------------

def paint_augment_badge(
    p: QPainter,
    rect: QRect,
    color: QColor,
    *,
    style: str = DEFAULT_FRAME_STYLE,
    verdict: str = "ok",
    alpha: int = 228,
    phase: float = 0.0,
    animated: bool = True,
) -> None:
    """绘制海克斯三选一卡片上的推荐标注铭牌与主题边框特效。"""
    st = normalize_frame_style(style)
    is_best = verdict == "best"
    is_reroll = verdict in ("reroll", "rerolled_low")

    if st == "classic":
        _paint_classic_glass(
            p,
            rect,
            radius=8,
            border_color=color,
            border_width=2.0 if is_best else 1.2,
            alpha=alpha,
            glow=is_best,
        )
        return

    rf = QRectF(rect)
    ph = (phase % 1.0) if animated else 0.18
    pulse = (0.5 + 0.5 * math.sin(ph * math.tau)) if animated else 0.72
    p.save()

    bg = QLinearGradient(rf.left(), rf.top(), rf.left(), rf.bottom())
    if is_best:
        bg.setColorAt(0.0, QColor(20, 34, 48, min(248, alpha + 14)))
    else:
        bg.setColorAt(0.0, QColor(16, 23, 36, min(242, alpha + 8)))
    bg.setColorAt(1.0, QColor(8, 12, 20, min(252, alpha + 20)))

    if st == "prismatic":
        rad = 10.0
        # 1. 首选外层柔光
        if is_best:
            p.setPen(QPen(_rgba(color, int(54 + 34 * pulse)), 6.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rf.adjusted(-1.0, -1.0, 1.0, 1.0), rad + 1.0, rad + 1.0)

        # 2. 磨砂玻璃底板
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rf, rad, rad)

        # 3. 顶部镜面高光线
        if rf.width() > 28:
            p.setPen(QPen(QColor(255, 255, 255, 52 if is_best else 34), 1.0))
            p.drawLine(QPointF(rf.left() + rad, rf.top() + 1.2), QPointF(rf.right() - rad, rf.top() + 1.2))

        # 4. 首选卡斜向玻璃扫光（Sheen Sweep）
        if is_best and animated:
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(rf, rad, rad)
            p.setClipPath(clip)
            swp = ((ph * 0.85) % 1.75) - 0.35
            sx = rf.left() + swp * (rf.width() + 56.0) - 28.0
            sheen = QLinearGradient(sx, rf.top(), sx + 28.0, rf.bottom())
            sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
            sheen.setColorAt(0.5, QColor(255, 255, 255, 38))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            band = QPainterPath()
            band.moveTo(sx, rf.top())
            band.lineTo(sx + 26.0, rf.top())
            band.lineTo(sx + 8.0, rf.bottom())
            band.lineTo(sx - 18.0, rf.bottom())
            band.closeSubpath()
            p.setPen(Qt.NoPen)
            p.setBrush(sheen)
            p.drawPath(band)
            p.restore()

        # 5. 稳固语义主边框（颜色不随相位漂移，一眼锁定首选/可选/重随）
        frame_grad = QLinearGradient(rf.topLeft(), rf.bottomRight())
        if is_best:
            frame_grad.setColorAt(0.0, QColor(253, 224, 71))   # 棱彩金
            frame_grad.setColorAt(0.5, color.lighter(112))
            frame_grad.setColorAt(1.0, QColor(56, 189, 248))   # 海克斯青
        else:
            frame_grad.setColorAt(0.0, color.lighter(118))
            frame_grad.setColorAt(1.0, _rgba(color, 175))
        p.setPen(QPen(frame_grad, 2.2 if is_best else 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rf.adjusted(0.8, 0.8, -0.8, -0.8), rad, rad)

        # 6. 首选卡四角悬浮能量爪（3px 呼吸缝，微幅呼吸伸缩 + 虹彩流光旋转）
        if is_best:
            grad = _prismatic_gradient(rf, color, ph, iridescent=True)
            breathe = (math.sin(ph * math.tau) * 1.3) if animated else 0.0
            out = rf.adjusted(-3.0 - breathe, -3.0 - breathe, 3.0 + breathe, 3.0 + breathe)
            claw_pen = QPen(grad, 2.2)
            claw_pen.setCapStyle(Qt.RoundCap)
            claw_pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(claw_pen)
            c_arm = 11.0
            _draw_corner_claw(p, out.left(), out.top(), 1.0, 1.0, c_arm, 2.5)
            _draw_corner_claw(p, out.right(), out.top(), -1.0, 1.0, c_arm, 2.5)
            _draw_corner_claw(p, out.right(), out.bottom(), -1.0, -1.0, c_arm, 2.5)
            _draw_corner_claw(p, out.left(), out.bottom(), 1.0, -1.0, c_arm, 2.5)

    elif st == "hextech":
        path = _chamfer_path(rf, 9.0)
        if is_best:
            p.setPen(QPen(_rgba(color, int(52 + 28 * pulse)), 5.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawPath(path)

        stroke_grad = QLinearGradient(rf.topLeft(), rf.bottomRight())
        stroke_grad.setColorAt(0.0, QColor(185, 28, 28) if is_reroll else QColor(240, 230, 210))
        stroke_grad.setColorAt(0.5, color)
        stroke_grad.setColorAt(1.0, QColor(127, 29, 29) if is_reroll else QColor(200, 170, 110))
        p.setPen(QPen(stroke_grad, 2.1 if is_best else 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

        p.setPen(QPen(_rgba(color, 80 if is_best else 42), 0.8))
        p.drawPath(_chamfer_path(rf.adjusted(3.0, 3.0, -3.0, -3.0), 6.0))

        if is_best:
            cx, ty = rf.center().x(), rf.top()
            wing = QPainterPath()
            wing.moveTo(cx - 32.0, ty)
            wing.lineTo(cx - 12.0, ty - 5.0)
            wing.lineTo(cx, ty - 2.0)
            wing.lineTo(cx + 12.0, ty - 5.0)
            wing.lineTo(cx + 32.0, ty)
            p.setPen(QPen(QColor(240, 230, 210), 1.6))
            p.drawPath(wing)

            p.setPen(QPen(QColor(240, 230, 210), 1.2))
            p.setBrush(QColor(9, 20, 40))
            p.drawPath(_diamond_path(cx, ty - 2.0, 6.2, 5.2))
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawPath(_diamond_path(cx, ty - 2.0, 3.2, 2.6))

            if animated:
                pt = _perimeter_point(rf, (ph * 0.45) % 1.0)
                rg = QRadialGradient(pt, 10.0)
                rg.setColorAt(0.0, QColor(255, 255, 255, 235))
                rg.setColorAt(0.4, _rgba(color, 195))
                rg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(rg)
                p.drawEllipse(pt, 10.0, 10.0)

    elif st == "freljord":
        path = _chamfer_path(rf, 10.0)
        if is_best:
            p.setPen(QPen(_rgba(color, int(58 + 28 * pulse)), 5.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 22, 36, min(246, alpha + 14)))
        p.drawPath(path)

        shift = (math.sin(ph * math.tau) * 0.25) if animated else 0.0
        fg = QLinearGradient(rf.topLeft(), rf.bottomRight())
        fg.setColorAt(0.0, QColor(252, 165, 165) if is_reroll else QColor(224, 242, 254))
        fg.setColorAt(max(0.1, min(0.9, 0.5 + shift)), color)
        fg.setColorAt(1.0, QColor(153, 27, 27) if is_reroll else QColor(56, 189, 248))
        p.setPen(QPen(fg, 2.2 if is_best else 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

        # 三棱冰冠（首选）
        if is_best:
            cx, ty = rf.center().x(), rf.top()
            p.setPen(QPen(color, 1.0))
            p.setBrush(QColor(224, 242, 254))
            for dx, sh, sw in ((-12.0, 4.0, 4.0), (0.0, 8.0, 5.5), (12.0, 4.0, 4.0)):
                shard = QPainterPath()
                shard.moveTo(cx + dx, ty - sh - 2.0)
                shard.lineTo(cx + dx + sw, ty + 1.0)
                shard.lineTo(cx + dx, ty + 3.0)
                shard.lineTo(cx + dx - sw, ty + 1.0)
                shard.closeSubpath()
                p.drawPath(shard)

        # 左右冰刃翼纹
        cy = rf.center().y()
        p.setPen(QPen(_rgba(color if is_reroll else QColor(186, 230, 253), 185), 1.4))
        p.setBrush(Qt.NoBrush)
        left_w = QPainterPath()
        left_w.moveTo(rf.left() - 3.0, cy - 7.0)
        left_w.lineTo(rf.left() + 2.0, cy)
        left_w.lineTo(rf.left() - 3.0, cy + 7.0)
        p.drawPath(left_w)
        right_w = QPainterPath()
        right_w.moveTo(rf.right() + 3.0, cy - 7.0)
        right_w.lineTo(rf.right() - 2.0, cy)
        right_w.lineTo(rf.right() + 3.0, cy + 7.0)
        p.drawPath(right_w)

    elif st == "tactical":
        x, y, w, h = rf.x(), rf.y(), rf.width(), rf.height()
        path = QPainterPath()
        path.moveTo(x, y)
        path.lineTo(x + w - 12.0, y)
        path.lineTo(x + w, y + 12.0)
        path.lineTo(x + w, y + h)
        path.lineTo(x + 10.0, y + h)
        path.lineTo(x, y + h - 10.0)
        path.closeSubpath()
        p.setPen(QPen(_rgba(color, 235 if is_best else 145), 1.8 if is_best else 1.1))
        p.setBrush(bg)
        p.drawPath(path)

        # 左侧竖向能量段条
        segs = 4 if is_best else (1 if is_reroll else 3)
        seg_h = max(4.0, (h - 24.0) / 4.0)
        p.setPen(Qt.NoPen)
        for i in range(4):
            p.setBrush(color if (3 - i) < segs else QColor(148, 163, 184, 46))
            p.drawRect(QRectF(x + 4.0, y + 8.0 + i * (seg_h + 2.0), 3.5, max(3.0, seg_h - 1.5)))

        # 对角重甲拐角
        p.setPen(QPen(color, 2.4))
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(x, y + 14.0), QPointF(x, y))
        p.drawLine(QPointF(x, y), QPointF(x + 18.0, y))
        p.drawLine(QPointF(x + w - 18.0, y + h), QPointF(x + w, y + h))
        p.drawLine(QPointF(x + w, y + h), QPointF(x + w, y + h - 14.0))

        if is_best and animated:
            sy = y + ((ph * 0.7) % 1.0) * h
            p.setPen(QPen(_rgba(color, 90), 1.2))
            p.drawLine(QPointF(x + 10.0, sy), QPointF(x + w - 4.0, sy))

    p.restore()
