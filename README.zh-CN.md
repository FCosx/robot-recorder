# 机器人录制器 · SNAP

[English](README.md) | **简体中文**

机器人突然停止时，关键线索可能出现在**报警前几秒**。SNAP（System Node Acquisition Platform）将选定的 ROS 2 话题录到树莓派 5。用户可以在浏览器中连续录制，也可以按事件保存报警前后的数据。完成首装后，本地录制无需互联网。

[安装手册](docs/user-manual.zh-CN.md) · [事件录制](docs/user-manual.zh-CN.md#event-recorder) · [实测结果](docs/pi-validation.zh-CN.md) · [版本下载](https://github.com/FCosx/robot-recorder/releases)

```mermaid
flowchart LR
    R["机器人 · ROS 2"] -->|Zenoh 有线传输| P["树莓派 5"]
    B["本地浏览器"] <-->|控制与状态| P
    L["LoRa 遥控端"] <-->|可选无线链路| P
    P -->|本地保存| S["SSD · MCAP"]
    S -.->|可选上传| C["云端同步回放"]
```

## 示例 · 排查机械臂突然停止的原因

1. **选取数据。** 在浏览器中勾选相机画面、关节位置、角速度和控制器状态。需要全程记录时，使用普通录制，手动开始和停止。
2. **保存事件。** 开启事件监测后，树莓派在内存中循环缓存数据，默认保存报警前 5 秒和后 10 秒。开启合并时，如果第 8 秒再次报警，同一个包会保留两个标记，录到首次报警后第 18 秒。
3. **同步回看。** 可直接读取本地 MCAP，也可上传云端。点击触发标记，拖动时间轴，同步查看最多四路数据，对照控制器报警、关节运动和相机画面。

## 实测结果

| 台架测试 | 结果 |
| --- | --- |
| 千兆以太网持续录制 | 110 MiB/s 持续 180 秒，保存 39,600 / 39,600 条消息 |
| 静止六轴机械臂，四路 20 Hz 真实数据 | 更新后的树莓派完整保存软件触发前后各 10 秒的 1,600 条消息 |
| 四路 20 Hz 模拟话题触发录制 | 目标 15 秒窗口内的 1,200 条消息全部保存 |
| RealSense D435i | 五路话题共 565 条消息，分为两个 MCAP 文件 |

三项测试分别进行，[验证记录](docs/pi-validation.zh-CN.md)列出了硬件配置和测试条件。本仓库提供操作手册、安装器、接入示例和适用于已配置录制器的版本下载。

## 开始使用

1. 按[首次使用手册](docs/user-manual.zh-CN.md)接线、安装并完成首次录制。每台机器人从 GitHub 安装一次桥接程序，仅用浏览器操作的电脑无需安装。
2. 启动机器人的发布程序。只有一台已注册的机器人在线时自动连接，多台在线时在 **Available topics** 下的 **Robot** 选择一台。每次录制只使用一个来源。
3. 需要保存故障前后数据时，按[事件录制步骤](docs/user-manual.zh-CN.md#event-recorder)点击 **Trigger now** 试录。要自动触发，请按[Trigger 指南](docs/trigger-integration.zh-CN.md)接入机器人回调。
4. 还可以选用 [LoRa 远程控制](docs/lora-remote.zh-CN.md)或[云端上传与回放](docs/user-manual.zh-CN.md#云端录制库)。

## 升级到 v0.18.1

如需保留触发前 10 秒，请更新[已配置的树莓派](docs/recorder-executable.zh-CN.md)，刷新 SNAP Local，选择 **Event Recorder → Before trigger (RAM) → 10 s**。默认仍为 5 秒。已有的 v0.18.0 桥接、LoRa 客户端和 Trigger 配置可继续使用。

如果使用的是 v0.18.0 之前的版本，请在空闲时重新执行手册第 3 步。独立 LoRa 电脑请使用[配套安装包](https://github.com/FCosx/robot-recorder/releases/download/v0.18.1/recorder-lora-remote.pyz)更新，保留原有配对和计数器文件。

[版本与校验值](https://github.com/FCosx/robot-recorder/releases/tag/v0.18.1) · [验证记录](docs/pi-validation.zh-CN.md) · [树莓派维护](docs/recorder-executable.zh-CN.md) · [桥接包](bridge-packages/README.md) · [许可说明](THIRD_PARTY_NOTICES.md)
