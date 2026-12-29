# SNAP · 录制器使用手册

[English](user-manual.md) | **简体中文** · v0.21.1

机器人通过以太网发布 ROS 2 话题，树莓派将 MCAP 录制包保存到 SSD。能访问树莓派的设备都可以通过浏览器操作。

[普通录制](#普通录制) · [事件录制](#event-recorder) · [Trigger 接入](trigger-integration.zh-CN.md) · [云端](#云端录制库)

## 首次使用

### 1. 接线并通电

将 SSD 接入树莓派，路由器的 **LAN** 口接入套装交换机。交换机可直接接机器人网口，也可接机器人的现有交换机。给套装通电，确认树莓派亮绿灯。保留原有传感器地址和 Wi-Fi 配置。

### 2. 启动机器人的发布程序

按平时的方式启动传感器和 ROS 2 应用，保持运行以便检测域。首装时机器人需要 ROS 2 Humble 或 Jazzy、Python 3、curl 和互联网连接。

### 3. 每台机器人安装一次桥接程序

使用平时运行 ROS 的账号，在机器人终端从 GitHub 下载安装器。早于 v0.21.0 的桥接需要在空闲时重装一次，才能扫描域和查看规则详情。

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.21.1/tools/install_robot_bridge.sh \
  -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh
```

如有提示，输入机器人的 sudo 密码。等待 **Setup complete**，如有 **FAIL** 请先看文末排查。安装器检测 ROS 版本和域（未检测到域时默认 0），安装预编译桥接程序并注册机器人。服务开机自启，安装后可关闭终端，日常使用无需重装。桥接同时安装可选的 YAML 监听器及两份模板。

### 4. 安装完成后打开网页

- **机器人或有线电脑**　接入套装网络后打开 [192.168.1.182:8080](http://192.168.1.182:8080/)。机器人上也可从应用菜单打开 **Robot Recorder**。
- **Wi-Fi 手机或电脑**　在有线设备打开 **SNAP Local**，点击时间同步信息旁的 **Wi-Fi**，查看网络名称、地址和二维码。手机连上同一网络后扫码，或点击 **复制地址**。本地页无需登录，请使用允许设备互访的可信网络。二维码只包含控制页网址和端口。
- **NoMachine**　远程连接机器人桌面，使用机器人上的浏览器。下载的文件会保存在机器人上。

点页首的 **中文 / EN** 切换语言，Local 和云端分别记住选择。只用浏览器的电脑无需安装桥接程序。保持机器人到树莓派的有线连接，本地录制无需互联网。

## 普通录制

1. 仅一台已注册机器人在线时自动连接。多台在线且页面提示选择时，在 **Available topics** 下的 **Robot** 选一台。两个界面共用同一来源，切换前须完成录制。
2. 核对 **Robot ROS domain**。空闲时点 **扫描域（Scan domains）**，点击结果中的域号即可切换。手动输入域号后需点 **应用（Apply domain）**。每台机器人分别保存，树莓派接收域固定为 1。
3. 点 **Refresh topics** 更新带宽估计，勾选话题。可在 **Split MCAP files** 设置分段大小或时间，两项都留空则录成一个文件。
4. 在 **Normal recording** 下点 **Begin recording**。若提示话题缺失，请先核对发布程序。收到首帧后计时才开始，确认所有选中话题都已收到数据。结束时点 **Stop recording**，等待文件保存完成。
5. 在 **Recordings** 中点 **View topics** 查看数量和频率，或点 **Download** 将 TAR 下载到浏览器所在设备。点 **批量删除（Batch delete）** 可勾选本页多个包。确认前核对云端副本状态，本地删除不可恢复。

**机器人断连时**，树莓派检测到失联后会禁止新录制，重连后自动更新话题列表。正在录制的任务锁定原机器人，仍可停止。断连期间未收到的数据无法补录，使用录制包前请查看警告。

## Event Recorder

在 **SNAP Local** 操作。普通录制和事件监测一次只能使用一种。手动试录无需 Trigger 配置。

自动触发只需在机器人上配置 [trigger-rules.yaml](trigger-integration.zh-CN.md)，保存后自动加载。开始监测前检查 **Auto trigger · 1 rule ready**。

在 **Event Recorder → 查看规则** 中检查监听话题、触发条件和复位条件。**最近命中** 只统计本次规则加载后的触发，是否保存成功请查看录制列表。

1. 选择要缓存的数据话题并打开 **Event Recorder**。无需勾选触发话题。**Before trigger (RAM)** 和 **After trigger** 均可选 5、10、15、20、30 或 40 秒，默认前 5 秒、后 10 秒。

   触发前选择 15 秒及以上时，启动监测会按近期带宽估算调整内存预算。选择 30 秒时，总带宽建议不超过 **80 MiB/s**，40 秒时不超过 **60 MiB/s**（预留 25% 余量）。先刷新话题查看估算值。没有完整估算时会使用该时长的内存上限，无法保证窗口完整。带宽过高时减少话题或缩短触发前时长。触发后数据持续写入 SSD。
2. 点 **Start monitoring**。树莓派在 RAM 中循环保留近期数据。等 **Ready for a trigger** 再复现问题。遇到 **Waiting for data** 时先检查话题是否在发布。
3. 自动触发时等待新报警。手动试录点一次 **Trigger now**。
4. 等待 **Saving event** 完成，在 **Recordings → View topics** 核对触发时刻、原因、消息数和完整性警告。下载时保留 `event.yaml`。上传后在云端 **Preview** 点击时间轴上的 Trigger 标记跳转。
5. 保存后会自动继续监测。结束时点 **Stop monitoring**，等当前事件保存完再关机。关闭网页不会停止监测，未触发就停止不会生成包。

**Merge overlapping triggers** 默认开启。以默认时长为例，首次触发后第 8 秒再触发，同一个包将录到约第 18 秒，并保留两个标记。关闭后，录制中的新触发会被拒绝。收尾和 3 秒冷却期间不排队。窗口按树莓派收到触发的时刻计算，前后各预留约 100 毫秒。

## 安全关机

1. 停止普通录制或事件监测，等文件保存和下载完成。等待上传完成或先停止上传。
2. 在套装有线网络内打开 [SNAP Local](http://192.168.1.182:8080/)，点击顶部电源图标，30 秒内点击 **确认关机**。无需 PIN。确认框会提示“关机后需手动重新开机。”
3. 确认树莓派已关机后再断电。网页断开本身不能证明关机完成。

使用树莓派 Wi-Fi 地址或 LoRa 页面时没有关机按钮。维护人员也可通过 SSH 关机

```bash
ssh -tt recorder@192.168.1.182 'sudo poweroff'
```

使用 Wi-Fi 时换成树莓派的 Wi-Fi 地址。树莓派登录密码由维护者提供。等待关机完成后再移除电源。

## 可选的 LoRa 控制

按 [LoRa 使用指南](lora-remote.zh-CN.md)进行远程控制和状态查看。操作电脑无需通过 IP 连接树莓派，传感器数据仍通过以太网传输。

## 云端录制库

- 在 **Recordings** 查看 **Cloud connected** 和当前线路。树莓派优先用路由器，路由器无互联网时可改用已连接的 Wi-Fi，机器人仍走有线网络。
- 默认 **Manual upload**。在已完成的录制上点 **Upload to cloud**。确认开启 **Automatic upload** 后，空闲时也会上传以前的待传包。**Stop uploads** 停止任务并回到手动模式，**Resume upload** 可继续。
- 树莓派无损压缩，录制优先。删除本地包前，先确认 **In cloud**。**Previously uploaded** 仅代表曾上传。**In cloud trash** 请先从回收站恢复。**Removed from cloud** 可手动点 **Re-upload**。
- 使用维护者私下提供的账号登录 [SNAP 云端](https://154.8.234.96/)。按日期或标签筛选，点 **Preview** 后自行勾选 1 至 4 个话题，默认不选。管理员可用 **批量删除** 把录制包移入 **回收站**，需要时可恢复。拖动时间轴查看事件，录制菜单可编辑标签。如有 **Quick Summary**，可按需生成摘要草稿，请结合回放核实。
- **Download bag** 将 TAR 下载至浏览器所在设备。解压后把 `metadata.yaml` 和它引用的全部 `.mcap` 放在一起。使用公用设备后请退出账号。

## 常见问题

仅遇到问题时展开。标注**机器人**的命令，用安装桥的账号运行；**Pi** 命令在树莓派执行。

<details>
<summary>Wi-Fi、NoMachine 或网页连接</summary>

- **查 Wi-Fi 地址**　换网后从有线页面重新查看地址。若显示「暂无无线地址」，在树莓派运行 `ip -4 -brief address show dev wlan0`，使用地址时去掉 `/24`。没有 IPv4 地址时，此方式尚不可用。访客 Wi-Fi／客户端隔离可能阻止互访；同一 Wi-Fi 不代表能访问 Pi 的有线地址。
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
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.21.1/tools/robot_network.py \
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

未选中的机器人显示 **Paired and on standby** 属于正常情况。只有选中的机器人应运行一个 `zenoh-bridge-ros2dds-fixed`。请先核对界面中的 **Robot**，不要重复启动桥接程序。树莓派执行 `systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service` 应返回三行 `active`。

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

- **找不到上传**：确认 **In cloud** 后刷新云端；未完成的上传不算完整录制。无线电正常不等于云端可达。压缩需 Pi 临时空间，恢复上传可能重复准备／校验。
- **预览**：Fast 最大 480×270，HD 最大 1280×720，保持比例、不放大小图；均为抽样副本，原文件／下载不变。首次准备可能等待／缓冲。**Stop loading** 取消准备，**Retry preview** 重试。深度图按距离着色，黑色为无返回；PointCloud2 支持 3D 旋转／缩放／**Reset view**／**Fit**，不支持时回退 XY。专用 2D LaserScan 显示仍待开发。
- **云端空间**：本地 Delete 仅删 Pi 副本。管理员可将云端录制移入 **Trash**、**Restore** 恢复，或确认 **Delete permanently** 后释放空间；回收站仍占空间。自动删除关闭，尚无独立 bag 备份承诺。
- **账号**：维护者在 **Users → Create account** 创建用户，临时密码私下交付，用户首次登录改密。管理员可重置／删除其他账号，录制保留；唯一管理员使用 **Change password**，不能删除／随机重置。普通用户只需云端网页账号，无需服务器或云服务商控制台账号。
- **网页／登录失败**：检查完整 HTTPS 地址和互联网连接，再请维护者协助或重置密码；无需额外网络客户端。

</details>
