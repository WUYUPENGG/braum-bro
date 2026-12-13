"""Deterministic interleavings and offscreen UI checks for the shop pipeline."""

import base64
import os
import threading
import time

import cv2
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from lolhex.config import Settings
from lolhex.data.icons import bundled_icons
from lolhex.engine import Engine
from lolhex.vision import capture, shop, window

RECT = window.Rect(0, 0, 1920, 1080)
OPEN = {"open": True, "slots": [{"item_id": "2503", "box": (15, 15, 55, 55), "is_next": True}]}


@pytest.fixture
def engine(tmp_path):
    eng = Engine(Settings(check_data_updates=False, enemy_rules=False), home=tmp_path)
    eng._set(phase="ingame", hero_id="103")
    yield eng
    eng.stop()


def frame(first="2503", dx=0, dy=0):
    img = np.full((1080, 1920, 3), 200, np.uint8)
    layout = shop.shift_layout(shop.DEFAULT_LAYOUT, dx, dy)
    shop._crop(img, layout.anchor_box)[:] = (32, 22, 10)
    shop._crop(img, layout.grid_region)[:] = (20, 16, 12)
    for iid, box in zip([first, "4645", "3089", "3102"], layout.grid_boxes):
        raw = base64.b64decode(bundled_icons()["item"][iid])
        icon = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        target = shop._crop(img, box)
        target[:] = cv2.resize(icon, target.shape[1::-1], interpolation=cv2.INTER_AREA)
    if dx or dy:
        cv2.rectangle(img, (408+dx, 78+dy), (1450+dx, 782+dy), (20, 130, 160), 2)
    return img


@pytest.mark.parametrize("reopen", [False, True])
def test_close_after_guard_never_commits_stale_frame(engine, reopen):
    engine._set(shop=OPEN)
    inventory = engine.state["inventory"]
    events = []
    engine.add_shop_listener(events.append)

    def interleave(_candidate):
        engine._set(shop=None)
        if reopen:
            engine._set(shop=OPEN)
        return True

    assert engine.scan_shop(frame(), publish_guard=interleave) is None
    assert engine.state["shop"] is (OPEN if reopen else None)
    assert events == ([False, True] if reopen else [False])
    assert engine.state["inventory"] is inventory


def test_late_close_probe_cannot_hide_reopened_shop(engine, monkeypatch):
    engine._set(shop=OPEN)

    def interleave(*args):
        engine._set(shop=None)
        engine._set(shop=OPEN)
        return False

    monkeypatch.setattr(engine, "_probe_shop", interleave)
    assert not engine._shop_close_watchdog_step(RECT)
    assert engine.state["shop"] is OPEN


def test_only_changed_items_are_classified(engine):
    bank = engine._ensure_item_bank()
    cache = shop.ShopViewCache()
    a, b = frame(), frame("3031")
    first = shop.read_shop(a, bank, view_cache=cache)
    misses = cache.cell_misses
    assert shop.read_shop(a, bank, view_cache=cache)["slots"] == first["slots"]
    assert cache.hits == 1
    changed = shop.read_shop(b, bank, view_cache=cache)
    assert cache.cell_hits > 0
    assert 0 < cache.cell_misses - misses < misses
    assert changed["slots"] == shop.read_shop(b, bank)["slots"]
    assert changed["slots"] != first["slots"]


def test_cache_failure_uses_full_batch(engine, monkeypatch):
    img = frame()
    bank = engine._ensure_item_bank()
    cache = shop.ShopViewCache()

    def broken(*args):
        raise ValueError("invalid cache entry")

    monkeypatch.setattr(cache, "classify_cells", broken)
    assert shop.read_shop(img, bank, view_cache=cache)["slots"] == shop.read_shop(img, bank)["slots"]


def test_shifted_layout_changes_probe_and_rescans_immediately(engine, monkeypatch):
    img = frame()
    calls = []

    def grab(r, mask=False):
        calls.append(r)
        return img[r.top:r.bottom, r.left:r.right].copy()

    monkeypatch.setattr(capture, "grab", grab)
    engine._shop_loop_step(RECT, now=1, last_inv_scan=1)
    before = engine.state["shop"]["grid_px"]
    img = frame(dx=80, dy=72)
    engine._shop_loop_step(RECT, now=1.03, last_full_shop=1, last_inv_scan=1)
    assert engine.state["shop"] is None
    engine._shop_loop_step(RECT, now=1.08, last_full_shop=1, last_inv_scan=1)
    after = engine.state["shop"]["grid_px"]
    assert after[0] - before[0] == pytest.approx(80, abs=2)
    assert after[1] - before[1] == pytest.approx(72, abs=2)
    calls.clear()
    img = frame("3031", dx=80, dy=72)
    engine._shop_loop_step(RECT, now=1.11, last_full_shop=1.08, last_inv_scan=1)
    assert RECT in calls
    assert "3031" in [slot["item_id"] for slot in engine.state["shop"]["slots"]]
    assert {"grab", "recognize", "recommend"} <= engine.shop_metrics.summary().keys()


@pytest.mark.parametrize("low_power", [False, True])
def test_watchdog_wakes_and_stops(engine, monkeypatch, low_power):
    engine.settings.low_power_mode = low_power
    closed = threading.Event()
    engine.add_shop_listener(lambda opened: None if opened else closed.set())
    monkeypatch.setattr(window, "find_game_window", lambda: 1)
    monkeypatch.setattr(window, "client_rect", lambda _: RECT)
    monkeypatch.setattr(window, "is_foreground", lambda _: True)
    monkeypatch.setattr(engine, "_probe_shop", lambda *_: False)
    worker = threading.Thread(target=engine._shop_close_watchdog, daemon=True)
    worker.start()
    try:
        engine._set(shop=OPEN)
        assert closed.wait(1)
    finally:
        engine.stop()
        worker.join(1)
    assert not worker.is_alive()


def test_100_cycles_no_stale_qt_repaint(engine, monkeypatch):
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from lolhex.ui import overlay
    app = widgets.QApplication.instance() or widgets.QApplication([])
    monkeypatch.setattr(window, "find_game_window", lambda: 1)
    monkeypatch.setattr(window, "client_rect", lambda _: window.Rect(0, 0, 200, 150))
    monkeypatch.setattr(window, "is_foreground", lambda _: True)
    monkeypatch.setattr(window, "IS_WINDOWS", False)
    obj = overlay.Overlay.__new__(overlay.Overlay)
    obj.engine, obj.visible, obj.shop = engine, True, overlay.ShopLayer()
    obj._shop_metrics_at, obj._shop_applied = 0, None
    bridge = overlay._ShopSignalBridge()
    bridge.changed.connect(obj._tick_shop_fast, overlay.Qt.QueuedConnection)
    engine.add_shop_update_listener(bridge.changed.emit)
    try:
        for _ in range(100):
            engine._set(shop=OPEN)
            app.processEvents()
            assert obj.shop.isVisible()
            old = engine.shop_snapshot()[0]
            engine._set(shop=None)
            bridge.changed.emit(old, time.perf_counter())
            app.processEvents()
            assert not obj.shop.isVisible() and obj.shop.shop is None
            assert not obj.shop._anim_timer.isActive() and obj.shop._anim_region.isEmpty()
        assert engine.shop_metrics.summary()["hide"]["count"] == 100
    finally:
        obj.shop.close()
        app.processEvents()


def test_bgra_capture_preserves_bgr_and_owns_pixels(monkeypatch):
    from types import SimpleNamespace
    arr = np.random.default_rng(7).integers(0, 256, (15, 26, 4), dtype=np.uint8)
    monkeypatch.setattr(capture, "_mss", lambda: SimpleNamespace(grab=lambda _: arr))
    image = capture.grab(window.Rect(0, 0, 26, 15), mask=False)
    assert np.array_equal(image, arr[:, :, :3])
    assert image.flags.c_contiguous and not np.shares_memory(image, arr)


def test_reuse_location_until_border_moves(monkeypatch):
    cache = shop.ShopViewCache()
    locate = shop.detect_shop_offset
    calls = []

    def counted(img):
        calls.append(1)
        return locate(img)

    monkeypatch.setattr(shop, "detect_shop_offset", counted)
    a = frame(dx=80, dy=72)
    b = frame(dx=160, dy=48)
    first = cache.locate(a)
    assert cache.locate(a.copy()) == first and len(calls) == 1
    assert cache.locate(b) != first and len(calls) == 2
