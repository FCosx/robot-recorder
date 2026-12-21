# SNAP · 树莓派维护

[English](recorder-executable.md) | **简体中文**

普通用户请按[使用手册](user-manual.zh-CN.md)操作。[v0.17.0 ARM64 归档](https://github.com/FCosx/robot-recorder/releases/tag/v0.17.0)是已配置树莓派 5 的维护组件，运行环境为 Ubuntu 24.04.5、Python 3.12.3 和 ROS 2 Jazzy。空白设备还需配置系统服务、依赖、存储和外部资源。

| 项目 | 内容 |
| --- | --- |
| 构建 | `20261221.reconnect1-6d57d6fba140` |
| ELF 大小 | 2,384,088 字节 |
| SHA-256 | `8d425a9112cb03f05da8842d8a7d6e1fbe6c46305bb1867123ef31a1c2b3ffd0` |
| 入口 | `/opt/robot-recorder/current/robot-recorder` |

1. 空闲时停止传输，保留当前安装、设备身份、配置、配对计数器和存储挂载，核对发布校验值。回滚时保留最新计数器。
2. 按维护流程配套部署可执行文件、网页、辅助程序和资源。来源选择服务控制 TCP 7447 的机器人接入，`robot-recorder.service` 与 `robot-recorder-bridge.service` 都需要 `snap-source-gate.conf` 配置。先部署配套来源服务再启用选择功能。归档提供服务模板，实际设备另行配置外部资源与私有信息。
3. 核对版本与服务。按手册分别更新旧版机器人和 LoRa 电脑。云端服务单独维护。

```bash
/opt/robot-recorder/current/robot-recorder --version
systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service robot-recorder-lora.service
```

实测数据见[验收记录](pi-validation.zh-CN.md)。编译不保护凭据，请在发布包以外保管凭据。
