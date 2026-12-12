"""test.37 专项回归：好哥们布隆（BraumBro）品牌统一、新仓库更新链路与配置平滑迁移。"""
from __future__ import annotations

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

import lolhex
from lolhex import config, patch, update
from lolhex.ui import autostart

ROOT = Path(__file__).resolve().parent.parent


def test_braumbro_identity_and_packaging_links():
    """核心标识、安装包独立 AppId、打包脚本与下载页均已切至 WUYUPENGG/braum-bro，且保留 CC BY-NC 数据署名。"""
    assert lolhex.APP_NAME == "好哥们布隆"
    assert lolhex.APP_SLUG == "BraumBro"
    assert lolhex.EXE_NAME == "BraumBro.exe"
    assert lolhex.GITHUB_REPO == "WUYUPENGG/braum-bro"
    assert lolhex.HOMEPAGE == "https://github.com/WUYUPENGG/braum-bro"
    assert lolhex.RELEASES_PAGE == "https://github.com/WUYUPENGG/braum-bro/releases"
    assert lolhex.DATA_REPO == "czgreat/aramhex-data"
    assert config.APP_DIR_NAME == "BraumBro"
    assert autostart.NAME == "BraumBro"
    assert patch.PATCHABLE_PREFIXES[0] == "BraumBro.exe"
    assert patch.is_patchable("BraumBro.exe")

    iss = (ROOT / "packaging" / "LolHex.iss").read_text(encoding="utf-8")
    assert "8F4C2A6E-9B7D-4E53-A1C8-5D3E7F2B4A91" in iss
    assert "1107079E-6C48-46FD-938D-04B1C3EA9A72" not in iss
    assert "BraumBro-Setup-{#AppVersion}" in iss
    assert "https://github.com/WUYUPENGG/braum-bro" in iss
    assert "czgreat/aramhex" not in iss

    spec = (ROOT / "packaging" / "lolhex.spec").read_text(encoding="utf-8")
    assert 'name="BraumBro"' in spec

    launcher = (ROOT / "packaging" / "launcher.py").read_text(encoding="utf-8")
    assert "https://github.com/WUYUPENGG/braum-bro/releases" in launcher
    assert "czgreat/aramhex" not in launcher

    pkg_ps1 = (ROOT / "packaging" / "package.ps1").read_text(encoding="utf-8")
    assert "BraumBro-Setup-$Version.exe" in pkg_ps1
    assert "BraumBro-Portable-$Version.zip" in pkg_ps1
    assert "https://github.com/WUYUPENGG/braum-bro/releases" in pkg_ps1
    assert "czgreat/aramhex" not in pkg_ps1


def test_legacy_aramhex_config_migrates_once_to_braumbro(tmp_path, monkeypatch):
    """首次升级到 BraumBro 时自动复制旧 %APPDATA%\\AramHex\\config.json，不删旧目录也不覆盖已有新配置。"""
    monkeypatch.delenv("BRAUMBRO_HOME", raising=False)
    monkeypatch.delenv("ARAMHEX_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(config, "is_portable", lambda: False)

    legacy = tmp_path / "AramHex"
    legacy.mkdir()
    (legacy / "config.json").write_text('{"frame_style": "hextech"}', encoding="utf-8")

    home = config.app_home()
    assert home == tmp_path / "BraumBro"
    assert json.loads((home / "config.json").read_text(encoding="utf-8"))["frame_style"] == "hextech"
    assert (legacy / "config.json").is_file()  # 不删除旧目录

    # 已有新配置后不再被旧配置覆盖
    (home / "config.json").write_text('{"frame_style": "freljord"}', encoding="utf-8")
    home2 = config.app_home()
    assert json.loads((home2 / "config.json").read_text(encoding="utf-8"))["frame_style"] == "freljord"


def test_update_check_supports_braumbro_formal_and_test_prerelease(monkeypatch):
    """无需上游闭源 _official 模块：正式版仅查正式 Release，测试版可发现更新正式版或更新 test.* 预发布。"""
    body = b"braumbro-binary"
    sha = hashlib.sha256(body).hexdigest()
    state = {"latest": None, "releases": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path == "/latest":
                if state["latest"] is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                payload = json.dumps(state["latest"]).encode()
            elif self.path == "/releases":
                payload = json.dumps(state["releases"]).encode()
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        monkeypatch.setattr(update.official, "updatable", lambda: False)
        monkeypatch.setattr(update.official, "available", lambda: False)

        # 场景 1：仅存在 test.38 预发布（/latest 为 404）
        state["releases"] = [{
            "tag_name": "test.38",
            "draft": False,
            "prerelease": True,
            "html_url": f"{base}/tag/test.38",
            "body": "新测试包",
            "assets": [{
                "name": "BraumBro-Setup-1.3.0-test.38.exe",
                "size": len(body),
                "digest": f"sha256:{sha}",
                "browser_download_url": f"{base}/dl/setup.exe",
            }],
        }]
        # 正式版 1.3.0 不应提示 test.38 预发布
        assert update.check("1.3.0", api=f"{base}/latest", releases_api=f"{base}/releases", strict=True) is None
        # 测试版 1.3.0-test.37 应发现 test.38（不抛 NotOfficial！）
        info = update.check("1.3.0-test.37", api=f"{base}/latest", releases_api=f"{base}/releases", strict=True)
        assert info is not None
        assert info["version"] == "1.3.0-test.38"
        assert info["file"] == "BraumBro-Setup-1.3.0-test.38.exe"
        assert info["sha256"] == sha
        assert info["prerelease"] is True
        # 已是 test.38 则返回 None（最新）
        assert update.check("1.3.0-test.38", api=f"{base}/latest", releases_api=f"{base}/releases", strict=True) is None

        # 场景 2：发布正式版 v1.4.0 后，正式版与测试版均发现 v1.4.0
        state["latest"] = {
            "tag_name": "v1.4.0",
            "draft": False,
            "prerelease": False,
            "html_url": f"{base}/tag/v1.4.0",
            "body": "正式版上线",
            "assets": [{
                "name": "BraumBro-Setup-1.4.0.exe",
                "size": len(body),
                "digest": f"sha256:{sha}",
                "browser_download_url": f"{base}/dl/setup-1.4.0.exe",
            }],
        }
        info_formal = update.check("1.3.0", api=f"{base}/latest", releases_api=f"{base}/releases", strict=True)
        assert info_formal["version"] == "1.4.0" and info_formal["file"] == "BraumBro-Setup-1.4.0.exe"
        info_from_test = update.check("1.3.0-test.38", api=f"{base}/latest", releases_api=f"{base}/releases", strict=True)
        assert info_from_test["version"] == "1.4.0"
    finally:
        httpd.shutdown()
