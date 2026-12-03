# Robot Recorder User Manual

**English** | [简体中文](user-manual.zh-CN.md)

The **robot publishes topics**, the **Pi records to its SSD**, and a **browser controls recording**. This guide assumes a prepared Pi/router/switch bundle and a robot with ROS 2 **Humble or Jazzy**, Python 3 and curl. First-time installation needs internet access; routine local recording does not.

## First-time setup

### 1. Connect and power on

Keep the Pi’s SSD connected. Power on the Pi, router and switch. Connect the bundle switch to the **robot’s Ethernet port or existing switch**; use the router’s **LAN** port. Keep the robot’s existing IP addresses and Wi-Fi settings. If the Pi stays red, press its power button once.

### 2. Start the robot’s publishers

Start the robot’s normal sensor/ROS programs and leave them running.

### 3. Install the bridge on the robot

In the **robot’s terminal**, run as its normal ROS user. Download from **GitHub**, not the Pi:

```bash
curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
  https://raw.githubusercontent.com/FCosx/robot-recorder/main/tools/install_robot_bridge.sh \
  -o /tmp/install_robot_bridge.sh &&
bash /tmp/install_robot_bridge.sh
```

Enter the **robot’s sudo password** if asked. The installer detects ROS/domain, prepares the connection and installs a prebuilt bridge. No compilation or workspace setup is needed. Wait for **Setup complete**; resolve any **FAIL** first.

The bridge starts automatically on future boots. You can close the terminal; do not start a second bridge.

### 4. Open the UI after setup finishes

- **On the robot**: open **Robot Recorder** from its application menu, or [http://192.168.1.182:8080](http://192.168.1.182:8080).
- **On a separate wired laptop**: use that address after establishing its connection to the bundle. If it cannot connect, see Troubleshooting below.
- **On a separate Wi-Fi laptop**: if the **Pi and laptop are already on the same Wi-Fi**, use `http://PI_WIFI_IP:8080`, replacing `PI_WIFI_IP` with the **Pi’s Wi-Fi address**. No laptop Ethernet cable is needed. `192.168.1.182` is the Pi’s wired address.

- **Through NoMachine**: connect to the robot’s desktop and use its browser; downloads stay on the robot.

A browser-only laptop needs no ROS or bridge installation. Keep the **robot-to-Pi Ethernet/Zenoh link** connected.

## Everyday recording

After setup, power on the bundle and robot, start the publishers, then open the UI.

1. Wait for **Ready to record**. Check **Robot ROS domain**; if wrong, enter the publishers’ domain and click **Apply domain** while idle. The value is saved across reboots.
2. Click **Refresh topics** and select topics. Optionally set a file size/time under **Split MCAP files**; leave both blank for one file.
3. Click **Begin recording**.
4. Click **Stop recording** and wait for finalization before disconnecting anything.
5. Use **View topics** for counts/rates, **Download** for a TAR copy, or **Delete** to permanently remove the Pi copy. Downloads go to the **computer running the browser**.

### Shut down safely

Finish recording and transfers. From a computer that can reach the Pi, run:

```bash
ssh -tt recorder@192.168.1.182 'sudo poweroff'
```

For Wi-Fi access, substitute the Pi’s Wi-Fi IP. Ask the maintainer for the Pi password. Wait for shutdown to finish before removing power.

## Optional enhancement: LoRa control

Follow the [LoRa Remote Guide](lora-remote.md). It provides remote topic selection, Start/Stop and status without a Pi IP or site-network connection on the remote laptop. Sensor data still travels over the robot-to-Pi link; LoRa carries no bags.

## Optional cloud upload

In **Recordings on the recorder**, beside **Refresh recordings**:

- **Manual upload** is the default: choose **Upload to cloud** on a completed recording.
- **Automatic upload** requires confirmation and uploads completed recordings while idle, including older ones.
- **Stop uploads** cancels compression/transfer/queued work and returns to Manual; **Resume upload** continues a recording’s upload.

Starting uploads/Automatic requires **Cloud connected**. Stop and return-to-Manual remain available when cloud access fails, provided the recorder/radio link works. The Pi needs its own internet connection. Uploads use lossless MCAP compression; recording takes priority. **Uploaded to cloud** confirms verification; the local original remains until you delete it.

## Cloud website

Open [https://154.8.234.96](https://154.8.234.96) on any internet-connected device. Ask the maintainer for an individual account; credentials are supplied privately. If prompted at first sign-in, choose a password of at least 12 characters.

In **Recording library**, search recordings, use **View topics** or **Download bag**, or choose **Preview data**. Select **Single topic** or **Synchronized** (up to four topics), choose image quality, then **Start preview**. Use **Pause/Resume** or drag the timeline; synchronized panels move together.

Downloads go to the device running the browser. Extract the TAR and keep `metadata.yaml` with every referenced `.mcap` segment. Sign out on shared computers.

## Troubleshooting

Use these sections only when needed. Commands marked **robot** run as the bridge installation user; **Pi** commands run on the recorder.

<details>
<summary>Wi-Fi, NoMachine or browser connection</summary>

- **Pi Wi-Fi address**: run on the **Pi**: `ip -4 -brief address show dev wlan0`. Use the address without `/24`. No IPv4 address means this option is not ready. Guest Wi-Fi/client isolation may block device-to-device access; same Wi-Fi does not automatically route to the Pi’s wired address.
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
  https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.16.0/tools/robot_network.py \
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

Expect one `zenoh-bridge-ros2dds-fixed`. Stop old/manual duplicates; do not launch `/usr/bin/zenoh-bridge-ros2dds` alongside it. On the **Pi**, `systemctl is-active robot-recorder-bridge.service robot-recorder.service` should show two `active` lines.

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

- **Upload missing**: confirm **Uploaded to cloud**, then refresh the cloud library. An unfinished upload is not listed as complete. Radio connection does not imply cloud connection. Compression needs temporary Pi space; resume may repeat preparation/checks.
- **Preview**: Fast caps images at 480×270; HD at 1280×720, preserving aspect ratio without enlarging smaller images. Both are sampled previews; original/downloaded files stay unchanged. First preparation may wait/buffer. **Stop loading** cancels preparation; **Retry preview** retries. Depth uses distance colours; black means no return. PointCloud2 supports 3D rotation/zoom/**Reset view**/**Fit**, with XY fallback; dedicated 2D LaserScan display remains future work.
- **Cloud storage**: local Delete affects only the Pi copy. Administrators can move cloud recordings to **Trash**, **Restore** them, or confirm **Delete permanently** to free space. Trash still uses storage. Automatic deletion is off; independent bag backups are not promised.
- **Accounts**: the maintainer creates users in **Users → Create account** and shares temporary passwords privately. Users set their own password at first sign-in. Administrators can reset/delete other accounts; this keeps recordings. The sole administrator uses **Change password** and cannot be deleted/randomly reset. Ordinary users need only their cloud website account, not a server or cloud-provider login.
- **Website/sign-in failure**: check the full HTTPS address/internet, then ask the maintainer for access or password reset. No special networking client is required.

</details>
