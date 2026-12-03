# 机器人数据记录器使用手册

[English](user-manual.md) | **简体中文**

本手册适用于维护者已配置好的**树莓派、路由器和交换机套装**。机器人发布 ROS 2 话题，树莓派保存 MCAP 文件，浏览器负责选择话题和控制录制。带屏幕的机器人主机可以直接打开网页，也可以另接操作笔记本。

只有**发布 ROS 话题的机器人主机**需要安装下述桥。仅用于打开网页的电脑不需要安装 ROS 或 Zenoh。树莓派的录制服务、接收端桥及可选 LoRa 服务已由维护者准备好。

## 首次使用

### 1. 连接套装

给路由器、交换机和树莓派通电。将路由器的 **LAN 口**、树莓派和机器人接到同一交换机。保持已配置的 SSD 连接。等待树莓派启动；若一直只有红灯，按一下电源键。

操作笔记本可以接入交换机；如果它和树莓派已连接同一 Wi-Fi，也可通过树莓派的 Wi-Fi 地址访问，详见第 4 步。还可按第 4 步通过 **NoMachine** 进入机器人桌面；这种方式只要求笔记本能通过网络连接机器人。

将**套装交换机连接到机器人原有的交换机**，机械臂、相机、雷达保留原有地址。已准备好的套装保持树莓派地址 **`192.168.1.182`**，DHCP 仅服务已保留的设备，不给陌生机器人部件分配地址。**不要把机器人改成 DHCP，也不要覆盖其传感器网络地址。** 原有 Wi-Fi 和上网连接可保持。

**先完成桥的安装并启动机器人的话题，再打开录制网页。** 更换路由器或套装地址后，请先按文末“查找树莓派有线地址”查询，并替换命令中的 `192.168.1.182`。

### 2. 启动机器人的正常 ROS 程序

先启动平时使用的传感器和 ROS 发布器，再用**同一个普通 ROS 用户**运行安装器。安装器会从当前环境或可读取的运行中 ROS 节点自动识别版本和初始域。只加载 ROS 基础环境，不需要加载机器人的工作空间。本记录器支持标准 ROS 消息类型；自定义类型的话题仍可出现在列表中，但不属于支持范围。 保持机器人原有的 ROS 域；若无法识别所需环境，再按文末排查部分处理。

### 3. 一次安装，并自动检查

机器人需已有 ROS 2 **Humble 或 Jazzy**、Python 3 和 curl。**首次安装从 GitHub 下载，不从树莓派下载**：安装器会先处理网络连接，再访问树莓派。首次安装需要能访问 GitHub；缺少的 ROS 依赖也需要联网。连接成功后，预编译桥包从树莓派下载。在**机器人终端**使用正常 ROS 用户运行：

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/main/tools/install_robot_bridge.sh \
  -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh
```

如有提示，输入**机器人自己的 sudo 密码**。现有有线连接可用时，不修改网络；确有需要时，只在已激活的 **NetworkManager** 以太网配置上增加一个经冲突检查的 IPv4 地址。保留原有的持久和临时 IP、DHCP／手动方式、网关、DNS、Wi-Fi 及 ROS 发布程序，不断开重连网口。新增地址保存到原配置，下次该配置激活时继续使用；原来的自动连接设置不改。

随后自动选择已验证的 x86_64／ARM64 桥，无需编译。安装器显示识别的 ROS 版本和域，保留已有安装的域、自定义桥设置及安装目录。版本不明确时按提示选择；域无法确定时先用 **0**，可稍后在任一 UI 修改。

最后会集中检查以太网、树莓派录制服务、单个修复版桥、助手和话题发现。出现 **FAIL** 时，按提示处理后再录制。仅提示没有话题的 **WARN**，可能只是发布器尚未启动。等待 **Setup complete**；若安装中断，解决报错后，在记录器空闲时重跑同一段命令。

桥会开机自动启动，等待有线网络，并在树莓派可用后重新连接。安装器还会持久保存 DDS 接收缓冲上限，保留已有的更高设置，避免重启后丢失。**安装完成可关闭终端，不要再手动启动第二个桥。** 机器人的应用菜单会增加 **Robot Recorder** 入口；部分桌面也会显示桌面副本。安装时不会提前打开浏览器。

### 4. 打开录制网页

**有线访问：**在机器人应用菜单中打开 **Robot Recorder**；也可在机器人或已能通过套装有线网络访问树莓派的操作笔记本上，打开：

**http://192.168.1.182:8080**

**单独用笔记本通过 Wi-Fi 访问：**如果**树莓派和笔记本已经连接同一 Wi-Fi**，在**笔记本自己的浏览器**输入 `http://PI_WIFI_IP:8080`，将 `PI_WIFI_IP` 替换为树莓派的 Wi-Fi IPv4 地址。笔记本无需连接交换机网线。`192.168.1.182` 是树莓派的有线地址；这种方式应使用它的 Wi-Fi 地址。

查询 Wi-Fi 地址时，在**树莓派终端或已有的 SSH 会话**中运行：

```bash
ip -4 -brief address show dev wlan0
```

使用显示的 IPv4 地址，不带 `/24` 等前缀。如果没有显示 IPv4 地址，说明树莓派尚未通过 Wi-Fi 获得 IPv4 地址。访客 Wi-Fi 或客户端隔离可能阻止设备互相访问。**机器人到树莓派的以太网／Zenoh 数据链路仍需保持连接**；这里仅改变操作电脑访问网页的方式。

**Available topics** 下的 **Robot ROS domain（机器人 ROS 域）** 显示源端桥当前监听的域。树莓派接收域固定为 **1**，无需在网页选择。请保留 `http://` 和 `:8080`。**http://robot-recorder.local:8080** 是可选地址，依赖本地名称解析，且可能解析到任一网口；请使用与你的连接方式对应的 IP。仅打开网页的电脑可将可用地址加入书签，不需要安装 ROS 或桥。

#### 通过 NoMachine 访问（可选）

机器人移动时，可用此方式操作录制网页，无需给操作笔记本接交换机网线。

1. **机器人主机和操作笔记本**都已安装 NoMachine 后，在笔记本上连接**机器人的桌面**，使用机器人的可达网络地址和登录账号。能访问机器人的 Wi-Fi 即可；登录资料请向维护者获取，安装可参考 [NoMachine 指南](https://www.nomachine.com/support/documents/getting-started-with-nomachine)。
2. 进入远程桌面后，用**机器人主机上的浏览器**打开 **http://192.168.1.182:8080**，或从其应用菜单打开 **Robot Recorder**。机器人和树莓派仍需连接机载交换机。
3. 正常选择话题并录制。关闭 NoMachine 会话，不会停止树莓派上已开始的录制。

**通过 NoMachine 点击 Download，文件保存在机器人主机上**，通常位于该浏览器的下载文件夹。若希望在自己的设备上预览或下载，可先将已完成的录制上传到云端，再用**自己设备上的浏览器**打开云端网页，详见下文。

## 日常录制

完成首次安装后，每次只需给套装和机器人通电、启动机器人的发布器，再从 Robot Recorder 入口或浏览器书签打开网页。日常本地录制不需要手动运行桥命令，也不依赖互联网。

1. 等待 **Ready to record（可以录制）**。确认 **Robot ROS domain** 与机器人的发布器一致；识别正确时无需修改。
2. 点击 **Refresh topics（刷新话题）**，勾选需要保存的话题。需要切包时，在 **Split MCAP files** 填写大小（MiB）、时长（秒）或两者；都留空则不切包，两项都填时先达到的条件触发切包。
3. 点击 **Begin recording（开始录制）**。计时器在记录器订阅到第一个所选话题后启动。已完成 bag 的时长按第一条至最后一条录入消息计算，因此可能稍有差异。
4. 点击 **Stop recording（停止录制）** 后等待收尾。缓存写入期间大小仍可能增加，请等到结束再断电。
5. 在 **Recordings on the recorder** 中，点击 **View topics** 查看大小、时长、总消息数、各话题消息数和平均 Hz。切分文件仍属于同一录制。**Download** 将 TAR 副本保存到运行浏览器的电脑，通过 NoMachine 操作时即机器人主机；**Delete** 会永久删除树莓派上的该录制。

本地列表每页显示 10 个录制，话题列表使用内部滚动条。打开页面或点击 **Refresh topics** 时，机器人端进行一次约 1 秒的带宽采样。**—** 表示没有可用估算，不代表零；勾选后显示合计。临时订阅不保存传感器数据，开始录制前必须关闭。估算值不保证所有消息都能录入。

### 修改机器人 ROS 域

记录器空闲时，在 **Available topics** 下输入发布器的域（**0–232**），点击 **Apply domain（应用域）**。等待 **Current: …** 显示确认值，再从刷新的列表选择话题。本地网页与 LoRa 网页共用这一设置，机器人会保存它，重启后继续使用；重跑安装器也会保留已保存的域。

此操作只改变桥监听哪个域，不会修改机器人的发布器，也不会改变树莓派固定的接收域 **1**。录制中不能改域，改域未完成时也不能开始录制。误选了没有话题的域，可直接在同一位置改回，无需 SSH。若显示 **Robot connection unavailable**，请按下文检查桥服务；旧版机器人端需要在空闲时重跑第 3 步安装命令以更新。

异常录制会显示简短警告，详情在 **View topics**。**Data loss detected** 表示已报告或确认丢失；**Possible data loss** 表示网络饱和等风险；**Robot connection unavailable** 表示原先已连接的机器人链路中断。没有警告也不等于源数据绝对完整。

文件保存在树莓派配置的录制盘上。当前套装需要连接已配置好的 SSD，使用期间请保持连接。关机前先结束录制和传输，再从联网电脑运行：

```bash
ssh -tt recorder@192.168.1.182 'sudo poweroff'
```

树莓派登录密码由维护者提供。等待关机完成后再移除电源。

## 可选增强：LoRa 控制

需要远距离选择话题、开始/停止和查看状态时，按 [LoRa 远程控制说明](lora-remote.zh-CN.md) 设置。远端笔记本无需树莓派 IP 或现场网络，但机器人到树莓派的以太网/Zenoh 数据链路仍需运行。LoRa 不传传感器数据，也不下载 bag。本地录制可以独立使用。

## 云端上传（可选）

维护者配置好云端连接后，在 **Recordings on the recorder** 区域、**Refresh recordings** 旁操作：

- 初始为 **Manual upload（手动上传）**：在需要上传的录制条目上点击 **Upload to cloud**。
- 切换到 **Automatic upload（自动上传）** 并确认后，树莓派空闲时自动上传已完成的录制，也包括以前保存的录制。
- **Stop uploads** 停止压缩、传输及排队任务，并切回手动模式。需要继续时，点击对应录制的 **Resume upload**；部分准备或校验可能重新执行。
- **Cloud connected** 表示树莓派的云端连接。新增上传或开启自动模式需要云端可达；云端状态未知或不可用时，只要记录器／无线电连接正常，仍可切回手动或点击 **Stop uploads**。无线电连接正常不代表云端可用。
- MCAP 先无损压缩为带索引的 Zstandard MCAP，再上传。录制始终优先：开始录制前暂停压缩和传输，录制结束后可继续。
- 所有文件通过读回校验后才显示 **Uploaded to cloud**。原文件保留在树莓派，由用户决定是否删除；压缩需要临时空间。

文件由树莓派通过自己的互联网连接直接上传，无需先下载到机器人主机；LoRa 只传控制和状态。显示 **Uploaded to cloud** 后，可按下节在其他设备上进入云端网页，预览或下载录制。需要使用 ROS 回放时，将 `metadata.yaml` 及其引用的全部 `.mcap` 分段保留在同一录制目录。

## 云端网页

在任何能上网的电脑打开 **https://154.8.234.96**。这台电脑无需接入记录器的交换机，也不需要安装 ROS、Zenoh 或 LoRa。上传时，树莓派自身需要联网；本地录制可独立使用。

### 登录

1. 向项目维护者申请**个人云端账号**。登录资料私下提供，本手册不公布默认账号或密码，也不提供公开注册。
2. 打开网页并点击 **Sign in（登录）**。首次登录若要求修改密码，请设置至少 12 个字符的新密码，再重新登录。
3. 普通账号可以访问当前记录器。云端网页账号与记录器、路由器及云服务商账号分别管理；申请账号或重置密码请联系维护者。

### 查看和下载

- 在 **Recording library（录制库）** 按录制名或记录器名称搜索。条目显示开始时间、压缩后大小、时长和消息数。
- **View topics（查看话题）** 显示话题名称、已录消息数、平均 Hz 和 ROS 类型。
- **Download bag（下载录制）** 将完整 TAR 包保存到运行浏览器的设备。想下载到自己的设备，请在该设备的浏览器打开云端网页；若仍通过 NoMachine 使用机器人上的浏览器，文件仍保存在机器人上。解压后，把 `metadata.yaml` 及其引用的全部 `.mcap` 分段保留在同一录制目录中。也可在 **View topics → Individual files** 中下载单个文件。
- **Preview data（预览数据）** 可选 **Single topic** 或 **Synchronized**（最多四话题）。选择话题和 **Image resolution**：**Fast** 最大 480×270，**HD** 最大 1280×720，保持比例，不放大小图。
- 点击 **Start preview** 先准备数据再播放完整时间轴；用 **Pause/Resume** 暂停/继续，拖动时间轴检查指定位置，同步面板一起更新。**Stop loading** 取消准备，**Retry preview** 重试中断的读取。
- 图像和点云是抽样预览副本；HD 是尺寸上限，不保证原始分辨率。原文件及下载不变。首次生成或长包仍可能等待/缓冲；服务端生成有资源上限的预览副本，浏览器负责渲染；索引会复用，不支持的话题独立回退到原文件读取。标准 LaserScan 已支持，专用 2D 扫描显示仍属后续工作。
- 深度图按距离着色，黑色表示无有效返回。两种预览模式中的 PointCloud2 均支持 **3D** 旋转、滚轮缩放、**Reset view（重置视角）** 和 **Fit（适配）**；浏览器不支持 3D 时回退为 XY。预览为抽样副本，源文件不变。
- 删除本地录制只影响本地副本。云端由管理员独立管理：**Delete** 移入 **Trash**，**Restore** 恢复，确认 **Delete permanently** 才释放空间；回收站仍占空间。自动删除保持关闭，尚不承诺独立 bag 备份。公用电脑用完请退出。

### 项目管理员

在 **Users（用户）** 输入用户名并点击 **Create account（创建账号）**。将生成的临时密码私下交给用户，由用户首次登录时设置新密码。当前单记录器配置不需要选择角色或录制器授权。

其他账号保留 **Reset password（重置密码）** 和 **Delete account（删除账号）**；删除撤销访问和会话，但不删除录制。唯一管理员不能被删除或随机重置。管理员使用 **Change password（修改密码）**，输入当前密码及两次自选新密码（至少 12 个字符）。不提供启用/停用控件。普通用户无需登录服务器或云服务商控制台。

### 云端问题排查

- **网页打不开**：检查互联网连接及完整的 `https://` 地址；仍无法访问时联系维护者。访问此云端网页无需额外安装网络客户端。
- **登录失败**：请维护者检查账号状态或重置密码。
- **找不到录制**：先确认树莓派或 LoRa 页面已显示 **Uploaded to cloud**，再刷新云端列表，并请维护者检查账号。未完成的上传不会作为完整录制显示。

## 常见问题

### 无法访问树莓派

在**运行录制网页浏览器的电脑上**检查；使用 NoMachine 时，以下命令在**机器人终端**运行：

```bash
ip -4 route get 192.168.1.182
curl -q --noproxy '*' -fsS --connect-timeout 3 --max-time 6   http://192.168.1.182:8080/api/status
```

请求应返回状态 JSON。**机器人上的桥**需要通过以太网直接访问树莓派；若机器人的路由走 Wi-Fi，应检查其有线连接和地址。仅打开网页的笔记本可以使用能够访问树莓派的 Wi-Fi；若只有机器人能访问树莓派，也可通过 NoMachine 操作。若命令可以直连，但浏览器返回 **502**，在代理设置中对树莓派 IP 和使用中的 `robot-recorder.local` 添加直连例外。录制服务不可用时还要检查树莓派电源和 SSD。本地网页没有登录验证，请仅在可信局域网使用。

### 查找树莓派有线地址

更换路由器或修改其配置时才通常需要此步骤。优先在路由器 DHCP 租约列表查找 `robot-recorder`，也可在**机器人或操作笔记本**运行：

```bash
timeout 5 getent ahostsv4 robot-recorder.local | awk '{print $1}' | sort -u
ssh recorder@robot-recorder.local 'ip -4 -brief address show dev eth0'
```

第一条可能返回 Wi-Fi 地址，后续使用 **eth0** 行的 IPv4 地址，不带 `/24`。树莓派密码向维护者获取。若名称无法解析，可给**树莓派**接屏幕、键盘，直接运行 `ip -4 -brief address show dev eth0`，或查看路由器租约。eth0 没有地址时，应先检查其有线连接和 DHCP。

### 网络安装需要处理

- **有多个有线网口：**用 `ip -brief link` 确认连到机器人交换机的网口，再指定其名称重跑。下面的 `eno1` 仅为示例：

```bash
bash /tmp/install_robot_bridge.sh --interface eno1
```

- **网段冲突、树莓派地址重复或没有空闲地址：**停止安装，请维护者选择不冲突的记录器网段。ARP 只能检查会响应的设备，不能发现已关机设备；仍需遵守现场地址分配规则。
- **网口不是由 NetworkManager 管理：**安装器停止，不修改其配置。请机器人管理员用现有网络管理方式增加持久的记录器地址，然后重跑。已有直达连接时无需自动改网；不要覆盖 netplan／networkd 文件或传感器地址。
- **已有直达树莓派的有线路由，但无响应：**检查树莓派电源、SSD、网线和地址；安装器不会靠重复加地址掩盖设备或服务故障。
- **只查看计划：**`bash /tmp/install_robot_bridge.sh --dry-run`，不应用修改、不重启服务。

安装在完成前失败时，只撤销本次新增的记录器地址；安装成功则保留。自检返回 **2** 表示已安装但需要处理，连接仍保留。备份记录由 root 保存于 `/var/lib/robot-recorder/network/`。以后要移除新增地址，先停止录制和桥，再使用**安装时打印的那份记录路径**：

```bash
read -rp '安装时打印的网络记录路径: ' NETWORK_RECORD
sudo python3 -B ~/robot-recorder/tools/robot_network.py --undo "$NETWORK_RECORD"
```

只移除安装器新增的地址，不覆盖其他设置。自定义安装目录请替换路径；现有网络可用、未新增地址时，不会生成撤销记录。

### 仅用于打开网页的电脑无法连接树莓派

优先通过 NoMachine 使用机器人浏览器（第 4 步）。仅打开网页的 Linux 笔记本也可连接同一有线交换机，从 GitHub 下载**网络助手**，只增加同样受限的记录器地址，不安装 ROS 或桥：

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.16.0/tools/robot_network.py \
  -o /tmp/robot_recorder_network.py &&
python3 -B /tmp/robot_recorder_network.py
```

同样执行网口和冲突检查。套装仅向已准备／保留的设备提供 DHCP，新笔记本不要依赖自动获得租约。

### 一条命令集中检查

在**机器人**上，使用安装时的账号运行：

```bash
python3 -B ~/robot-recorder/tools/check_robot_setup.py
```

这是只读检查，录制中也可运行；不会重启服务、订阅传感器数据或估算带宽。如果安装在自定义目录，将 `~/robot-recorder` 替换为该目录。

### ROS 环境没有正确识别

使用运行机器人 ROS 程序的普通账号安装。root/容器中的程序，或在代码内部设置的域，可能无法自动读取。无法识别唯一的域时默认使用 **0**，可在任一 UI 的 **Robot ROS domain → Apply domain** 中修改。

若需指定 ROS 版本，在安装命令中填写实际安装的版本。以下示例明确选择 Humble 和源端域 5：

```bash
bash /tmp/install_robot_bridge.sh --pi-url http://192.168.1.182:8080 \
  --ros-distro humble --domain 5
```

Jazzy 使用 `--ros-distro jazzy`。不需要提供工作空间路径。`--domain` 设置桥监听的域，不会修改发布器的域。没有兼容预编译包时，安装器会停止并保留现有桥，请联系维护者提供经过测试的包。

### 检查、重启或停止机器人桥

在**机器人**上，使用安装时的同一用户检查：

```bash
systemctl --user status robot-recorder-source-bridge.service --no-pager
journalctl --user -u robot-recorder-source-bridge.service -n 30 --no-pager
```

仅在记录器空闲时，按需要选择下面的一条命令：

```bash
systemctl --user restart robot-recorder-source-bridge.service  # 恢复或重载
systemctl --user stop robot-recorder-source-bridge.service     # 主动断开
systemctl --user start robot-recorder-source-bridge.service    # 重新连接
```

三条是不同操作，检查状态不需要依次执行。直接杀死受管理的桥进程会触发自动重启；用 stop 停止后，下次开机仍会自动启动。

### 桥当前可用，重启后却失败

记录器空闲时，在机器人上重跑第 3 步安装命令。安装器会更新助手，并确保 DDS 接收缓冲上限已持久保存；即使临时设置已经够大，也会检查持久配置。保留已保存的 ROS 域，不要另开第二个桥。安装结束会重新自检，无需重启或额外手动调参即可应用更新。

### 立即停止并关闭开机自启

不再使用记录器时，先结束正在进行的录制。在**机器人**上，使用安装桥时的同一账号运行：

```bash
systemctl --user disable --now robot-recorder-source-bridge.service
```

这条命令会立即停止桥，并关闭开机自启；安装文件和已保存的设置仍会保留。仅关闭浏览器或拔掉套装连接，不会关闭开机自启。

以后需要重新启动，并恢复开机自启时运行：

```bash
systemctl --user enable --now robot-recorder-source-bridge.service
```

无需重新安装。重新运行安装器也会启用开机自启。

### 树莓派地址改变

机器人 ROS 域改变时，只需在任一 UI 中使用 **Apply domain**。若树莓派有线 IP 改变，先停止录制，再在机器人终端更新保存的地址：

```bash
read -rp '树莓派有线 IP: ' PI_IP
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/main/tools/install_robot_bridge.sh -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh --pi-url "http://$PI_IP:8080" --configure-only
```

此操作保留已保存的机器人域，重新配置并重启自动桥服务，无需编译。

### 找不到话题或消息数异常

确认机器人正在发布、UI 的 **Robot ROS domain** 与发布器一致；树莓派接收域始终为 **1**。按上文检查桥服务后，点击 **Refresh topics**。网络需允许机器人连接树莓派的 TCP **7447** 端口。在树莓派运行 `systemctl is-active robot-recorder-bridge.service robot-recorder.service`，应返回两行 `active`。

在**机器人**运行 `pgrep -af '[z]enoh-bridge-ros2dds'`，应只看到一个路径包含 `zenoh-bridge-ros2dds-fixed` 的修复版桥。若有旧的手动桥或旧桥服务，先停止旧实例，不要并行运行 `/usr/bin/zenoh-bridge-ros2dds`。版本号相同不代表已包含修复。消息数仍异常时，请保留 bag 和日志交给维护者。

### 空 bag：检查一条实时消息

保持机器人发布器运行，用 `ssh recorder@192.168.1.182` 登录树莓派，然后在**树莓派**执行：

```bash
source /opt/ros/jazzy/setup.bash
read -rp '需要检查的话题（以 / 开头）: ' TOPIC
timeout 10 env -u ROS_LOCALHOST_ONLY   ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp   ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET   CYCLONEDDS_URI="file://$HOME/robot-recorder/zenoh/pi-cyclonedds.xml"   ros2 topic echo "$TOPIC" --once --no-arr
```

当前接收域需要这份树莓派本地发现配置。命令收到一条消息后退出，不打印数组内容。超时可能是链路异常、发布器未运行，或话题低频/需要触发；先确认发布器，再重新录制。
