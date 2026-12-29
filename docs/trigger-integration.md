# SNAP · Automatic triggers with YAML

**English** | [简体中文](trigger-integration.zh-CN.md) · v0.21.1

If a ROS 2 topic already reports the alarm, edit one YAML file on the robot. The Pi buffers and saves your selected topics. To try a manual capture, use **Trigger now** without configuring a rule.

## 1. Configure the robot

While idle, install or upgrade the bridge once using [step 3 of the manual](user-manual.md). Sign in as the Linux user running the bridge. Stop any older sender for the same alarm before enabling this rule to avoid duplicates.

For an arm publishing `/arm/robot_status`, use the following commands. They preserve an existing file.

```bash
mkdir -p ~/.config/snap
cp -n ~/robot-recorder/trigger_rules/arm-collision.yaml ~/.config/snap/trigger-rules.yaml
nano ~/.config/snap/trigger-rules.yaml
```

Saved rules reload within a few seconds. The listener follows the bridge's ROS domain and startup settings. Check the actual alarm topic and fields before enabling a rule on a different robot.

Open **Event Recorder → Rules** to check the topic, trigger and rearm conditions. **Last match** counts from the latest rule load. Check the recordings list to confirm the event was saved. Edit the YAML file on the robot to change a rule.

## 2. Understand the rule

The [arm template](../trigger_rules/arm-collision.yaml) reads the diagnostic values reported by `arm/controller`. This excerpt shows the three alternative signals.

```yaml
conditions:
  any:
    - {field: fsm_code, operator: "==", value: 21}
    - {field: fsm_name, operator: "==", value: RobotCollisionStop, default: ""}
    - {field: error_code, operator: "==", value: 10017}
```

Any match reports a controller alarm. It cannot establish physical contact. An unknown axis ID is omitted. One sustained alarm sends one request. Three consecutive clear samples rearm this rule. At startup or after a rule change the first valid sample establishes a baseline, so existing alarms are not replayed.

- The [mobile base example](../trigger_rules/mobile-base.yaml) uses a Boolean signal. Substitute your robot's topic. If the signal is missing, the robot needs to publish it first.
- Add independent entries under `rules`. Each reads one topic and supports `any`, `all`, numeric comparisons, field paths and array indices. Install the message interface on the robot and match the publisher's reliability.
- To disable automatic triggers, set all rules to `enabled: false` or move the file away. Invalid settings pause automatic triggers. Manual triggers and normal recording remain available. Edit while idle.

## 3. Verify capture

In **SNAP Local → Event Recorder**, select the data to save. Include the alarm source for playback. Leave the trigger message itself unselected.

1. Check for **Auto trigger · 1 rule ready**. If waiting, check the source, fields and timestamps. For a YAML error, check indentation, types and field names.
2. Set the window and click **Start monitoring**. Wait for **Ready for a trigger** to confirm the pre-trigger buffer has filled. A ready rule alone does not start buffering.
3. Use a safe test signal. Wait for saving to finish and check reason, time and integrity in **View topics**. Choose **Stop monitoring** when done. Never create a real collision for testing.

<details>
<summary>Legacy v1 integration for software that calls send() directly</summary>

Use this only for an existing sender. Do not enable a YAML rule for the same event.

## 1. Configure the robot

Run step 3 of the [user manual](user-manual.md) once on the robot, or rerun it while idle for bridges older than v0.21.0. Use the same Linux account as the bridge. The installer supplies [snap_trigger.py](../tools/snap_trigger.py) and [trigger.example.yaml](../tools/trigger.example.yaml) under `~/robot-recorder/tools`. It leaves your active file untouched.

```bash
cd ~/robot-recorder/tools
mkdir -p ~/.config/snap
test -e ~/.config/snap/trigger.yaml || cp -n trigger.example.yaml ~/.config/snap/trigger.yaml
nano ~/.config/snap/trigger.yaml
```

Use the **robot publisher's** domain shown in SNAP Local. The example uses 0. Leave the Pi receiver domain alone. Keep `version`, `topic` and `profile` as shown.

```yaml
version: 1
ros_domain_id: 0
topic: /snap/event_recorder/trigger
profile: snap
events:
  bench_test: test_event
  joint_3_warning: collision_warning joint=3
```

The left side is the key passed to `send()`. The right side goes into the event metadata. Describe what the controller reported. A collision warning alone cannot establish physical contact. Use unique keys starting with a letter, followed by letters, digits, underscores or hyphens. Keep reasons to one line without `|`.

```bash
cd ~/robot-recorder/tools
python3 -B snap_trigger.py
python3 -B snap_trigger.py --preview bench_test
```

Expect **File OK** and **Preview only**. Neither command publishes. With an existing map, use a key from that map. After a file or domain change, recreate the adapter in the correct ROS context. With a custom installation directory, replace `~/robot-recorder` throughout and pass `bridge_dir="/absolute/path/to/zenoh"` to the adapter.

## 2. Connect the alarm callback

In the robot application's launch environment, add the adapter directory before starting your normal ROS 2 Python node.

```bash
export PYTHONPATH="$HOME/robot-recorder/tools${PYTHONPATH:+:$PYTHONPATH}"
```

Call `init_snap()` once after initializing the node. Call `on_joint_warning(active)` from your existing feedback callback. This example takes the first observation as a baseline and sends once on a false-to-true transition. If the controller already emits one notification per event, call `send()` directly once per notification.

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

Store each returned request ID. In a normal timer, check `self.snap.status(request_id)` for the latest cached result. Keep the node running until the final receipt. Call `self.snap.close()` before destroying the node if initialization succeeded. A missing or invalid file disables this adapter in the example. Ordinary recording and **Trigger now** remain available.

## 3. Verify without moving the robot

1. Start the publishers. In SNAP Local choose the robot, select data topics, then choose **Event Recorder → Start monitoring**. Wait for **Ready for a trigger**. Leave the trigger topic unselected.
2. To test the entire adapter path, call `self.snap.send("bench_test")` once from the running node after ROS discovery. Watch for `received` and then `saved`. A returned ID only confirms a local publish.
3. To test the wire format without the adapter, use the following alternative in a ROS terminal on the robot. Set the example domain to match the robot. This publishes a **real test event** and bypasses the YAML mapping and adapter receipts.

```bash
export ROS_DOMAIN_ID=0
ros2 topic info -v /snap/event_recorder/trigger
request_id=$(python3 -c 'import uuid; print(uuid.uuid4().hex)')
echo "$request_id"
ros2 topic pub --once /snap/event_recorder/trigger std_msgs/msg/String \
  "{data: 'snap|${request_id}|test_event'}"
```

4. Check **Saving event**, then **Recordings → View topics**. Match the trigger reason, time, message counts and warnings. In a downloaded bag, `event.yaml` contains `triggers[].id`, `reason`, `status`, `data_complete` and `errors`. Keep it with the MCAP files and `metadata.yaml`. Stop monitoring when finished.

### Receipt meanings

| State | What to do |
| --- | --- |
| `pending` | Await acknowledgment. |
| `received` | Accepted or merged. Wait for the final result. |
| `saved` | Find the bag by `recording`. For a lossless claim, compare against source sequences. |
| `partial` | Inspect the saved portion and warnings. |
| `rejected` | Check `action` and monitoring state. The request was declined. |
| `unconfirmed` | Delivery is uncertain after about 2 s. Keep the ID and check again after reconnection. |
| `failed` / `unverified` | Check the recording list and event metadata before relying on the data. |

A request ID identifies one trigger. The Pi assigns an `event_id` to one saved window, which can contain several triggers. The UI may show only the last eight ID characters. Avoid replaying an old alarm after reconnection. The capture window is based on **arrival at the Pi**. A timestamp in the reason cannot move it backwards.

### Other languages and troubleshooting

Publish `std_msgs/msg/String` with Reliable, Volatile QoS on `/snap/event_recorder/trigger`. The payload is `snap|request_id|reason`, at most 4,096 UTF-8 bytes. Use a new ID per event, 1–128 ASCII letters, digits, underscores or hyphens. The `ui_` prefix is reserved. Keep credentials out of YAML and reasons.

If **Trigger now** works but the robot trigger fails, check the selected robot, ROS domain, exact topic name, discovery, bridge connection and receipt state. A visible subscriber alone does not confirm saving. During finalization or the 3 s cooldown, new triggers are not queued. For the default 5 s before / 10 s after window, two accepted triggers 8 s apart with merging on produce one bag ending about 18 s after the first trigger. With merging off, the second trigger during capture is rejected.

</details>
