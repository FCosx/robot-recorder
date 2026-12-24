# SNAP · 机器人 Trigger 接入指南

[English](trigger-integration.md) | **简体中文** · v0.18.1

**现场操作人员**　只想试录时，按[事件录制步骤](user-manual.zh-CN.md#event-recorder)在 SNAP Local 点击 **Trigger now**，无需写代码或配置 YAML。

**机器人开发人员**　机器人程序判断什么时候触发。YAML 把程序传来的事件名映射成录制原因，它本身不会监视传感器或检测报警。树莓派在 RAM 中循环缓存勾选的话题，触发后将事件保存到 SSD。触发消息经 ROS 2 和 Zenoh 发送，适配器通过已配对的桥接控制连接查询接收和保存结果。

## 1. 在机器人上配置

按[使用手册第 3 步](user-manual.zh-CN.md)安装桥接，早于 v0.18.0 的桥接请在空闲时重新安装一次。使用运行桥接的同一 Linux 用户。安装器将 [snap_trigger.py](../tools/snap_trigger.py) 和 [trigger.example.yaml](../tools/trigger.example.yaml) 放到 `~/robot-recorder/tools`，保留已有的正式配置。

```bash
cd ~/robot-recorder/tools
mkdir -p ~/.config/snap
test -e ~/.config/snap/trigger.yaml || cp -n trigger.example.yaml ~/.config/snap/trigger.yaml
nano ~/.config/snap/trigger.yaml
```

把 `ros_domain_id` 改成机器人发布程序实际使用的域，与 SNAP Local 的 **Robot ROS domain** 一致。示例为 0。树莓派的接收域保持不变。`version`、`topic`、`profile` 保持如下设置。

```yaml
version: 1
ros_domain_id: 0
topic: /snap/event_recorder/trigger
profile: snap
events:
  bench_test: test_event
  joint_3_warning: collision_warning joint=3
```

左侧是程序调用 `send()` 时传入的事件名，右侧是写入事件包的原因。建议记录控制器实际报告的事实。仅收到碰撞警告不能证明发生了物理碰撞。事件名不能重复，须以英文字母开头，后续可用英文字母、数字、下划线和短横线。原因写成一行，不含 `|`。

```bash
cd ~/robot-recorder/tools
python3 -B snap_trigger.py
python3 -B snap_trigger.py --preview bench_test
```

正常显示 **File OK** 和 **Preview only**。这两条命令都不会触发录制。沿用旧配置时，请用其中已有的事件名预览。修改配置或 ROS 域后，须在正确的 ROS 域重新创建适配器。若自定义了安装路径，请替换本文的 `~/robot-recorder`，创建适配器时额外传入 `bridge_dir="/实际安装路径/zenoh"`。

## 2. 接入机器人的报警回调

在机器人程序的启动环境中加入适配器目录，再运行原有的 ROS 2 Python 节点。

```bash
export PYTHONPATH="$HOME/robot-recorder/tools${PYTHONPATH:+:$PYTHONPATH}"
```

将下例的两个方法放入现有的 `rclpy` 节点类。节点初始化后调用一次 `init_snap()`，在原有状态回调中调用 `on_joint_warning(active)`。第一次读数用作基线，此后只有报警从无到有时才发一次。若控制器本身每次报警只通知一次，直接在该回调中调用一次 `send()` 即可。

```python
from snap_trigger import ConfigError, SnapTrigger

# Methods inside your rclpy Node class
def init_snap(self):
    self.snap = None
    self.previous_warning = None
    try:
        self.snap = SnapTrigger(self)
    except ConfigError as exc:
        self.get_logger().warning(str(exc))

def on_joint_warning(self, active):
    previous = self.previous_warning
    self.previous_warning = bool(active)
    if self.snap and previous is False and self.previous_warning:
        try:
            return self.snap.send("joint_3_warning")
        except ConfigError as exc:
            self.get_logger().warning(str(exc))
    return None
```

保存每个非空的返回 ID。通过普通定时器调用 `self.snap.status(request_id)` 读取最新缓存回执。节点保持运行到收到最终结果，退出前若初始化成功，调用 `self.snap.close()`。按上例处理，配置缺失或格式有误时只停用适配器。普通录制和网页 **Trigger now** 仍可使用。

## 3. 不移动机器人也能联调

1. 启动发布程序。在 SNAP Local 选好机器人和数据话题，点击 **Event Recorder → Start monitoring**，等到 **Ready for a trigger**。无需勾选 Trigger 话题。
2. 验证完整的配置和回执链路时，等 ROS 发现完成后，在已运行的节点中调用一次 `self.snap.send("bench_test")`。先看 `received`，再等 `saved`。仅返回 ID 代表本地已发布。
3. 若只想验证消息格式和录制链路，可改用机器人已加载 ROS 环境的终端，先将示例中的域 0 改为实际的机器人域。下面的命令会**实际触发测试录制**，它绕过 YAML 映射和适配器回执。

```bash
export ROS_DOMAIN_ID=0
ros2 topic info -v /snap/event_recorder/trigger
request_id=$(python3 -c 'import uuid; print(uuid.uuid4().hex)')
echo "$request_id"
ros2 topic pub --once /snap/event_recorder/trigger std_msgs/msg/String \
  "{data: 'snap|${request_id}|test_event'}"
```

4. 查看网页的 **Saving event**，保存后在 **Recordings → View topics** 核对触发原因、时间、消息数和警告。下载包中的 `event.yaml` 可核对 `triggers[].id`、`reason`、`status`、`data_complete` 和 `errors`。请与 MCAP 和 `metadata.yaml` 一起保留。完成后停止监测。

### 回执怎么看

| 回执 | 如何处理 |
| --- | --- |
| `pending` | 等待确认。 |
| `received` | 树莓派已接受或合并，继续等待最终结果。 |
| `saved` | 已完成保存，在 `recording` 所指的包里核查。若要证明没有丢帧，还须与发布端序号对照。 |
| `partial` | 只保存了部分数据，检查缺口和警告。 |
| `rejected` | 请求未获接受，查看 `action` 和监测状态。 |
| `unconfirmed` | 约 2 秒仍未确认送达，保留 ID，恢复连接后核对。 |
| `failed` / `unverified` | 保存失败或完整性未确认，先检查录制列表和事件元数据。 |

`request_id` 对应一次触发，树莓派生成的 `event_id` 对应一次录制窗口。合并后多个触发可以对应同一包。网页短编号取 ID 末 8 位。断线后不要补发旧报警。窗口以**树莓派收到触发的时刻**为准，原因中附加时间戳不会改变取样窗口。

### 其他语言和排查

在 `/snap/event_recorder/trigger` 发布 `std_msgs/msg/String`，QoS 使用 Reliable、Volatile。`data` 写成 `snap|request_id|reason`，总长不超过 4,096 个 UTF-8 字节。每个新事件生成独立 ID，限 1–128 个英文字母、数字、下划线或短横线。`ui_` 前缀保留给网页。配置文件和原因中均不填写密码或密钥。

网页能手动触发、机器人不能触发时，依次检查机器人来源、ROS 域、话题名、发现状态、桥接连接和回执。看到订阅者并不能证明录制成功。收尾和 3 秒冷却期内的新触发不会排队。采用默认前 5 秒、后 10 秒时，若开启合并，第 8 秒再次触发可把同一个包延长到首次触发后约第 18 秒。关闭合并时，录制中的第二次触发会被拒绝。
