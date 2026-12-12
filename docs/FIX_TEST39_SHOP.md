# 商店重点推荐动效接入

## 交接信息

- 2026 年 12 月 12 日，开发分支 `codex/shop-smooth-frames`，本地主线基线 `1c76ebb`。`git tag -l 'test.*' --sort=-v:refname` 最新为 `test.38`，候选 `test.39` 未打标签。
- 本机临时验证目录为 `/tmp/aramreview.1cBPJ1/`，见 `qt-shop-tests.log`、`qt-shop-regression.log`、`qt-check-motion.log`、`shop-live-check.log`、`qt-settings-shop.log`。
- `~/.codex/visualizations/2026/12/12/01a26957-404a-7593-9cc4-5860406ef210/` 下的 `shop-client.mp4`、`shop-client.gif` 和 `shop-client.png` 为 Qt ShopLayer 使用项目商店截图和示例推荐数据的离屏输出。`shop-settings.png` 为设置页截图。视频为三种样式并排的循环演示，每次循环重新触发锁定。无 Windows 实机记录。

## 改动

1. 初版网页演示在光轨上绘制多段短线和散点，产生颗粒感。基线客户端 `lolhex/ui/frame_styles.py:223、268` 使用矩形周长和独立光斑，且 `phase * 0.55` 在周期边界会跳变。现于第 186 行按圆角路径弧长定位对称双星，使用锥形渐变沿完整路径绘制光带。第 222 行绘制呼吸羽翼和冠冕，第 256 行绘制一次性四角锁定。
2. 基线 `lolhex/ui/overlay.py:1019、1052–1053、1205` 统一 33 毫秒定时器、整窗刷新，星光位置依赖识别顺序。现在第 1033–1082 行按推荐身份和单调时钟驱动，循环周期 2.4 秒，锁定时长 0.68 秒。三种新效果按 16 毫秒请求刷新，动画只申请更新重点推荐框及导航框附近区域。第 1239–1246 行使用稳定的装备编号分配相位，第 1276 行让重点推荐标签下移 2 像素，避免挡住底部星芒。标签仍占用图标下方的原价位区域。
3. 保留 `frame_style` 配置与默认值。设置页复用 `lolhex/ui/mainwindow.py:497–506` 的选取框风格下拉菜单。棱彩圣殿、海克斯精工、战术战徽依次对应双星环流、羽翼冠冕、瞬时锁定。保留极地霜刻与极简经典。低配省电、极简经典、无重点推荐、商店关闭时停用商店动画。未修改三选一绘制逻辑、装备推荐算法、客户端读取和游戏输入行为。

## 验收

- 新增 `tests/test_shop_motion.py` 共 6 项，纳入 `scripts/run_regression.py` 第四道门禁。覆盖图标中心透明、静态模式、周期接缝、单次锁定、局部刷新与计时。
- 执行 `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_shop_motion.py tests/test_test33_frame_styles.py tests/test_batch2_vision.py tests/test_settings_footer.py`，73 项通过。
- 临时 Qt 验证覆盖 100%、125%、150%、200% 缩放下三种效果、三种图标尺寸、每周期 144 个取样时刻。图标中心及内侧四角采样均透明。12 件装备的事件循环验证了局部刷新与锁定停表。独立临时配置验证界面选择、保存、引擎快照和商店层切换。
- 执行 `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/run_regression.py`，五道门禁全部通过。全量 1423 项通过，18 项跳过，0 项失败。

## 后续

发布前在 Windows 无边框对局复核帧率、标签位置与多屏缩放。保留所有原分支和工作区供验收。本轮未推送或发布。
