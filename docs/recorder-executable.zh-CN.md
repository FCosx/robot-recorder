# SNAP · 树莓派维护

[English](recorder-executable.md) | **简体中文**

普通用户请按[使用手册](user-manual.zh-CN.md)操作。[v0.21.1 ARM64 归档](https://github.com/FCosx/robot-recorder/releases/download/v0.21.1/robot-recorder-linux-aarch64.tar.gz)是已配置树莓派 5 的维护组件，运行环境为 Ubuntu 24.04.5、Python 3.12.3 和 ROS 2 Jazzy。空白设备还需配置系统服务、依赖、存储和外部资源。

升级后用 `ip -4 -brief address show dev wlan0` 核对地址。在有线设备打开 **SNAP Local**，点击时间同步信息旁的 **Wi-Fi**，查看网络名称、地址和二维码。手机连上同一网络后扫码，或点击 **复制地址**。本地页无需登录，请使用允许设备互访的可信网络。

| 项目 | 内容 |
| --- | --- |
| 构建 | `20261228.power-8f32b268d830` |
| ELF 大小 | 3,201,384 字节 |
| SHA-256 | `9503cea4c41dcc91dd53f76ac5c0e3253411580b664432daf15a4e8fb8e25a48` |
| 入口 | `/opt/robot-recorder/current/robot-recorder` |

将 `snap-normal-recorder` 和 `snap-event-engine` 作为可执行文件，与 `robot-recorder` 放在同一版本目录。配套部署 `index.html` 到树莓派录制器网页目录，保留匹配的来源选择与校时服务。回退时同时回退两个助手和页面。

1. 空闲时停止传输，保留当前安装、设备身份、配置、配对计数器和存储挂载，核对发布校验值。回滚时保留最新计数器。
2. 按维护流程配套部署可执行文件、网页、辅助程序和资源。来源选择服务控制 TCP 7447 的机器人接入，`robot-recorder.service` 与 `robot-recorder-bridge.service` 都需要 `snap-source-gate.conf` 配置。先部署配套来源服务再启用选择功能。归档提供服务模板，实际设备另行配置外部资源与私有信息。
3. 核对版本与服务。按手册分别更新旧版机器人和 LoRa 电脑。云端服务单独维护。

同时更新主程序和网页。桥接早于 v0.21.0 时，在机器人空闲时升级以启用域扫描和规则详情。自动触发请按 [YAML 接入指南](https://github.com/FCosx/robot-recorder/blob/v0.21.1/docs/trigger-integration.zh-CN.md)配置规则，再检查 Event Recorder 中的自动触发状态。要在 LoRa 控制事件监测，请一起更新 Pi 的 LoRa 服务和[操作电脑](https://github.com/FCosx/robot-recorder/blob/v0.21.1/docs/lora-remote.zh-CN.md)。旧客户端仍可查看基本监测状态。

### 有线网页关机

仅在可信的套装局域网启用。直连 eth0 子网的客户端无需 PIN，接入同一网段的无线网桥客户端也可能具备权限。按归档内 `power/README.md` 配置。先用 `visudo -cf` 校验，将 `power/snap-recorder-power` 安装到 `/etc/sudoers.d/`（root 所有，0440），将 `power/snap-wired-power.conf` 安装到 `/etc/systemd/system/robot-recorder.service.d/`（root 所有，0644）。执行 `systemctl daemon-reload`，空闲时重启录制服务。验证时打开确认框后取消。回滚时同时移除这两个配置并重新加载、重启服务。

```bash
/opt/robot-recorder/current/robot-recorder --version
systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service robot-recorder-lora.service
```

实测数据见[验收记录](pi-validation.zh-CN.md)。编译不保护凭据，请在发布包以外保管凭据。
