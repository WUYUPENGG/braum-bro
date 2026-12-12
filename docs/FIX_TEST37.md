# test.37 修复与仓库迁移记录（好哥们布隆 / BraumBro）

- **日期**：2026-12-12
- **所在分支**：`feat/apple-ui-contract-preview`
- **基线版本 / 目标标签**：`1.3.0-test.36` (`41d408d`) → **`test.38`**（新主仓库：`https://github.com/WUYUPENGG/braum-bro`；`test.37` 在 Windows CI 上命中仅限 PowerShell 7 的 `tests/test_package.py` 旧 `AramHex.exe` 断言失败未发包，修复后按不复用标签规则顺延至 `test.38`）
- **实机反馈来源**：用户反馈两点问题并决定整体迁移到独立新仓库：
  1. 在 APP 设置页点击「检查更新」时提示「这不是官方安装包，不会自动更新」；
  2. 现有 APP 的程序名、安装包/便携包名、文件属性、安装目录与自启项等仍显示旧名 `AramHex`；
  3. 选定新 GitHub 仓库名 **`braum-bro`**（`WUYUPENGG/braum-bro`），所有打包产物与更新链接全面指向新仓库。

---

## 一、逐项改动明细

### 1. 品牌与系统标识全面统一为「好哥们布隆 / BraumBro」
- **问题现象**：此前仅替换了窗口标题/托盘/关于页中文名称，EXE、压缩包、安装包 `AppId`、右键详细信息、安装目录、自启项与单实例锁仍为旧 `AramHex` / `haidoubangshou`。
- **具体改动**：
  - `lolhex/__init__.py`：新增 `APP_NAME = "好哥们布隆"`、`APP_SLUG = "BraumBro"`、`EXE_NAME = "BraumBro.exe"`；`GITHUB_REPO` 切换至 `"WUYUPENGG/braum-bro"`；保留 `DATA_REPO = "czgreat/aramhex-data"`（遵守 CC BY-NC 4.0 数据署名）。
  - `lolhex/config.py`：`APP_DIR_NAME = "BraumBro"`，支持 `BRAUMBRO_HOME` 优先并兼容 `ARAMHEX_HOME`；新增 `_migrate_legacy_config()`，首次切换至 `%APPDATA%\BraumBro` 时若存在旧 `%APPDATA%\AramHex\config.json`（及 `avoid_list.json`、`player_notes.json`）则自动平滑复制一份（不删除旧目录，不覆盖已有新配置）。
  - `lolhex/ui/autostart.py`：`NAME = "BraumBro"`，开启/关闭自启时同步清理残留旧项 `AramHex` 防双开。
  - `lolhex/ui/overlay.py`：`SINGLE_INSTANCE = "braumbro-single-instance"`。
  - `lolhex/patch.py`：`PATCHABLE_PREFIXES[0]` 切换为 `"BraumBro.exe"`（`is_patchable()` 同时兼容旧 `"AramHex.exe"`），`UNINSTALL_KEY` 更新为独立新 GUID `{8F4C2A6E-9B7D-4E53-A1C8-5D3E7F2B4A91}_is1`。
  - `packaging/lolhex.spec`、`packaging/version_resource.py`、`packaging/LolHex.iss`、`packaging/build.ps1`、`packaging/package.ps1`、`packaging/launcher.py`：
    - 输出程序目录 `build\dist\BraumBro\BraumBro.exe`，EXE 属性更新为 `ProductName="好哥们布隆 (BraumBro)"` / `OriginalFilename="BraumBro.exe"`；
    - Inno Setup 启用全新独立 `AppId={{8F4C2A6E-9B7D-4E53-A1C8-5D3E7F2B4A91}`、`AppPublisher=WUYUPENGG`、安装目录 `{localappdata}\Programs\BraumBro`、安装包 `BraumBro-Setup-<版本>.exe`、便携包 `BraumBro-Portable-<版本>.zip`；所有仓库/下载页链接统一指向 `https://github.com/WUYUPENGG/braum-bro`。

### 2. 移除上游闭源更新门禁，直连 `WUYUPENGG/braum-bro` GitHub Releases
- **问题现象**：点击「检查更新」弹窗提示「这不是官方安装包，不会自动更新」。
- **实锤根因**：`lolhex/update.py:211` 与 `lolhex/ui/mainwindow.py:1335` 依赖上游闭源打包标记 `official.updatable()`，开源构建恒为 `False`，直接抛出 `NotOfficial` 而不访问 GitHub Releases。
- **具体改动**：
  - `lolhex/update.py`：
    - 移除 `official.updatable()` 阻塞门禁，所有 `BraumBro` 构建均可直接查询 `https://api.github.com/repos/WUYUPENGG/braum-bro/releases/latest`；
    - `FILE_RE` / `PORTABLE_RE` 支持识别 `BraumBro-Setup-*.exe` 与 `BraumBro-Portable-*.zip`（保留 SHA-256 强制校验，兼容旧 `AramHex-*` 单测）；
    - 正式版（如 `1.3.0`）严格只检查正式 Release，忽略 prerelease；测试版（如 `1.3.0-test.37`）优先检查更新的正式 Release，若无更新正式版则继续检查 `/releases?per_page=10` 中更新的 `test.*` 预发布；
    - 下载临时目录更新为 `braumbro-update`。
  - `lolhex/ui/mainwindow.py`：
    - `_check_failed()` 去掉「这不是官方安装包，不会自动更新」提示，网络异常时明确提示检查网络并提供「打开下载页」按钮直达 `WUYUPENGG/braum-bro/releases`；
    - `_update_found()` / `_start_update()` / `_offer_manual()` 优化便携版与安装版分流：安装版点击「立即更新」自动从 GitHub 下载 `BraumBro-Setup-*.exe`、校验 SHA-256 并静默安装重启；便携版点击「去下载」直接打开对应版本 Release 页面；无网盘配置时不再弹出重复按钮，改为单一「前往 GitHub 下载」按钮；
    - `_apply_patch()` 改用 `EXE_NAME`（`BraumBro.exe`）。

### 3. CI 工作流升级与 GitHub 新仓库迁移
- `.github/workflows/package.yml`：启用独立 `AppId` 后，`test.*` 标签触发默认同时打包 **安装版 `BraumBro-Setup-*.exe` + 便携版 `BraumBro-Portable-*.zip` + `SHA256SUMS.txt`** 并发布至 `WUYUPENGG/braum-bro` Prerelease。
- `.github/workflows/release.yml`：恢复 `v*` 标签自动校验、全量测试、打包双产物（Setup + Portable + `SHA256SUMS.txt`）并发布正式 GitHub Release。
- `README.md`、`AGENTS.md`：更新仓库地址、产物命名、双推配置与项目约定；保留 `LICENSE`、`NOTICE.md` 及统计数据 CC BY-NC 4.0 署名。
- Git 远端迁移：新建公开仓库 `https://github.com/WUYUPENGG/braum-bro`，将本地 `origin` 更新为双推 `https://github.com/WUYUPENGG/braum-bro.git` + `http://oauth2@192.168.31.159:9980/wuyupeng/aramhex.git`（NAS GitLab / Jenkins CI 零中断继续运行）。

---

## 二、验收与不变量检查

- **5 道门禁全量回归**：`.venv/bin/python scripts/run_regression.py` 全部通过（退出码 `0`）：
  - Gate 1：`66 passed`
  - Gate 2：`78 passed`
  - Gate 3：`4 passed`（静态审计同步放行公开仓库名 `WUYUPENGG/braum-bro`，继续严禁局域网 IP、NAS 账号 `wuyupeng123`、个人本机路径与任何 LCU/2999 写操作）
  - Gate 4：`152 passed`
  - Gate 5：**`1402 passed, 18 skipped`**（0 失败）
- **新增 / 更新测试**：
  - 新增 `tests/test_test37_braumbro_migration_and_update.py`（3 项专项回归：品牌/打包/AppId 审计、旧配置平滑迁移、无 `_official` 模块下正式版与测试版检查更新）并接入 Gate 4；
  - 同步更新 `tests/test_autostart.py`、`tests/test_official_module.py`、`tests/test_regression_perf_and_vision.py`。
- **合规红线检查**：严格只读客户端白名单与 CC BY-NC 4.0 数据署名全部守住。
