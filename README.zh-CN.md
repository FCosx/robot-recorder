# SNAP · 机器人录制器

[English](README.md) | **简体中文**

SNAP（System Node Acquisition Platform）将选定的 ROS 2 话题录到树莓派 5 的 SSD。通过浏览器即可选话题、开始或停止录制、查看消息统计并下载 MCAP 包。完成首装后，本地录制无需互联网。

## 开始使用

1. 按[首次使用手册](docs/user-manual.zh-CN.md)接线、安装并完成首次录制。每台机器人从 GitHub 安装一次桥接程序，仅用浏览器操作的电脑无需安装。
2. 启动机器人的发布程序。只有一台已注册的机器人在线时自动连接，多台在线时在 **Available topics** 下的 **Robot** 选择一台。每次录制只使用一个来源。
3. 需要保存故障前后数据时，按[事件录制步骤](docs/user-manual.zh-CN.md#event-recorder)点击 **Trigger now** 试录。要自动触发，请按[Trigger 指南](docs/trigger-integration.zh-CN.md)接入机器人回调。
4. 还可以选用 [LoRa 远程控制](docs/lora-remote.zh-CN.md)或[云端上传与回放](docs/user-manual.zh-CN.md#云端录制库)。

## 升级到 v0.18.0

先由维护者更新树莓派。空闲时在每台旧版机器人上重新执行一次手册第 3 步。独立 LoRa 电脑请使用[配套安装包](https://github.com/FCosx/robot-recorder/releases/download/v0.18.0/recorder-lora-remote.pyz)更新，保留原有配对和计数器文件。

[版本与校验值](https://github.com/FCosx/robot-recorder/releases/tag/v0.18.0) · [验证记录](docs/pi-validation.zh-CN.md) · [树莓派维护](docs/recorder-executable.zh-CN.md) · [桥接包](bridge-packages/README.md) · [许可说明](THIRD_PARTY_NOTICES.md)
