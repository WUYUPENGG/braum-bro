"""Rendering and timing contracts for highlighted shop items."""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from lolhex.ui import frame_styles, overlay
from lolhex.vision.window import Rect


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _frame(style, phase, animated=True, owned=False, size=40):
    image = QImage(104, 104, QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        frame_styles.paint_shop_slot_frame(
            painter, QRect(12, 12, size, size), QColor(74, 222, 128),
            hot=not owned, style=style, animated=animated, owned=owned, phase=phase,
        )
    return image


@pytest.mark.parametrize("style", ["prismatic", "hextech", "tactical"])
def test_motion_respects_static_mode_and_ownership(app, style):
    assert _frame(style, 0.02) != _frame(style, 0.46)
    assert _frame(style, 0.02, False) == _frame(style, 0.61, False)
    assert _frame(style, 0.02, False, True) == _frame(style, 0.61, False, True)
    for size in (20, 30, 48, 72):
        for phase in (0, 0.15, 0.5, 0.8, 1):
            img = _frame(style, phase, size=size)
            for y in range(size // 4, size * 3 // 4):
                for x in range(size // 4, size * 3 // 4):
                    assert img.pixelColor(x + 12, y + 12).alpha() == 0


def test_orbit_and_crown_loop_while_lock_settles(app):
    for style in ("prismatic", "hextech"):
        assert _frame(style, 0) == _frame(style, 1)
    assert _frame("tactical", 1) == _frame("tactical", 2)
    assert _frame("tactical", 0) != _frame("tactical", 1)


@pytest.fixture
def shop(app, monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(overlay, "time", SimpleNamespace(monotonic=lambda: clock.now))
    layer = overlay.ShopLayer()
    monkeypatch.setattr(layer, "_scale", lambda: 1.0)
    try:
        yield layer, clock
    finally:
        layer.close()
        app.processEvents()


def _snap(style, *slots):
    return {"settings": {"frame_style": style}, "shop": {"open": True, "slots": list(slots)}}


def test_lock_only_restarts_for_new_recommendations(shop, app):
    layer, clock = shop
    screen = Rect(0, 0, 800, 600)
    first = {"item_id": "10", "box": (150, 150, 192, 192), "is_next": True}
    second = {"item_id": "11", "box": (230, 150, 272, 192), "source": "rule"}
    layer.update_from(_snap("tactical", first), screen)
    app.processEvents()
    assert layer._anim_timer.isActive()
    clock.now += 0.7
    layer._on_anim_tick()
    assert not layer._anim_timer.isActive()
    layer.update_from(_snap("tactical", dict(first, score=0.8)), screen)
    assert not layer._anim_timer.isActive()
    layer.update_from(_snap("tactical", second, first), screen)
    assert layer._anim_timer.isActive()
    assert layer._lock_progress(layer._slot_key(first), clock.now) == 1
    assert layer._lock_progress(layer._slot_key(second), clock.now) == 0
    layer.hide()
    assert not layer._lock_started and not layer._anim_timer.isActive()


def test_orbit_uses_elapsed_time_and_repaints_only_highlights(shop, app):
    layer, clock = shop
    screen = Rect(0, 0, 800, 600)
    first = {"item_id": "10", "box": (150, 150, 192, 192), "is_next": True}
    owned = {"item_id": "11", "box": (300, 150, 342, 192), "is_next": True, "owned": True}
    layer.update_from(_snap("prismatic", first, owned), screen)
    app.processEvents()
    layer.grab()
    assert layer._anim_timer.interval() == 16
    clock.now += 0.6
    layer._on_anim_tick()
    assert layer._anim_phase == pytest.approx(0.25)
    assert layer._anim_region.intersects(QRect(147, 147, 46, 46))
    assert not layer._anim_region.intersects(QRect(297, 147, 46, 46))
    layer.update_from(_snap("prismatic", owned), screen)
    assert not layer._anim_timer.isActive()
