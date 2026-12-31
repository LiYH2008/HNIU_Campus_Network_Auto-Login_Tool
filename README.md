# HNIU 校园网自动登录工具

湖南信息职业技术学院校园网 Windows 客户端。使用自己的校园网账号登录、查看连接状态和实时网速，掉线时可自动重连。

**[下载 v2.0.6 单文件 EXE](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/download/v2.0.6/HNIU.By.LiYH.v2.0.6.exe)** · [更新记录](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/tag/v2.0.6) · [使用与构建说明](app/v2/README.md) · [反馈问题](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/issues)

**v2.0.6 新增界面动效。** 首页云层缓缓移动，连接成功时状态灯扩散一次。切换页面时卡片依次淡入，网速曲线从左向右展开。关闭 Windows 动画效果后，这些动效也会停用。

从 v2.0.5 起，客户端会在发现新版时弹窗显示 GitHub 更新日志。点击“去更新”可用默认浏览器打开下载页。关闭弹窗后，仍可点击右上角的“发现新版本”再次查看。

使用 v2.0.4 及更早版本的用户请先从上方链接手动下载 v2.0.6。

## 版本与维护

| 版本 | 适用环境 | 维护状态 |
| --- | --- | --- |
| [v2 主线](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/tree/main) | Windows 10 / 11 x64，需要 WebView2 运行时和 .NET Framework 4.8 | 持续维护 |
| [v1 旧版](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/tree/v1) | 旧设备适配参考，提供 [v1.3 历史下载](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/tag/v1.3) | 停止官方维护，仍接受 Issue 和 PR |

**v1 不再由作者主动维护。** 如果你的设备不满足 Windows 10 / 11 x64 的要求，可以选择 [v1 分支](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/tree/v1)，Fork 后自行维护或适配。欢迎提交修复，创建 Pull Request 时请将目标分支设为 **v1**。历史安装包为 x64，不保证兼容更早的 Windows 或 32 位设备。

旧版问题仍可[提交 Issue](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/issues/new)。请在标题中标注 **[v1]**，附上系统版本、架构和复现步骤。截图请遮挡账号、IP 和 MAC，不要上传密码或配置文件。

## 快速开始

1. 连接校园 Wi-Fi 或有线网络。如有旧版正在运行，先从托盘退出客户端。退出客户端不会主动注销校园网。
2. 下载 EXE，放到固定目录后双击运行，无需安装 Python。v2.0 系列共享本机配置。升级后如需开机启动，请在设置中确认启动项已指向新版。
3. 输入学号或工号、密码，选择运营商，点击登录。勾选记住账号和密码后，可设置默认账号、自动登录和重连间隔。
4. 遇到连接问题时，打开“网络详情”运行“一键网络诊断”，查看网卡、代理、认证网关和外网检测结果。

## 界面与功能

| 浅色 | 深色 |
| --- | --- |
| ![浅色首页](app/v2/preview/home-light.png) | ![深色首页](app/v2/preview/home-dark.png) |
| ![浅色设置](app/v2/preview/settings-light.png) | ![深色设置](app/v2/preview/settings-dark.png) |

- **网络统计**　网络详情显示认证服务器统计及读取时间，数据可能延迟更新。首页和悬浮球显示 Windows 网卡实时网速。
- **主题**　设置页可选跟随系统、浅色、深色。首页、详情、弹窗、悬浮球和托盘菜单同步切换。
- **悬浮球**　左侧显示认证状态，右侧显示实时上传和下载速度。单击打开首页，拖动调整位置，右键可关闭。透明度可调，关闭后可从托盘重新开启。
- **断线重连**　可选关闭或每 1、5、10 分钟检查。临时失败时逐步延长重试间隔，手动登录可跳过等待。主动注销或认证被拒后暂停自动重试。

![悬浮球与托盘菜单](app/v2/theme-preview.png)

预览使用模拟数据。已通过 39 项离线测试和单文件 EXE 自检，尚未使用真实校园网账号验证本次发布。凭据通过 Windows DPAPI 保存在本机，认证沿用校园网门户的 HTTP 接口。请遵守校园网络使用规范。

## 许可

作者 LiYH。采用 [CC BY-NC-SA 4.0](LICENSE)，使用和改编请署名，仅限非商业用途，衍生作品需以相同方式共享。
