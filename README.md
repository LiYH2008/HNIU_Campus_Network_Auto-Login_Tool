# HNIU 校园网自动登录工具

适用于湖南信息职业技术学院校园网的 Windows 客户端，可用自己的校园网账号登录、查看状态和设置断线重连。

## 下载与选版

| 系统 | 推荐版本 |
| --- | --- |
| **Windows 10 / 11（64 位）** | **[下载 v2.0 单文件 EXE](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/raw/refs/heads/main/app/dist/HNIU.By.LiYH.v2.0.exe)** |
| Windows 7 / 8 / 8.1（64 位），或需要回退 | [v1.3 旧版发布页](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/tag/v1.3) |

### v2.0：界面优化与功能修复

- 更新主界面和托盘菜单，支持浅色、深色，集中显示认证状态、网速和网络诊断。
- 修复手动注销后被自动重新登录、切换网卡后状态未及时更新等问题；完善多账号配置和重连设置。
- 需要 Microsoft Edge WebView2 运行时和 .NET Framework 4.8，无须另装 Python。升级前请从托盘退出 v1.3，避免两个版本同时守护；旧版仍可单独下载。
- 已有 Windows 10 x64 离线测试记录；尚未使用真实校园网账号验证 v2.0 门户响应。

[v2.0 使用说明、源码及构建方法](app/v2/README.md)

## v1.3 旧版说明

### 系统要求

- Windows 7 / 8 / 8.1 / 10 / 11（64 位）
- 已连接到校园网（HNIU）Wi-Fi 或有线网络

### 使用教程

1. 打开本仓库的 **Releases** 页面，找到旧版 **v1.3**。
2. 在 Assets 中下载 `HNIU校园网认证客户端 By LiYH v1.3.exe`。
3. 把下载好的 exe 文件**复制到桌面**（或任意你方便找到的位置）。
4. 双击 exe 即可直接运行，无需安装、无需配置。
5. 程序会自动完成校园网认证；登录成功后即可正常访问外网。

> 提示：第一次运行时 Windows SmartScreen 可能会提示“未知发布者”，选择“仍要运行”即可。

### 常见排障

#### 登录超时

如果程序运行后一直卡在“登录中”或提示登录超时：

- 请确认电脑**只连接到了校园网这一个外部网络**。
- 关闭其他可能抢占出口的网络，例如：手机热点、其他 Wi-Fi、VPN、代理软件（Clash / v2ray / 系统代理等）。
- 断开后重新连一次校园网，再双击运行 exe。

#### 其他问题

- 确认当前网络环境确实是湘信职院校园网（HNIU），其他运营商或家庭网络下本工具不适用。
- 如果杀毒软件拦截，请将 exe 加入信任列表后重试。
- 如仍无法登录，可手动在浏览器打开校园网认证页，确认账号密码本身是否可用。

### 许可

本仓库以 **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)** 协议发布。

- **署名 BY**：必须给出适当署名，提供指向本许可的链接，并标明是否对原始内容做了修改。
- **非商业性使用 NC**：不得将本材料用于商业目的。
- **相同方式共享 SA**：基于本材料再创作时，必须以与本协议相同的许可分发。

完整法律文本见 [`LICENSE`](./LICENSE) 或访问 https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans 。