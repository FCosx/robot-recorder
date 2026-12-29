# SNAP · Recorder user manual

**English** | [简体中文](user-manual.zh-CN.md) · v0.21.1

The robot publishes ROS 2 topics over Ethernet. The Pi saves MCAP bags on its SSD. Any computer that can reach the Pi can control it from a browser.

[Normal recording](#normal-recording) · [Event Recorder](#event-recorder) · [Robot trigger setup](trigger-integration.md) · [Cloud](#cloud-library)

## First-time setup

### 1. Connect the bundle

Connect the SSD to the Pi and the router’s **LAN** port to the switch. Connect the switch to the robot’s Ethernet port or its existing switch. Power on the bundle and check the Pi’s green LED. Keep existing sensor addresses and Wi-Fi settings.

### 2. Start the robot’s publishers

Start the normal sensors and ROS 2 applications. Leave them running for domain detection. Setup needs Humble or Jazzy, Python 3, curl and internet access on the robot.

### 3. Install the bridge once on each robot

Use the robot’s regular ROS account. Download the installer from **GitHub** in a terminal on the robot. For domain scanning and rule details, rerun this step once while idle on robots with a bridge older than v0.21.0.

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.21.1/tools/install_robot_bridge.sh \
  -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh
```

Enter the robot’s sudo password if prompted. Wait for **Setup complete** and resolve any **FAIL** below. The installer detects ROS and the domain (fallback 0), installs a prebuilt bridge and registers the robot. The service starts at boot. Close the terminal. Normal use needs no repeat installation. The bridge includes an optional YAML listener and two templates.

### 4. Open the recorder after setup

- **Robot or wired laptop** — open [192.168.1.182:8080](http://192.168.1.182:8080/) on the bundle network. The robot also has a **Robot Recorder** menu shortcut.
- **Wi-Fi phone or laptop** — On the wired **SNAP Local** page, tap **Wi-Fi** beside the clock to see the network name, address and QR code. Connect your phone to that network and scan the code, or use **Copy URL**. Local has no login. Use a trusted network that allows devices to reach each other. The code contains only the control URL, including its port.
- **NoMachine** — use the robot’s browser through its remote desktop. Downloads stay on the robot.

Use **中文 / EN** in the header to switch languages. Local and Cloud remember the choice separately. Only the robot needs a bridge. Keep its wired link to the Pi connected. Local recording works without internet.

## Normal recording

1. **Available topics** automatically shows the only online registered robot. When prompted, choose one under **Robot**. Both interfaces control the same source. To change robots, finish recording first.
2. Check **Robot ROS domain**. While idle, choose **Scan domains** and click a result to switch immediately. For manual entry, type the number and choose **Apply domain**. It is saved for that robot. The Pi stays on domain 1.
3. Use **Refresh topics** for a fresh bandwidth estimate. Select topics. Optionally set a size or time limit in **Split MCAP files**. Leave both blank for one file.
4. In **Normal recording**, select **Begin recording**. Check any missing publishers. The timer starts on the first sample. Confirm data arrives on every selected topic. Choose **Stop recording** to finish. Wait for finalization.
5. In **Recordings**, use **View topics** for counts and rates or **Download** for a TAR file on the browser device. **Batch delete** selects recordings on this page. Check the listed cloud copies before confirming. Local deletion is permanent.

**If the robot disconnects**, the Pi blocks new starts once it detects the outage. The topic list refreshes automatically after reconnection. An active recording stays on the same robot and can still be stopped. Data missed during the outage cannot be recovered. Check the recording warning before using the bag.

## Event Recorder

Use **SNAP Local**. Stop ordinary recording before monitoring, and stop monitoring before switching back. A manual test needs no trigger configuration.

For automatic capture, configure [trigger-rules.yaml](trigger-integration.md) on the robot. Changes reload automatically. Check for **Auto trigger · 1 rule ready** before monitoring.

Open **Event Recorder → Rules** to check the topic, trigger and rearm conditions. **Last match** counts from the latest rule load. Check the recordings list to confirm the event was saved.

1. Choose **Event Recorder** and select the data topics to buffer. Leave the trigger topic unchecked. **Before trigger (RAM)** and **After trigger** each offer 5, 10, 15, 20, 30 or 40 seconds. Defaults are 5 seconds before and 10 after.

   For 15 seconds or more before a trigger, SNAP sizes the buffers at startup using recent rate estimates. Refresh topics first. Keep the combined rate at or below **80 MiB/s for 30 s** or **60 MiB/s for 40 s** to allow 25% headroom. Incomplete estimates use the window’s maximum budget and cannot guarantee full history. Select fewer topics or shorten the pre-trigger window if needed. Post-trigger data streams to SSD.
2. Choose **Start monitoring**. The Pi keeps a rolling history in RAM. Wait for **Ready for a trigger** before reproducing the issue. If you see **Waiting for data**, check the publishers.
3. Wait for a new alarm or click **Trigger now** once for a manual test.
4. Let **Saving event** finish. In **Recordings → View topics**, check trigger time, reason, counts and integrity warnings. Keep `event.yaml` with the download. After upload, click a trigger marker in the cloud **Preview** timeline to jump to it.
5. Monitoring resumes automatically after saving. Choose **Stop monitoring** and let any active event finish before shutdown. Closing the page leaves monitoring active. Stopping without a trigger creates no bag.

**Merge overlapping triggers** is on by default. With the default window, a second trigger 8 s later extends the same bag to about 18 s after the first trigger and keeps both markers. Turning merging off rejects new triggers during capture. Triggers do not queue during finalization or the 3 s cooldown. The Pi uses trigger arrival time with about 100 ms of margin on each side.

## Safe shutdown

1. Stop recording or monitoring. Wait for saving and downloads to finish. Finish or stop uploads.
2. On the bundle’s wired LAN, open [SNAP Local](http://192.168.1.182:8080/). Click the power icon at the top, then **Shut down** within 30 seconds. No PIN is required. The confirmation reads “You’ll need to turn it back on manually.”
3. Verify that the Pi has shut down before removing power. A disconnected page alone cannot confirm shutdown.

The Wi-Fi address and LoRa page have no shutdown control. Maintainers can also use SSH.

```bash
ssh -tt recorder@192.168.1.182 'sudo poweroff'
```

For Wi-Fi, substitute the Pi’s Wi-Fi address. Ask the maintainer for the Pi password. Wait for shutdown to finish before removing power.

## Optional LoRa control

The [LoRa guide](lora-remote.md) covers control and status without an IP connection from the operator to the Pi. The sensor stream still uses Ethernet.

## Cloud library

- In **Recordings**, check **Cloud connected** and the route. The Pi prefers the router and can fall back to connected Wi-Fi when the router has no internet. The robot link stays wired.
- **Manual upload** is the default. Choose **Upload to cloud** for a finished bag. Confirm **Automatic upload** to also upload earlier pending bags while idle. **Stop uploads** returns to manual mode. **Resume upload** restarts pending work.
- The Pi compresses losslessly and prioritizes recording. Before local deletion, confirm **In cloud**. **Previously uploaded** only confirms upload history. For **In cloud trash**, restore the cloud copy first. For **Removed from cloud**, choose **Re-upload** manually.
- Sign in to [SNAP Cloud](https://154.8.234.96/) with an account supplied privately. Filter by date or tags. Open **Preview** and select one to four topics. No topics are preselected. Administrators can use **Batch delete** to move bags to **Trash** and restore them there. Drag the timeline to inspect an event. Edit tags via the recording menu. Where enabled, **Quick Summary** generates a draft on request. Check it against the recording.
- **Download bag** saves a TAR on the browser device. Extract it with `metadata.yaml` and all referenced `.mcap` files together. Sign out on shared devices.

## Troubleshooting

Use these sections only when needed. Commands marked **robot** run as the bridge installation user; **Pi** commands run on the recorder.

<details>
<summary>Wi-Fi, NoMachine or browser connection</summary>

- **Pi Wi-Fi address** — if it changes, check the wired page again. If the header shows **No Wi-Fi address**, check the connection on the **Pi** with `ip -4 -brief address show dev wlan0`. Use the address without `/24`. No IPv4 address means this option is not ready. Guest Wi-Fi/client isolation may block device-to-device access; same Wi-Fi does not automatically route to the Pi’s wired address.
- **NoMachine**: with NoMachine installed on both computers, connect to the **robot’s desktop** and open the wired UI in the **robot’s browser**. [NoMachine guide](https://www.nomachine.com/support/documents/getting-started-with-nomachine). Downloads then stay on the robot. For preview/download on your own device, upload to cloud and open the cloud website in your own browser. Closing NoMachine does not stop recording.
- **Connection test**: on the browser computer (the robot when using NoMachine), run:

```bash
ip -4 route get 192.168.1.182
curl -q --noproxy '*' -fsS --connect-timeout 3 --max-time 6 \
  http://192.168.1.182:8080/api/status
```

For a Wi-Fi browser, substitute the Pi’s Wi-Fi IP in both commands. Status JSON means the service is reachable. A browser-only **502** may need a proxy bypass for the Pi’s IP. Check Pi power/SSD if the service is unavailable. The local UI has no login; use a trusted LAN.

**Changed Pi wired address**: check the router’s lease list for `robot-recorder`, or run on the robot/laptop:

```bash
timeout 5 getent ahostsv4 robot-recorder.local | awk '{print $1}' | sort -u
ssh recorder@robot-recorder.local 'ip -4 -brief address show dev eth0'
```

The name may return Wi-Fi; use **eth0** for bridge setup. If name lookup fails, check on the Pi’s local terminal or the router. `robot-recorder.local` is optional, not guaranteed.

A wired **browser-only** Linux laptop without a recorder address can use this network-only helper (no ROS/bridge installation):

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.21.1/tools/robot_network.py \
  -o /tmp/robot_recorder_network.py &&
python3 -B /tmp/robot_recorder_network.py
```

</details>

<details>
<summary>Installer or network setup fails</summary>

- **GitHub download timeout**: confirm the robot’s internet access and rerun the same step-3 commands. Downloads can fail intermittently; do not change sensor IPs to fix this.
- **Multiple Ethernet ports**: inspect `ip -brief link`, then rerun with the connected port, for example `bash /tmp/install_robot_bridge.sh --interface eno1`.
- **Subnet/address conflict**: stop and ask the maintainer for a non-overlapping recorder subnet. ARP cannot detect powered-off static devices.
- **No active NetworkManager Ethernet profile**: automatic addressing stops unchanged. Ask the robot administrator to configure a secondary address using its existing network manager. Do not overwrite sensor settings.
- **ROS/domain detection**: use the normal account running the robot’s ROS nodes. Unknown domains default to **0**; correct the value through **Apply domain**. If needed, explicitly choose installed ROS/version, for example:

```bash
bash /tmp/install_robot_bridge.sh --ros-distro humble --domain 5
```

Use `jazzy` for Jazzy. This changes the bridge’s listening domain, not the publishers. Standard ROS types are supported; custom types are outside scope. If a prebuilt package is unavailable, contact the maintainer.

**What setup changes**: a working wired connection is left alone; otherwise it adds one checked secondary address, preserving existing IPs, method, gateway, DNS, Wi-Fi and autoconnect. It never cycles the connection. Bundle DHCP serves reserved devices only. The added address persists with its profile; source ROS settings and DDS buffers are saved.

`--dry-run` previews changes. Failed setup removes its new address; self-check exit **2** keeps the installed connection for diagnosis. Root-owned rollback records are in `/var/lib/robot-recorder/network/`. To undo an added address, stop recording and the bridge, then use the exact printed record:

```bash
read -rp 'Network record path printed by setup: ' NETWORK_RECORD
sudo python3 -B ~/robot-recorder/tools/robot_network.py --undo "$NETWORK_RECORD"
```

For a changed Pi wired IP, stop recording, rerun step 3’s download command, then:

```bash
read -rp 'New Pi wired IP: ' PI_IP
bash /tmp/install_robot_bridge.sh --pi-url "http://$PI_IP:8080" --configure-only
```

This keeps the saved domain. For custom installation folders, substitute their paths in maintenance commands.

</details>

<details>
<summary>Missing topics, recording warnings or bridge maintenance</summary>

On the **robot**, run the read-only setup check:

```bash
python3 -B ~/robot-recorder/tools/check_robot_setup.py
```

It is safe during recording and does not subscribe to sensor data. Confirm publishers/domain, then **Refresh topics**. The Pi’s receiving domain stays **1**; changing the UI’s Robot ROS domain does not change publishers. The robot needs direct wired access to Pi TCP **7447**.

Check the **robot’s** bridge and logs:

```bash
systemctl --user status robot-recorder-source-bridge.service --no-pager
journalctl --user -u robot-recorder-source-bridge.service -n 30 --no-pager
pgrep -af '[z]enoh-bridge-ros2dds'
```

**Paired and on standby** is expected on an unselected robot. Only the selected robot should run one `zenoh-bridge-ros2dds-fixed`. Check **Robot** in the UI before restarting anything. On the Pi, `systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service` should return three `active` lines. Do not run a second bridge.

While idle, choose the needed action below; do not run them all:

```bash
systemctl --user restart robot-recorder-source-bridge.service  # Recover/reload
systemctl --user stop robot-recorder-source-bridge.service     # Stop for now
systemctl --user start robot-recorder-source-bridge.service    # Start again
```

To stop immediately **and disable boot startup**:

```bash
systemctl --user disable --now robot-recorder-source-bridge.service
```

Restore boot startup with `systemctl --user enable --now robot-recorder-source-bridge.service`. Closing the browser or unplugging the bundle does not disable startup. If the bridge fails after reboot, rerun step 3 while idle; do not start another bridge.

**Empty bag**: keep publishers running, SSH to the Pi, then run on the **Pi**:

```bash
source /opt/ros/jazzy/setup.bash
read -rp 'Topic to check (starting with /): ' TOPIC
timeout 10 env -u ROS_LOCALHOST_ONLY \
  ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET \
  CYCLONEDDS_URI="file://$HOME/robot-recorder/zenoh/pi-cyclonedds.xml" \
  ros2 topic echo "$TOPIC" --once --no-arr
```

A slow/event-driven topic may time out even with a working link. Keep suspicious bags/logs for the maintainer. Warnings distinguish reported/verified loss, possible loss and interrupted robot connections; no warning is not proof of completeness. The timer starts at first subscription; bag duration spans recorded messages. Finalization may keep growing the file. Bandwidth estimates are brief snapshots, not guaranteed capacity; **—** means unknown.

</details>

<details>
<summary>Cloud preview, storage and account help</summary>

- **Upload missing**: confirm **In cloud**, then refresh the cloud library. An unfinished upload is not listed as complete. Radio connection does not imply cloud connection. Compression needs temporary Pi space; resume may repeat preparation/checks.
- **Preview**: Fast caps images at 480×270; HD at 1280×720, preserving aspect ratio without enlarging smaller images. Both are sampled previews; original/downloaded files stay unchanged. First preparation may wait/buffer. **Stop loading** cancels preparation; **Retry preview** retries. Depth uses distance colours; black means no return. PointCloud2 supports 3D rotation/zoom/**Reset view**/**Fit**, with XY fallback; dedicated 2D LaserScan display remains future work.
- **Cloud storage**: local Delete affects only the Pi copy. Administrators can move cloud recordings to **Trash**, **Restore** them, or confirm **Delete permanently** to free space. Trash still uses storage. Automatic deletion is off; independent bag backups are not promised.
- **Accounts**: the maintainer creates users in **Users → Create account** and shares temporary passwords privately. Users set their own password at first sign-in. Administrators can reset/delete other accounts; this keeps recordings. The sole administrator uses **Change password** and cannot be deleted/randomly reset. Ordinary users need only their cloud website account, not a server or cloud-provider login.
- **Website/sign-in failure**: check the full HTTPS address/internet, then ask the maintainer for access or password reset. No special networking client is required.

</details>
