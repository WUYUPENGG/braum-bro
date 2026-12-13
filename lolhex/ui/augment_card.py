"""Static official artwork with an independently flippable information panel."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from PySide6.QtCore import QEasingCurve, QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QStyle

ART = Path(__file__).resolve().parents[1] / "data" / "augment_art.zip"
RIMS = {"prismatic": "#bcb0ed", "gold": "#e8bd72", "silver": "#adbdcd"}


@lru_cache(maxsize=1)
def _catalog():
    with ZipFile(ART) as archive:
        return json.loads(archive.read("index.json"))


@lru_cache(maxsize=256)
def _original(augment_id: str) -> QPixmap:
    image = QPixmap()
    try:
        name = _catalog().get(augment_id)
        if name:
            with ZipFile(ART) as archive:
                image.loadFromData(archive.read(name), "PNG")
    except (OSError, BadZipFile, ValueError, KeyError):
        pass
    return image


def augment_pixmap(icons, aug_id, icon_url=None, *, size=34):
    key = str(aug_id or "")
    image = _original(key)
    if image.isNull() and icons is not None and key.isdecimal() and icon_url:
        # Keep display art separate from the small recognition icons and old disk cache.
        if icon_url.endswith("_small.png"):
            icon_url = icon_url.removesuffix("_small.png") + "_large.png"
        path = icons.local("augment_large", key, icon_url)
        if path:
            image = QPixmap(path)
    if image.isNull():
        return image
    return image.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class AugmentCard(QAbstractButton):
    def __init__(self, row, image, label, *, best, show_win, low_power):
        super().__init__()
        self.row = row
        self.image = image
        self.label = label
        self.best = best
        self.show_win = show_win
        self.low_power = low_power
        self.name = str(row.get("name") or row.get("id") or "")
        self.note = row.get("patch_change") or {}
        self.description = str(row.get("desc") or self.note.get("short") or "暂无效果说明")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(154)
        self.setFixedHeight(308)
        self.setAccessibleName(f"{self.name}，{label}")
        self.setAccessibleDescription(self.description)
        self.progress = 0.0
        self.animation = QVariantAnimation(self)
        self.animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.animation.valueChanged.connect(self._move)
        self.toggled.connect(self._flip)

    def _move(self, progress):
        self.progress = float(progress)
        self.update(0, 161, self.width(), self.height() - 161)

    def _flip(self, checked):
        self.animation.stop()
        target = float(checked)
        if self.low_power or not self.isVisible() or self.style().styleHint(QStyle.SH_Widget_Animation_Duration, None, self) <= 0:
            self._move(target)
            return
        self.animation.setDuration(max(1, round(260 * abs(target - self.progress))))
        self.animation.setStartValue(self.progress)
        self.animation.setEndValue(target)
        self.animation.start()

    def hideEvent(self, event):
        self.animation.stop()
        self._move(self.isChecked())
        super().hideEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        elif event.key() == Qt.Key_Escape:
            self.setChecked(False)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        rim = QColor(RIMS.get(self.row.get("rarity"), "#aec6d3"))
        bounds = QRectF(2, 2, w - 4, h - 4)
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#152636" if self.underMouse() else "#101e2a"))
        bg.setColorAt(1, QColor("#08131e"))
        p.setBrush(bg)
        p.setPen(QPen(QColor("white") if self.hasFocus() else rim,
                      2.2 if self.hasFocus() or self.best else 1))
        p.drawRoundedRect(bounds, 13, 13)
        rim.setAlpha(88)
        p.setBrush(Qt.NoBrush)
        p.setPen(rim)
        p.drawRoundedRect(bounds.adjusted(5, 5, -5, -5), 9, 9)

        def text(y, height, value, size, color="#f2f6fc", bold=False):
            font = QFont(self.font())
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            line = QFontMetrics(font).elidedText(value, Qt.ElideRight, w - 26)
            p.drawText(QRect(12, y, w - 24, height), Qt.AlignCenter, line)

        if self.best:
            p.setBrush(QColor(220, 229, 253, 25))
            p.drawRoundedRect(QRectF(w / 2 - 58, 11, 116, 23), 4, 4)
        caption = self.label
        if self.row.get("tier"):
            caption += f" · {self.row['tier']}级"
        if self.best:
            caption = "首选　" + caption
        text(12, 21, caption, 12, "#f3f7fd" if self.best else "#bfcedb", self.best)
        if not self.image.isNull():
            p.drawPixmap(QRect((w - 80) // 2, 38, 80, 80), self.image)
        text(121, 28, self.name, 17, bold=True)
        p.setPen(rim)
        p.drawLine(24, 159, w - 24, 159)
        p.save()
        p.translate(w // 2, 159)
        p.rotate(45)
        p.fillRect(-3, -3, 6, 6, QColor("#d0deed"))
        p.restore()
        # Keep the icon, name and recommendation stationary during the turn.
        p.translate(0, (h - 308) // 2)
        back = self.progress >= 0.5
        p.save()
        p.translate(0, 220)
        p.scale(1, max(0.001, abs(1 - 2 * self.progress)))
        p.translate(0, -220)
        if back:
            font = QFont(self.font())
            font.setPixelSize(13)
            p.setFont(font)
            p.setPen(QColor("#e0ebf3"))
            rect = QRect(16, 165, w - 32, 108)
            flags = Qt.AlignVCenter | Qt.AlignLeft | Qt.TextWordWrap | Qt.TextWrapAnywhere
            desc = self.description
            if p.boundingRect(rect, flags, desc).height() > rect.height():
                lo, hi = 0, len(desc)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if p.boundingRect(rect, flags, desc[:mid] + "…").height() <= rect.height():
                        lo = mid
                    else:
                        hi = mid - 1
                desc = desc[:lo] + "…"
            p.drawText(rect, flags, desc)
        else:
            win, games, delta = (self.row.get(k) for k in ("win", "games", "delta"))
            if self.show_win and win is not None:
                text(166, 42, f"{win:.1%}", 28, bold=True)
            else:
                text(166, 42, "样本不足" if not games else f"{games:,} 局", 17, bold=True)
            stats = []
            if games and self.show_win:
                stats.append(f"胜率 · {games:,} 局" if win is not None else f"{games:,} 局")
            if delta is not None:
                stats.append(f"{delta:+.1f}%")
            text(210, 22, "  ·  ".join(stats), 13, "#bfcedb")
            if self.note:
                badge = self.note.get("badge") or "版本改动"
                suffix = " · 统计延迟" if self.note.get("stats_lag") else ""
                text(237, 21, badge + suffix, 12, "#f7d593", True)
        p.restore()
        text(270 + (h - 308) // 2, 24, "返回统计  ↻" if back else "查看效果  ↻", 12, "#ccdeed")
        p.end()
