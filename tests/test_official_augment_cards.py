"""Exercise artwork, keyboard navigation and interrupted turns without network access."""

import hashlib
import json
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from lolhex.ui.augment_card import ART, AugmentCard, augment_pixmap
from lolhex.ui.cards import AugmentsBoard
from lolhex.ui.mainwindow import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_original_art_covers_entire_snapshot():
    data = json.loads((ART.parent / "bundled/augments.json").read_bytes())
    with ZipFile(ART) as archive:
        index = json.loads(archive.read("index.json"))
        assert data.keys() <= index.keys()
        for name in set(index.values()):
            assert not QImage.fromData(archive.read(name), "PNG").isNull()
        assert hashlib.sha256(archive.read(index["1134"])).hexdigest() == (
            "7be266be91af19244af79b371662cfc6a54301b31080ca757f9ef5086429a6f7")


def test_static_header_and_interruptible_turn(app):
    image = augment_pixmap(None, "1134", size=160)
    card = AugmentCard({"name": "亮出你的剑", "desc": "测试效果", "win": .64},
                       image, "棱彩", best=True, show_win=True, low_power=False)
    card.resize(220, 308)
    card.show()
    app.processEvents()
    before = card.grab().toImage()
    QTest.mouseClick(card, Qt.LeftButton)
    card.animation.setCurrentTime(130)
    assert card.grab().toImage().copy(70, 38, 80, 80) == before.copy(70, 38, 80, 80)
    QTest.keyClick(card, Qt.Key_Escape)
    QTest.keyClick(card, Qt.Key_Return)
    card.animation.setCurrentTime(card.animation.duration())
    after = card.grab().toImage()
    assert card.progress == 1 and card.isChecked()
    assert before.copy(15, 34, 190, 119) == after.copy(15, 34, 190, 119)
    assert before != after
    QTest.keyClick(card, Qt.Key_Space)
    card.hide()
    assert not card.isChecked() and card.progress == 0


def test_rank_filter_and_low_power_refresh(app):
    board = AugmentsBoard()
    rows = [dict(id=key, delta=i, rarity=kind) for i, (key, kind) in enumerate(
        [("1134", "prismatic"), ("3081", "gold"), ("1007", "silver")])]
    icons = SimpleNamespace(version=1)
    board.resize(720, 425)
    board.set_data("凯特琳", rows, True, icons, low_power=True)
    board.show()
    app.processEvents()
    best = board._cards[0]
    assert board._grid.itemAtPosition(0, 1).widget() is best
    best.click()
    assert best.progress == 1
    icons.version += 1
    board.set_data("凯特琳", rows, True, icons, low_power=True)
    assert board._cards[0] is best and best.isChecked()
    board.resize(530, 780)
    app.processEvents()
    assert board._grid.itemAtPosition(0, 0).widget() is best
    board._set_rarity("gold")
    assert [c.row["id"] for c in board._cards] == ["3081"]
    assert augment_pixmap(None, "missing").isNull()
    board.hide()


def test_pending_offer_never_shows_old_icon(app):
    frame, icon = QFrame(), QLabel()
    stub = SimpleNamespace(offer_frames=[frame], offer_cards=[QLabel()], offer_icons=[icon],
                           offer_advice=QLabel(), engine=SimpleNamespace(icons=None))
    ev = {"advice": "", "slots": [{"augment_id": "1134", "index": 0, "verdict": "best"}]}
    MainWindow._render_offer(stub, ev, True)
    assert not icon.isHidden() and not icon.pixmap().isNull()
    MainWindow._render_offer(stub, ev, True, [True])
    assert icon.isHidden()
    MainWindow._render_offer(stub, None, True)
    assert frame.isHidden()
    frame.hide()
    icon.hide()
