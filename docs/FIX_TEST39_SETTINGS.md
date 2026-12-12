# 设置页重叠修复与日志包分支合并

## 交接信息

- 2026 年 12 月 12 日，在 `feat/apple-ui-contract-preview` 完成修复 `f8fec00`，合入日志包分支 `6f28e57` 后为 `aa55a4c`。基线为 `test.38`（`f10ace4`）。本地 `git tag -l 'test.*' --sort=-v:refname` 最新为 `test.38`，候选 `test.39` 未打标签。
- 原截图与回归日志位于本机临时目录 `/tmp/aramreview.1cBPJ1/`，文件为 `settings.png`、`regression-settings.log`、`regression-merged.log`、`final-web.log`。
- Qt 离屏截图在 `~/.codex/visualizations/2026/12/12/01a26957-404a-7593-9cc4-5860406ef210/` 下的 `settings-980.png`、`settings-700.png`、`settings-667.png`。同目录有官网反馈页 `feedback.jpg` 和外框预览 `shop.html`、`shop.gif`。没有 Windows 实机验证记录。

## 问题与修改

1. “我的水平”下方的说明与开机启动重叠。基线 `lolhex/ui/mainwindow.py:583–584、609–613` 把浮窗开关和输入框同时排在第 15 行，开机启动和查询提示同时排在第 16 行。现于第 607–614 行使用网格当前行数依次追加查询、提示和三个开关，第 426–429 行收紧边距和行距。导出与检查更新仍在固定底栏。
2. 日志包分支与已增强的导出功能都新增了相同文件。保留本地导出、覆盖确认、脱敏摘要及显式复制。官网已合入可选 ZIP 字段，之前只收图片和文字的说明已过时。更新 `lolhex/diagpackage.py:313` 和 `lolhex/ui/diagdialog.py:166`，说明可以单独复制摘要或手动选包。桌面端导出不上传。
3. 官网 `../aramhex-web` 的 `50c04c7` 保留旧站历史和当前页面，`8287e20` 合入选填日志包。`server/server.mjs:726、748、795、838` 统一处理旧 GitHub 仓库名，保留 NAS 镜像。反馈页使用同一份教程，截图仍必填。

## 验收

- `tests/test_settings_footer.py:169` 新增三个窗口尺寸的参数化用例，覆盖单行和双行说明、相邻控件位置与底栏可见性。执行 `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_settings_footer.py tests/test_diagpackage.py`，34 项通过。
- 执行 `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/run_regression.py`，修复后和日志分支合并后各跑一次，均为全量 1417 项通过、18 项跳过、0 项失败。
- 官网执行 `npm --prefix site run build`、`node --test server/bug-report.test.mjs` 和 `node scripts/verify_miniprogram.mjs` 均通过。浏览器在本机测试服务分别提交未附包、附包和选包再移除三种工单，附包与桌面端生成的样本逐字节一致。接口接受 50 MiB 测试体，超出 1 字节返回 413。
- 保留游戏识别、推荐算法、客户端只读行为和数据署名。未修改正式商店外框。预览仅在现有截图上叠加示例标记。

## 后续

待用户验收后再清理分支。没有推送、发布、变更其他工作区或部署官网。上线前需核对线上反向代理的上传上限，发包前需验证 Windows 下的缩放与导出交互。
