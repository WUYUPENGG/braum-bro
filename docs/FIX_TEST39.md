# 恢复桌面端日志导出并同步官网反馈教程

## 交接信息

- 日期为 2026 年 12 月 12 日，桌面端分支为 `feat/apple-ui-contract-preview`，基线为 `test.38`（`f10ace4`）。官网仓库为 `../aramhex-web`，基线为 `main`（`409f20f`）。
- 本地标签和 GitHub 最新测试标签均为 `test.38`。下一候选为 `test.39`，本轮未创建标签、未发布。实际发包前重新核对编号。
- 本机临时验证目录为 `/tmp/aramreview.1cBPJ1/`。Qt 离屏截图为 `settings.png`、`export.png`，浏览器截图为 `guide1366.jpg`、`guide390.jpg`、`guide320.jpg`，回归输出为 `regression.log`。没有用户实机日志或 Windows 安装包截图。

## 修改记录

1. 设置页没有导出入口。原实现位于独立分支 `WUYUPENGG/log-export-package` 的 `6f28e57`，未进入已打标签的版本。`test.38` 的 `lolhex/ui/mainwindow.py:640` 只创建了检查更新按钮。移入已有实现，在 `lolhex/ui/mainwindow.py:640–644、660、1279` 恢复「导出日志」与弹窗，固定在设置页右下角「检查更新」上方。
2. 原导出成功提示要求上传 ZIP，官网仅收图片和文字。`lolhex/diagpackage.py:361、452–462` 将日志、运行环境和可选截图保存为本地 BraumBro 诊断包，从脱敏后的日志生成短摘要，未找到日志时明确提示。`lolhex/ui/diagdialog.py:107、150–178` 增加覆盖确认和「复制反馈摘要」。仅点击复制后写入剪贴板，导出不发网络请求。同步更新 CHANGELOG 和 PRIVACY。
3. 官网旧表单与服务端写死旧主仓。官网 `site/src/pages/bug-report.astro:130–141、180、309` 增加操作教程、旧版日志位置、摘要版本识别，并从共享配置读取仓库。官网 `server/server.mjs:705、727、770` 兼容旧页面提交，默认归到 `WUYUPENGG/braum-bro`，保留大小写不同的 NAS 镜像。只在官网服务端归档，不自动公开。数据同步和发布脚本对迁移前的历史包保留旧地址和文件名。

## 验收

- 执行 `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/run_regression.py`。前四道分别通过 66、78、4、164 项。全量 1414 项通过、18 项跳过、0 失败。
- `tests/test_diagpackage.py` 共 12 项，纳入第四道门禁。覆盖入口位置、脱敏与包结构、日志和截图上限、原子写入、取消与覆盖保护、显式复制。另以 Qt 离屏方式实际点击按钮，确认能打开「导出诊断日志」。
- 官网执行 `npm --prefix site run build`、`node --test server/bug-report.test.mjs`、`node scripts/verify_miniprogram.mjs` 均通过。在本地服务使用示例数据验证 320、390、1366 像素宽度下的截图上传、工单提交与摘要版本识别，未提交线上工单。
- 保持设置页固定底栏和原有更新入口。未修改游戏识别、输入、客户端查询或数据署名。

## 后续

Windows 实机外观、正式发布包和官网部署仍待发布流程验证。旧版用户可从便携版 userdata 或安装版应用数据目录手动取相关日志。本记录对应合并前的反馈页，后续 ZIP 选填功能见 FIX_TEST39_SETTINGS.md。截图可能含昵称，提交前须自行检查。
