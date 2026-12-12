# 好哥们布隆（BraumBro）

英雄联盟国服「海克斯大乱斗」桌面助手。

- **英雄胜率与选人推荐**：选英雄时自动识别你和队友的英雄，显示胜率、评级、阵容补位建议与避坑预警（支持纯只读本机 LCU 战绩查询，可一键关闭）。
- **海克斯三选一推荐**：按本英雄胜率、版本改动提醒与已重随状态推荐最优海克斯，并支持 Tab 记分板 3×2 海克斯图标双重巩固校正。
- **实时动态出装与针对策略**：融合海克斯联动出装、命运之武器提权、敌方威胁（破盾巨蛇之牙 / 定位匹配重伤）、本机 `2999` 只读实时属性（暴击溢出提醒 / 750g 属性锻造建议），并在商店内提供 LoL 主题视觉选框。
- **游戏内小地图对齐浮窗**：默认对齐右下角小地图，支持自由拖拽浮球与低配省电模式。
- **外服**：繁中客户端（台服等）免设置即用；日服、美服、欧服等可在设置里切换游戏语言（韩服不支持）。

严格遵守游戏客户端只读红线：仅截屏识别，且本机 LCU / `127.0.0.1:2999` 均为可选、可一键关闭的纯只读 `GET` 白名单，绝不执行任何写操作、读内存、注入或模拟按键。

## 下载

- GitHub Releases：[WUYUPENGG/braum-bro/releases](https://github.com/WUYUPENGG/braum-bro/releases)
  - `BraumBro-Setup-<版本>.exe`：安装版，支持软件内「检查更新」自动校验 SHA-256 并升级
  - `BraumBro-Portable-<版本>.zip`：便携版，解压即用

游戏需设为**无边框**或**窗口化**。Windows SmartScreen 提示时点击「更多信息」→「仍要运行」。

排查问题时，可在 `BraumBro.exe` 旁或数据目录放一个空的 `debug.txt`，从托盘退出后重开。日志位于数据目录（便携版为程序旁的 `userdata`，安装版为 `%APPDATA%\BraumBro`；首次从旧版迁移时会自动复制旧 `%APPDATA%\AramHex` 配置）。

## 数据与开源协议

- 胜率统计与命运之武器装备参考：海克斯大乱斗统计数据（[github.com/czgreat/aramhex-data](https://github.com/czgreat/aramhex-data)），协议为 [CC BY-NC 4.0](https://github.com/czgreat/aramhex-data/blob/main/LICENSE)（非商用）。
- 英雄、海克斯、装备资料与版本公告：来自腾讯/英雄联盟官方公开数据。
- 源码基于 [MIT](LICENSE) 协议开源（衍生自开源项目 `aramhex`）；第三方组件声明见 [NOTICE.md](NOTICE.md)。

## 从源码运行

Windows 10/11 64 位，Python 3.13：

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m lolhex
.venv\Scripts\python -m pytest
```

非官方非商用工具，与腾讯、Riot Games 无关。
