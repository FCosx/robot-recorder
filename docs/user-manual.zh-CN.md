# 机器人数据记录器使用手册

[English](user-manual.md) | **简体中文**

**机器人发布话题，树莓派将数据录到 SSD，浏览器负责控制。** 本手册适用于已配置好的树莓派／路由器／交换机套装，机器人需已有 ROS 2 **Humble 或 Jazzy**、Python 3 和 curl。首次安装需联网，日常本地录制不需要互联网。

## 首次使用

### 1. 接线并通电

保持树莓派的 SSD 连接，给树莓派、路由器和交换机通电。套装交换机连接**机器人的以太网口或原有交换机**，路由器使用 **LAN 口**。保留机器人原有 IP 和 Wi-Fi 设置。树莓派若一直只有红灯，按一下电源键。

### 2. 启动机器人的话题

启动平时使用的传感器和 ROS 发布程序，保持运行。

### 3. 在机器人上安装桥

在**机器人终端**用正常 ROS 用户运行，从 **GitHub** 下载，不从树莓派下载：

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/main/tools/install_robot_bridge.sh \
  -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh
```

如有提示，输入**机器人的 sudo 密码**。安装器自动识别 ROS／域、处理连接并安装预编译桥，无需编译或加载工作空间。等待 **Setup complete**；出现 **FAIL** 时先处理再录制。

以后桥会开机自动启动。安装完成可关闭终端，不要再手动启动第二个桥。

### 4. 安装完成后打开网页

- **在机器人上**：从应用菜单打开 **Robot Recorder**，或访问 [http://192.168.1.182:8080](http://192.168.1.182:8080)。
- **单独用有线笔记本**：与套装建立有线连接后使用同一地址；打不开时看文末排查。
- **单独用 Wi-Fi 笔记本**：若**树莓派和笔记本已连接同一 Wi-Fi**，在笔记本浏览器打开 `http://PI_WIFI_IP:8080`，把 `PI_WIFI_IP` 换成**树莓派的 Wi-Fi 地址**，笔记本无需插网线。`192.168.1.182` 是树莓派的有线地址。

- **通过 NoMachine**：连接机器人桌面，使用机器人的浏览器；下载文件保存在机器人上。

仅打开网页的电脑不需要安装 ROS 或桥。**机器人到树莓派的以太网／Zenoh 数据链路仍需连接。**

## 日常录制

完成首次安装后，每次给套装和机器人通电、启动发布程序，再打开网页即可。

1. 等待 **Ready to record**。检查 **Robot ROS domain**；若不正确，在空闲时填写发布器的域并点击 **Apply domain**，设置会跨重启保存。
2. 点击 **Refresh topics**，勾选话题。需要切包时，在 **Split MCAP files** 填写大小或时长；两项留空则不切包。
3. 点击 **Begin recording** 开始。
4. 点击 **Stop recording**，等待收尾完成再断开设备。
5. **View topics** 查看消息数／频率；**Download** 下载 TAR；**Delete** 永久删除 Pi 上的副本。下载保存到**运行浏览器的电脑**。

### 安全关机

先结束录制和传输，再从能够访问树莓派的电脑运行：

```bash
ssh -tt recorder@192.168.1.182 'sudo poweroff'
```

通过 Wi-Fi 访问时，替换为树莓派的 Wi-Fi IP。树莓派密码向维护者获取。等待关机完成后再移除电源。

## 可选增强：LoRa 控制

按 [LoRa 远程控制说明](lora-remote.zh-CN.md) 设置。远端笔记本无需 Pi IP 或现场网络，即可选话题、开始／停止及查看状态。传感器数据仍走机器人到 Pi 的链路，LoRa 不传 bag。

## 云端上传（可选）

在 **Recordings on the recorder** 中，使用 **Refresh recordings** 旁的控制：

- 默认 **Manual upload**：在已完成的录制上点击 **Upload to cloud**。
- 开启 **Automatic upload** 并确认后，Pi 空闲时自动上传，包括以前保存的录制。
- **Stop uploads** 停止压缩、传输及排队任务，返回手动模式；点击 **Resume upload** 可继续。

新增上传／开启自动模式需要 **Cloud connected**；云端不可用时，只要记录器／无线电连接正常，仍可停止或切回手动。Pi 自身需联网。上传前无损压缩 MCAP，录制始终优先。**Uploaded to cloud** 表示校验通过；本地原文件由用户决定是否删除。

## 云端网页

在任何能上网的设备打开 [https://154.8.234.96](https://154.8.234.96)。向维护者申请个人账号，登录资料私下提供。首次登录若提示修改密码，请设置至少 12 个字符的新密码。

在 **Recording library** 搜索录制，使用 **View topics** 或 **Download bag**。**Preview data** 可选 **Single topic** 或 **Synchronized**（最多四话题），选择画质后点击 **Start preview**。用 **Pause/Resume** 或拖动时间轴查看，同步面板一起更新。

下载保存到运行浏览器的设备。解压 TAR 后，保持 `metadata.yaml` 与其引用的全部 `.mcap` 分段在同一文件夹。公用电脑用完请退出登录。

## 常见问题

仅遇到问题时展开。标注**机器人**的命令，用安装桥的账号运行；**Pi** 命令在树莓派执行。

<details>
<summary>Wi-Fi、NoMachine 或网页连接</summary>

- **查 Pi Wi-Fi 地址**：在**树莓派**运行 `ip -4 -brief address show dev wlan0`，使用地址时去掉 `/24`。没有 IPv4 地址时，此方式尚不可用。访客 Wi-Fi／客户端隔离可能阻止互访；同一 Wi-Fi 不代表能访问 Pi 的有线地址。
- **NoMachine**：两台电脑已安装 NoMachine 后，连接**机器人桌面**，用**机器人的浏览器**打开有线网页。[NoMachine 指南](https://www.nomachine.com/support/documents/getting-started-with-nomachine)。此时下载存在机器人上；希望在自己设备预览／下载，可上传云端后用自己设备的浏览器访问。关闭 NoMachine 不会停止录制。
- **测试连接**：在运行浏览器的电脑上执行；通过 NoMachine 时即**机器人**：

```bash
ip -4 route get 192.168.1.182
curl -q --noproxy '*' -fsS --connect-timeout 3 --max-time 6 \
  http://192.168.1.182:8080/api/status
```

Wi-Fi 访问时，两条命令均换成 Pi 的 Wi-Fi IP。返回状态 JSON 表示服务可达。仅浏览器出现 **502** 时，可为 Pi IP 设置代理直连。服务不可用时检查 Pi 电源和 SSD。本地网页无登录验证，仅用于可信局域网。

**Pi 有线地址改变**：先看路由器租约中的 `robot-recorder`，或在机器人／笔记本执行：

```bash
timeout 5 getent ahostsv4 robot-recorder.local | awk '{print $1}' | sort -u
ssh recorder@robot-recorder.local 'ip -4 -brief address show dev eth0'
```

名称可能返回 Wi-Fi；桥使用 **eth0** 地址。解析失败时，在 Pi 本地终端或路由器查看。`robot-recorder.local` 是可选方式，不保证可用。

仅打开网页的**有线 Linux 笔记本**未配置记录器地址时，可用网络助手，不安装 ROS／桥：

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.16.0/tools/robot_network.py \
  -o /tmp/robot_recorder_network.py &&
python3 -B /tmp/robot_recorder_network.py
```

</details>

<details>
<summary>安装器或网络配置失败</summary>

- **GitHub 下载超时**：确认机器人能联网，再重跑第 3 步相同命令。下载可能间歇失败，不要因此修改传感器 IP。
- **多个有线网口**：用 `ip -brief link` 查名称，再指定连接套装的网口，例如 `bash /tmp/install_robot_bridge.sh --interface eno1`。
- **网段／地址冲突**：停止安装，请维护者选择不冲突的记录器网段；ARP 无法发现已关机的静态地址设备。
- **无活动 NetworkManager 以太网配置**：自动改网停止，不覆盖原配置。请机器人管理员用现有网络管理方式添加第二地址，保留传感器设置。
- **ROS／域识别**：使用运行机器人 ROS 程序的普通账号。域无法识别时默认 **0**，可通过 **Apply domain** 修改。必要时指定已安装版本和域，例如：

```bash
bash /tmp/install_robot_bridge.sh --ros-distro humble --domain 5
```

Jazzy 使用 `jazzy`。这里只改变桥监听的域，不改发布器。支持标准 ROS 类型，自定义类型不在支持范围；没有兼容预编译包时联系维护者。

**安装器的改动范围**：已有直达有线连接可用则不改网，否则只增加一个经检查的第二地址，保留原 IP、方式、网关、DNS、Wi-Fi 及自动连接设置，不断开重连。套装 DHCP 只服务保留设备。新增地址随配置保存，源域和 DDS 缓冲设置也会保存。

`--dry-run` 只查看计划。安装失败撤销新增地址；自检返回 **2** 时保留已安装连接以便排查。root 撤销记录位于 `/var/lib/robot-recorder/network/`。以后需移除新增地址时，先停止录制和桥，使用安装时打印的准确路径：

```bash
read -rp '安装时打印的网络记录路径: ' NETWORK_RECORD
sudo python3 -B ~/robot-recorder/tools/robot_network.py --undo "$NETWORK_RECORD"
```

若 Pi 有线 IP 改变，先停止录制，重跑第 3 步的下载命令，再执行：

```bash
read -rp '新的 Pi 有线 IP: ' PI_IP
bash /tmp/install_robot_bridge.sh --pi-url "http://$PI_IP:8080" --configure-only
```

保存的机器人域保持。自定义安装目录请相应替换维护命令中的路径。

</details>

<details>
<summary>找不到话题、录制警告或桥维护</summary>

在**机器人**运行只读检查：

```bash
python3 -B ~/robot-recorder/tools/check_robot_setup.py
```

录制中也可运行，不订阅传感器数据。确认发布程序和域，再点击 **Refresh topics**。Pi 接收域始终为 **1**；网页修改的是桥监听域，不改发布器。机器人需通过有线直达 Pi 的 TCP **7447**。

检查**机器人**上的桥和日志：

```bash
systemctl --user status robot-recorder-source-bridge.service --no-pager
journalctl --user -u robot-recorder-source-bridge.service -n 30 --no-pager
pgrep -af '[z]enoh-bridge-ros2dds'
```

应只有一个 `zenoh-bridge-ros2dds-fixed`。停掉旧／手动重复实例，不要同时运行 `/usr/bin/zenoh-bridge-ros2dds`。在 **Pi** 运行 `systemctl is-active robot-recorder-bridge.service robot-recorder.service`，应返回两行 `active`。

仅在空闲时选择需要的一条命令，不要全部依次运行：

```bash
systemctl --user restart robot-recorder-source-bridge.service  # 恢复／重载
systemctl --user stop robot-recorder-source-bridge.service     # 暂时停止
systemctl --user start robot-recorder-source-bridge.service    # 重新启动
```

要立即停止**并取消开机启动**：

```bash
systemctl --user disable --now robot-recorder-source-bridge.service
```

以后用 `systemctl --user enable --now robot-recorder-source-bridge.service` 恢复自启。关闭网页或拔掉套装不会取消自启。重启后连接失败时，在空闲时重跑第 3 步，不要再开第二个桥。

**空 bag**：保持发布程序运行，SSH 登录 Pi 后，在 **Pi** 执行：

```bash
source /opt/ros/jazzy/setup.bash
read -rp '需要检查的话题（以 / 开头）: ' TOPIC
timeout 10 env -u ROS_LOCALHOST_ONLY \
  ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET \
  CYCLONEDDS_URI="file://$HOME/robot-recorder/zenoh/pi-cyclonedds.xml" \
  ros2 topic echo "$TOPIC" --once --no-arr
```

低频／触发式话题也可能超时。消息数可疑时保留 bag 和日志交给维护者。警告区分已报告／确认丢失、可能丢失及机器人断链；没有警告不代表绝对完整。计时器从首次订阅开始，bag 时长按实际消息区间计算；收尾时文件可能继续增长。带宽为短时估算，不保证容量，**—** 表示未知。

</details>

<details>
<summary>云端预览、存储与账号帮助</summary>

- **找不到上传**：确认 **Uploaded to cloud** 后刷新云端；未完成的上传不算完整录制。无线电正常不等于云端可达。压缩需 Pi 临时空间，恢复上传可能重复准备／校验。
- **预览**：Fast 最大 480×270，HD 最大 1280×720，保持比例、不放大小图；均为抽样副本，原文件／下载不变。首次准备可能等待／缓冲。**Stop loading** 取消准备，**Retry preview** 重试。深度图按距离着色，黑色为无返回；PointCloud2 支持 3D 旋转／缩放／**Reset view**／**Fit**，不支持时回退 XY。专用 2D LaserScan 显示仍待开发。
- **云端空间**：本地 Delete 仅删 Pi 副本。管理员可将云端录制移入 **Trash**、**Restore** 恢复，或确认 **Delete permanently** 后释放空间；回收站仍占空间。自动删除关闭，尚无独立 bag 备份承诺。
- **账号**：维护者在 **Users → Create account** 创建用户，临时密码私下交付，用户首次登录改密。管理员可重置／删除其他账号，录制保留；唯一管理员使用 **Change password**，不能删除／随机重置。普通用户只需云端网页账号，无需服务器或云服务商控制台账号。
- **网页／登录失败**：检查完整 HTTPS 地址和互联网连接，再请维护者协助或重置密码；无需额外网络客户端。

</details>
