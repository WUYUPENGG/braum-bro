# 海克斯原图与卡牌交互验收

2026-12-14，分支 `codex/official-augment-cards`，客户端基线 `7e3b140`，含商店 P0。最新已用标签为 `test.39`。候选 `test.40` 未创建，发布前由脚本重新核对编号。

## 问题与改动

1. 基线 `lolhex/data/tencent.py:143` 优先选择小图，`lolhex/ui/cards.py:223–287` 将图形重新着色并添加底板，导致等级色和原有轮廓变化。现在优先读取[腾讯公开清单](https://game.gtimg.cn/images/lol/act/img/js/kiwi/kiwi_augments.json)的 `large_Icon`。运行 `.venv/bin/python scripts/update_augment_art.py` 可重建离线包。脚本对清单缺失的旧条目使用内置资料中的同名大图路径，核验统计覆盖、文件来源和 PNG 格式。打包路径见 `packaging/lolhex.spec:24–25`。
2. `lolhex/ui/augment_card.py:37–105` 仅等比缩放原图。压缩包收录 245 个 ID、201 张去重 PNG，完整覆盖统计库 237 条。官方共用素材保留原样。更新后遇到未知 ID 时，按现有联网偏好单独缓存大图，无法取得时保留名称。局内记分板继续使用独立的 `augment_icons.json`。
3. 基线 `lolhex/ui/cards.py:1288` 的静态榜单缺少常驻原图和可翻转的说明区。现在 `AugmentsBoard` 仍按现有增幅排序、过滤低样本并保留版本提示。三列时首选居中，窄窗优先按排名排布。点击、空格或回车切换卡牌下半区，Esc 返回，低配直接切换。标题和图标常驻，长说明悬停查看。主窗口深色背景见 `lolhex/ui/mainwindow.py:1696`，低配不绘制背景。
4. 基线 `lolhex/ui/mainwindow.py:1690` 的当前选卡结果仅显示文字。现按识别槽位显示相应原图，待识别时隐藏旧图，未选卡时收起空框。浮窗绘制、商店检测、键鼠输入与推荐计算未改动。

## 验收与后续

- `.venv/bin/python scripts/run_regression.py --fast` 四道门禁通过。完整 `.venv/bin/python scripts/run_regression.py` 五道门禁通过，1438 项通过、18 项跳过、0 失败。日志在本机 `/tmp/aramreview.1cBPJ1/augs-fast.log` 和 `augs-full.log`。
- 新增 `tests/test_official_augment_cards.py` 的 4 项测试已纳入 Gate 4，覆盖原图哈希与全量解码、翻转中断及图标像素、低配筛选与刷新、重新识别时旧图隐藏。
- Mac 离屏 Qt 与本地 Chrome 截图在 `/Users/wuyupeng/.codex/visualizations/2026/12/14/01a26957-404a-7593-9cc4-5860406ef210/live/`。查看 `dark-prismatic.png`、`dark-flip.png`、`dark-gold.png`、`dark-silver.png` 和 `website-1440.png`。官网示例的 11 张 PNG 与离线包逐字节相同，27 条记录已核对样本数和胜率。
- 保持只读，不增加局内动画、键盘监听或对游戏客户端的写入。离屏回归无法代替 Windows 实机验收。发布前仍需在 Windows 验证高 DPI、离线图标、低配翻牌及商店 P0 的延迟和连续开关指标。未发包、未同步 NAS。
