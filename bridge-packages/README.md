# Robot bridge packages

| Component | Version | Where to find it |
| --- | --- | --- |
| SNAP robot installer | v0.21.1 | [Setup script](../tools/install_robot_bridge.sh) · [Installation guide](../docs/user-manual.md) |
| Zenoh ROS 2 DDS runtime | 1.10.1 · route-listener-v2 | [Package checksums](manifest.json) · [Latest release assets](https://github.com/FCosx/robot-recorder/releases/latest) |

The installer downloads the SNAP scripts and YAML rule support from the pinned setup tag. It can reuse a verified runtime or fetch the matching x86_64 or ARM64 package from the prepared Pi. ROS 2 Humble and Jazzy are supported with glibc 2.35 or newer. The runtime version changes only when the bridge binary changes.

**中文** · 安装请按[使用手册](../docs/user-manual.zh-CN.md)运行 [SNAP 桥接安装器](../tools/install_robot_bridge.sh)。此目录保存 Zenoh 预编译包的校验清单。SNAP 安装器与 Zenoh 内核分别版本管理。已安装 v0.21.0 桥接的机器人无需为本次关机提示更新重装。

**route-listener-v2** retains the listener-lifetime duplication correction and uses live VOLATILE history for Image/CompressedImage routes. Calibration/TF and other non-image retained topics keep their semantics. Source setup provisions bounded 4-MiB DDS receive buffers and persists a sufficient kernel ceiling, including when the runtime ceiling was already sufficient. Higher runtime/managed limits are preserved; unmanaged configuration is not overwritten. No robot routes, publishers or workspaces are changed.

Both architecture packages match those previously validated with the Lenovo/Orin setup; the Pi migration reused the ARM64 receiver and passed bounded capture/reboot checks. This is not a guarantee of complete delivery or performance on every robot. The receiver backend and its own DDS profile are prepared separately by the maintainer. A bridge archive is not the Pi recorder executable or a blank-recorder installer.
