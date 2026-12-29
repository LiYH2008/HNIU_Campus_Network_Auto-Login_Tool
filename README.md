# HNIU 校园网客户端 v1 · 社区维护分支

**v1 已停止官方维护，仍接受 Issue 和针对本分支的 Pull Request。** Windows 10 / 11 x64 用户请优先使用 [主线版本](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/tree/main)。

[下载历史版本 v1.3](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/tag/v1.3) · [提交 Issue](https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/issues/new)

## 旧设备与社区贡献

若设备达不到 Windows 10 / 11 x64 的要求，可以 Fork 本仓库并保留 v1 分支，自行适配旧系统或其他架构。历史安装包为 x64，不能保证在旧系统或 32 位设备上运行。

本分支基于 v1.3 标签，补入本地保存的 Python/Tkinter 客户端和图标。未获取到地址时的固定 IP 和 MAC 已替换为“未获取”。历史发布附件未改动，源码未与历史 EXE 做逐字节构建比对。

1. Fork 时取消仅复制默认分支的选项，切换到 v1 并建立自己的修复分支。
2. 使用与目标系统兼容且包含 Tkinter 的 Python。在 app 目录运行 `python hniu_client.py`。如需打包，安装兼容的 PyInstaller 后执行以下命令。
3. 提交 PR 时将目标分支设为 **v1**，说明系统版本、架构、构建环境和测试结果。提交 Issue 时请在标题加上 [v1]，并隐去账号、密码、IP 和 MAC。

```powershell
python -m PyInstaller --onefile --windowed --icon app.ico --add-data "app.ico;." --name HNIU-v1 hniu_client.py
```

仅供湖南信息职业技术学院校园网使用。请遵守校园网络使用规范。作者 LiYH。遵循 [CC BY-NC-SA 4.0](LICENSE)。
