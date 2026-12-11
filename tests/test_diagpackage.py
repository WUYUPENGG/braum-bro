"""本地诊断包导出（diagpackage + DiagExportDialog + 设置页入口）单元测试。"""

from __future__ import annotations

import os
import re
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from lolhex import __version__, diagpackage
from lolhex.config import Settings


def test_default_filename_format():
    name = diagpackage.default_filename()
    assert re.fullmatch(r"aramhex-diagnostics-\d{8}-\d{6}\.zip", name)
    fixed = diagpackage.default_filename(datetime(2026, 12, 11, 18, 30, 0))
    assert fixed == "aramhex-diagnostics-20261211-183000.zip"


def test_default_dir_fallback(tmp_path, monkeypatch):
    fake_home = tmp_path / "userhome"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))

    assert diagpackage.default_dir() == fake_home

    desktop = fake_home / "Desktop"
    desktop.mkdir()
    assert diagpackage.default_dir() == desktop

    downloads = fake_home / "Downloads"
    downloads.mkdir()
    assert diagpackage.default_dir() == downloads


def test_build_redacts_logs_and_checks_structure(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    monkeypatch.setenv("COMPUTERNAME", "DESKTOP-ABC123")
    monkeypatch.setenv("USERNAME", "zhangsan")

    settings = Settings.load(home / "config.json")
    settings.riot_id = "提莫队长#54321"
    settings.save()
    assert settings.install_id

    (home / "aramhex.log").write_text(
        "2026-12-11 18:00:00,000 INFO lolhex: path=C:\\Users\\zhangsan\\AppData host=DESKTOP-ABC123\n"
        f"2026-12-11 18:00:01,000 INFO lolhex: player=提莫队长#54321 id={settings.install_id}\n",
        encoding="utf-8",
    )
    (home / "aramhex.log.1").write_text(
        "2026-12-11 17:00:00,000 INFO lolhex: prev C:\\Users\\zhangsan 提莫队长#54321\n",
        encoding="utf-8",
    )
    (home / "crash.log").write_text(
        "Fatal Python error on DESKTOP-ABC123 for C:\\Users\\zhangsan\n",
        encoding="utf-8",
    )

    dest = tmp_path / "中文 目录" / diagpackage.default_filename(datetime(2026, 12, 11, 18, 30, 0))
    res = diagpackage.build(dest, settings, now=datetime(2026, 12, 11, 18, 30, 0))

    assert res["path"] == str(dest)
    assert res["size"] > 0
    assert res["log_files"] == 3
    assert res["screenshots"] == 0
    assert res["warnings"] == []
    assert settings.install_id not in dest.name

    with zipfile.ZipFile(dest, "r") as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert {
            "README.txt",
            "system.txt",
            "logs/aramhex.log",
            "logs/aramhex.log.1",
            "logs/crash.log",
        } <= names
        assert "config.json" not in names

        for member in names:
            content = zf.read(member).decode("utf-8")
            for secret in ("zhangsan", "DESKTOP-ABC123", "提莫队长#54321", settings.install_id):
                assert secret not in content, f"{secret} leaked into {member}"

        readme = zf.read("README.txt").decode("utf-8")
        assert "2026-12-11 18:30:00" in readme
        assert __version__ in readme
        assert "不会自动上传" in readme
        assert "脱敏" in readme
        assert "昵称" in readme
        assert "官网" in readme

        sys_txt = zf.read("system.txt").decode("utf-8")
        assert __version__ in sys_txt
        assert "处理器:" in sys_txt
        assert "识别语言:" in sys_txt
        assert "识别速度:" in sys_txt


def test_build_succeeds_without_logs_or_screenshots_and_no_side_effect(tmp_path, monkeypatch):
    home = tmp_path / "empty_home"
    home.mkdir()
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    dest = tmp_path / "empty-diag.zip"
    res = diagpackage.build(dest, settings)

    assert res["log_files"] == 0
    assert res["screenshots"] == 0
    assert not (home / "screenshots").exists()  # 不能有创建目录的副作用

    with zipfile.ZipFile(dest, "r") as zf:
        assert zf.testzip() is None
        assert set(zf.namelist()) == {"README.txt", "system.txt"}
        readme = zf.read("README.txt").decode("utf-8")
        assert "未找到" in readme


def test_build_log_tail_limits(tmp_path, monkeypatch):
    home = tmp_path / "log_limits"
    home.mkdir()
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    # aramhex.log > 2 MiB，应保留最新 2 MiB 且按整行截取
    line = ("A" * 100 + "\n").encode("utf-8")
    (home / "aramhex.log").write_bytes(b"OLD_HEAD_MARKER\n" + line * 25000 + b"NEW_TAIL_MARKER\n")
    # aramhex.log.1 > 3 MiB，合计不超过 4 MiB
    (home / "aramhex.log.1").write_bytes(b"OLD1_HEAD\n" + line * 35000 + b"OLD1_TAIL\n")
    # crash.log > 256 KiB
    (home / "crash.log").write_bytes(b"CRASH_OLD\n" + line * 4000 + b"CRASH_NEW\n")

    dest = tmp_path / "limits.zip"
    res = diagpackage.build(dest, settings)
    assert res["log_files"] == 3

    with zipfile.ZipFile(dest, "r") as zf:
        assert zf.testzip() is None
        p_raw = zf.read("logs/aramhex.log")
        o_raw = zf.read("logs/aramhex.log.1")
        c_raw = zf.read("logs/crash.log")

        assert len(p_raw) <= diagpackage.LOG_PRIMARY_MAX
        assert len(p_raw) + len(o_raw) <= diagpackage.LOG_TOTAL_MAX
        assert len(c_raw) <= diagpackage.CRASH_LOG_MAX
        assert b"NEW_TAIL_MARKER" in p_raw and b"OLD_HEAD_MARKER" not in p_raw
        assert b"OLD1_TAIL" in o_raw and b"OLD1_HEAD" not in o_raw
        assert b"CRASH_NEW" in c_raw and b"CRASH_OLD" not in c_raw


def test_screenshots_limit_order_toggle_and_size_caps(tmp_path, monkeypatch):
    home = tmp_path / "shots_home"
    shots = home / "screenshots"
    shots.mkdir(parents=True)
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    # 创建 12 张 png + 非 png 文件，mtime 依次递增
    base_mtime = 1_700_000_000
    for i in range(12):
        p = shots / f"shot_{i:02d}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes([i]) * 64)
        os.utime(p, (base_mtime + i * 10, base_mtime + i * 10))
    (shots / "ignore.jpg").write_bytes(b"not-a-png")
    (shots / "note.txt").write_text("hello", encoding="utf-8")

    # 默认包含截图：按从新到旧最多 10 张（shot_02..shot_11）
    dest_on = tmp_path / "with_shots.zip"
    res_on = diagpackage.build(dest_on, settings, include_screenshots=True)
    assert res_on["screenshots"] == 10
    with zipfile.ZipFile(dest_on, "r") as zf:
        assert zf.testzip() is None
        shot_names = sorted(n for n in zf.namelist() if n.startswith("screenshots/"))
        assert shot_names == [f"screenshots/shot_{i:02d}.png" for i in range(2, 12)]

    # 取消勾选：不出现 screenshots 目录
    dest_off = tmp_path / "without_shots.zip"
    res_off = diagpackage.build(dest_off, settings, include_screenshots=False)
    assert res_off["screenshots"] == 0
    with zipfile.ZipFile(dest_off, "r") as zf:
        assert zf.testzip() is None
        assert not any(n.startswith("screenshots/") for n in zf.namelist())


def test_screenshots_single_and_total_size_caps(tmp_path, monkeypatch):
    home = tmp_path / "shots_cap"
    shots = home / "screenshots"
    shots.mkdir(parents=True)
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    # 调小测试常量，加快执行速度同时精准验证单张与总量上限逻辑
    monkeypatch.setattr(diagpackage, "MAX_SCREENSHOT_BYTES", 1024)
    monkeypatch.setattr(diagpackage, "MAX_SCREENSHOTS_TOTAL", 2500)

    base_mtime = 1_700_000_000
    # 最新的一张超单张上限（2000 B > 1024 B），应跳过并写 warning
    oversize = shots / "too_big.png"
    oversize.write_bytes(b"X" * 2000)
    os.utime(oversize, (base_mtime + 100, base_mtime + 100))

    # 接下来 4 张各 900 B，合计最多只能装 2 张（1800 <= 2500，第 3 张 2700 > 2500）
    for i in range(4):
        p = shots / f"ok_{i}.png"
        p.write_bytes(b"Y" * 900)
        os.utime(p, (base_mtime + i * 10, base_mtime + i * 10))

    dest = tmp_path / "caps.zip"
    res = diagpackage.build(dest, settings)
    assert res["screenshots"] == 2
    assert any("too_big.png" in w for w in res["warnings"])
    with zipfile.ZipFile(dest, "r") as zf:
        shot_names = sorted(n for n in zf.namelist() if n.startswith("screenshots/"))
        assert shot_names == ["screenshots/ok_2.png", "screenshots/ok_3.png"]


def test_total_uncompressed_cap_drops_oldest_screenshots(tmp_path, monkeypatch):
    home = tmp_path / "total_cap"
    shots = home / "screenshots"
    shots.mkdir(parents=True)
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    monkeypatch.setattr(diagpackage, "MAX_UNCOMPRESSED_BYTES", 6000)
    base_mtime = 1_700_000_000
    for i in range(4):
        p = shots / f"s_{i}.png"
        p.write_bytes(b"Z" * 1500)
        os.utime(p, (base_mtime + i * 10, base_mtime + i * 10))

    dest = tmp_path / "total_cap.zip"
    res = diagpackage.build(dest, settings)
    assert res["screenshots"] < 4
    assert any("60 MiB" in w for w in res["warnings"])
    with zipfile.ZipFile(dest, "r") as zf:
        total_uncompressed = sum(info.file_size for info in zf.infolist())
        assert total_uncompressed <= 6000


def test_atomic_write_leaves_no_partial_file_on_replace_error(tmp_path, monkeypatch):
    home = tmp_path / "atomic_home"
    home.mkdir()
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    dest = out_dir / "diag.zip"

    def fail_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(diagpackage.os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        diagpackage.build(dest, settings)

    assert not dest.exists()
    assert list(out_dir.iterdir()) == []


def test_unreadable_log_records_warning_instead_of_crashing(tmp_path, monkeypatch):
    home = tmp_path / "err_home"
    home.mkdir()
    monkeypatch.setenv("ARAMHEX_HOME", str(home))
    settings = Settings.load(home / "config.json")
    (home / "aramhex.log").write_text("hello\n", encoding="utf-8")

    monkeypatch.setattr(diagpackage, "_read_redacted_log", lambda *a, **k: (_ for _ in ()).throw(PermissionError("locked")))
    dest = tmp_path / "warn.zip"
    res = diagpackage.build(dest, settings)
    assert res["log_files"] == 0
    assert any("aramhex.log" in w for w in res["warnings"])
    with zipfile.ZipFile(dest, "r") as zf:
        assert zf.testzip() is None


def test_settings_page_has_export_button_and_dialog_cancel_writes_nothing(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import QPoint, QTimer

    monkeypatch.setenv("ARAMHEX_HOME", str(tmp_path))
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", staticmethod(lambda *a, **k: None))
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    from lolhex.engine import Engine
    from lolhex.ui.diagdialog import DiagExportDialog
    from lolhex.ui.mainwindow import MainWindow

    settings = Settings.load()
    settings.seen_welcome = True
    engine = Engine(settings)
    window = MainWindow(engine, SimpleNamespace(set_visible=lambda *args: None))
    try:
        window.show()
        window.tabs.setCurrentIndex(2)
        for _ in range(3):
            app.processEvents()
        for timer in window.findChildren(QTimer):
            timer.stop()

        assert hasattr(window, "btn_export")
        assert window.btn_export.text() == "导出日志"
        assert window.btn_export.minimumWidth() == 120
        assert window.btn_export.minimumHeight() == 32
        assert window.btn_export.toolTip()
        # 位于「检查更新」按钮上方
        assert window.btn_export.mapTo(window, QPoint()).y() < window.btn_check.mapTo(window, QPoint()).y()

        # 取消导出对话框不生成任何文件
        dlg = DiagExportDialog(settings, parent=window, home=tmp_path)
        target = tmp_path / "should-not-exist.zip"
        dlg.path_edit.setText(str(target))
        assert dlg.windowTitle() == "导出诊断日志"
        assert dlg.chk_screenshots.isChecked() is True
        assert "包含最近截图" in dlg.chk_screenshots.text()
        dlg.reject()
        assert not target.exists()

        # 导出流程（拦截成功提示弹窗，验证真实写盘与状态恢复）
        shown = []
        monkeypatch.setattr(dlg, "_show_success", lambda result: shown.append(result))
        target_ok = tmp_path / "dialog-export.zip"
        dlg.path_edit.setText(str(target_ok))
        dlg.chk_screenshots.setChecked(False)
        dlg._do_export()
        assert target_ok.is_file()
        assert len(shown) == 1
        assert shown[0]["screenshots"] == 0
        assert dlg.btn_export.isEnabled() is True
        dlg.deleteLater()
    finally:
        window.hide()
        window.deleteLater()
        engine.stop()
        app.processEvents()
