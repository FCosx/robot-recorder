# SNAP · LoRa 远程控制

[English](lora-remote.md) | **简体中文** · v0.21.1

先按[录制器手册](user-manual.zh-CN.md)完成机器人安装。无线电只传命令与状态，传感器数据走以太网，录制包保存在树莓派。操作电脑需要 Linux、Python 3、OpenSSL 和配套 USB 无线电，无需 ROS 或树莓派 IP 地址。

## 在操作电脑上安装或更新

更新前先执行 `python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop` 停止旧控制器。旧版若在终端前台运行，在原终端按 Ctrl+C。保留原配对和计数器文件。

```bash
curl -q -fL --retry 3 --retry-all-errors \
  https://github.com/FCosx/robot-recorder/releases/download/v0.21.1/recorder-lora-remote.pyz \
  -o recorder-lora-remote.pyz &&
python3 recorder-lora-remote.pyz install
```

首次安装时输入维护者私下提供的配对口令。已配对的电脑升级时保留配置和计数器。离线安装可用 U 盘复制安装包，只执行最后一行命令。

## 连接与录制

1. 先装好两端天线再连接无线电，关闭串口终端。在应用菜单打开 **Robot Recorder LoRa**，或执行 `python3 -B ~/robot-recorder/tools/lora_recorder.py open`。
2. 在操作电脑的 [127.0.0.1:8081](http://127.0.0.1:8081/) 等待 **Radio connected**。网页只供本机访问。同一无线电只运行一个控制器。
3. 仅一台机器人在线时自动连接。若提示选择，在 **Available topics** 下的 **Robot** 选一台。核对 **Robot ROS domain**。空闲时点 **扫描域（Scan domains）**，点击结果中的域号即可切换。手动输入域号后需点 **应用（Apply domain）**。点 **Refresh topics** 并勾选话题。按需设置 **Split MCAP files**。
4. 点 **Begin recording** 后等待树莓派确认。结束时点 **Stop recording**，等待文件保存完成。若未收到回复，先查看下一次状态再重试。
5. **Refresh recordings** 列出录制包，**View topics** 查看数量和警告，删除树莓派副本前请确认 **In cloud**。下载请使用树莓派本地网页或[云端录制库](user-manual.zh-CN.md#云端录制库)。

本地与无线电页面共用一个机器人选择。检测到机器人失联后无法开始新录制。普通录制保持原来源，无线电正常时仍可停止。重连后自动更新话题列表，无法补录断连期间未收到的数据。

关闭浏览器不会停止后台控制器。要退出控制器，执行

```bash
python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop
```

## 事件监测

1. 选择要缓存的数据话题并打开 **Event Recorder**。无需勾选触发话题。**Before trigger (RAM)** 和 **After trigger** 均可选 5、10、15、20、30 或 40 秒，默认前 5 秒、后 10 秒。

   触发前选择 15 秒及以上时，启动监测会按近期带宽估算调整内存预算。选择 30 秒时，总带宽建议不超过 **80 MiB/s**，40 秒时不超过 **60 MiB/s**（预留 25% 余量）。先刷新话题查看估算值。没有完整估算时会使用该时长的内存上限，无法保证窗口完整。带宽过高时减少话题或缩短触发前时长。触发后数据持续写入 SSD。
2. 点击 **Start monitoring**，等到 **Ready for a trigger**。此时数据缓存在树莓派内存中。等待机器人上的 [YAML 规则](trigger-integration.zh-CN.md)触发，或点一次 **Trigger now**。手动触发以指令到达树莓派的时间为准。
3. 默认开启 **Merge overlapping triggers**。录制中再次触发或点击 **Extend event** 会延长同一事件包。关闭合并后，录制中的新触发不会排队。
4. 在任一界面点击 **Stop monitoring**，等待树莓派回到空闲。需要调整时长时，先停止再重新启动。点击 **Refresh recordings** 核对保存结果。

监测和普通录制不能同时运行。无线电断开后树莓派继续监测，恢复连接后先核对状态。远程控制事件录制需要树莓派和 LoRa 电脑都更新到 v0.19.3 或更高版本。旧版可用 [SNAP Local](user-manual.zh-CN.md#event-recorder) 操作。

## 常见问题

- **打不开网页**　先启动控制器。要查看前台日志，可运行 `python3 -B ~/robot-recorder/tools/lora_recorder.py remote` 并保留终端。
- **找不到无线电**　检查 `ls -l /dev/ttyUSB*`。有多个转接板时用 `python3 -B ~/robot-recorder/tools/lora_recorder.py open --port /dev/ttyUSB0` 指定实际串口。若权限不足，执行 `sudo usermod -aG dialout "$USER"` 后注销并重新登录。
- **无线电已连接但没有话题**　检查机器人的发布程序和桥接服务。控制器轮询间隔为 1 秒，另有无线电传输延迟。话题与录制列表分批传输，比状态更新慢。无线电连接正常不代表机器人或云端在线。
- **云端**　上传由树莓派执行，树莓派需能访问互联网。详见[上传选项](user-manual.zh-CN.md#云端录制库)。

**仅限 Local** — 查看规则详情请打开本地页的 **Event Recorder → 查看规则**。关机请在套装有线网络内使用本地页的电源按钮。
