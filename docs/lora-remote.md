# SNAP · LoRa remote

**English** | [简体中文](lora-remote.zh-CN.md) · v0.21.0

Complete the [robot setup](user-manual.md) first. The radio carries commands and status. Sensor data travels over Ethernet and recordings stay on the Pi. The operator laptop needs Linux, Python 3, OpenSSL and a paired USB radio. No ROS installation or Pi IP address is required.

## Install or update on the operator laptop

If updating, stop the existing controller first with `python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop`. For an older foreground process, use Ctrl+C in its terminal. Keep the existing pairing and counter files.

```bash
curl -q -fL --retry 3 --retry-all-errors \
  https://github.com/FCosx/robot-recorder/releases/download/v0.21.0/recorder-lora-remote.pyz \
  -o recorder-lora-remote.pyz &&
python3 recorder-lora-remote.pyz install
```

On first installation, enter the pairing passcode supplied privately by the maintainer. An already paired laptop keeps its settings and counter. For offline installation, copy the installer from a USB drive and run only the last line.

## Connect and record

1. Attach both antennas before connecting the radios. Close serial terminals. Open **Robot Recorder LoRa** in the application menu, or run `python3 -B ~/robot-recorder/tools/lora_recorder.py open`.
2. Wait for **Radio connected** at [127.0.0.1:8081](http://127.0.0.1:8081/) on this laptop. The page is local to the operator laptop. Only one controller should use the radio.
3. One online robot connects automatically. If prompted, choose **Robot** in **Available topics**. Check **Robot ROS domain**. While idle, choose **Scan domains** and click a result to switch immediately. For manual entry, type the number and choose **Apply domain**. Click **Refresh topics** and select topics. Optionally set **Split MCAP files**.
4. Choose **Begin recording** and wait for confirmation from the Pi. Click **Stop recording** and wait for finalization. If the reply is lost, check the next status before retrying.
5. **Refresh recordings** lists saved bags. **View topics** shows counts and warnings. Check **In cloud** before using **Delete** to remove a Pi copy. Use the Pi page or [cloud library](user-manual.md#cloud-library) for downloads.

The Pi and radio pages share one robot selection. If the robot link drops, starting is blocked after detection. An active normal recording remains on that robot. With a working radio you can still stop it. Reconnection refreshes the topic list but cannot recover missing data.

Closing the browser leaves the controller running. Stop it explicitly with

```bash
python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop
```

## Event monitoring

1. Choose **Event Recorder** and select the data topics to buffer. Leave the trigger topic unchecked. **Before trigger (RAM)** and **After trigger** each offer 5, 10, 15, 20, 30 or 40 seconds. Defaults are 5 seconds before and 10 after.

   For 15 seconds or more before a trigger, SNAP sizes the buffers at startup using recent rate estimates. Refresh topics first. Keep the combined rate at or below **80 MiB/s for 30 s** or **60 MiB/s for 40 s** to allow 25% headroom. Incomplete estimates use the window’s maximum budget and cannot guarantee full history. Select fewer topics or shorten the pre-trigger window if needed. Post-trigger data streams to SSD.
2. Click **Start monitoring** and wait for **Ready for a trigger**. The Pi buffers data in RAM. Wait for a [YAML rule](trigger-integration.md) on the robot or click **Trigger now** once. The manual trigger takes effect when it reaches the Pi.
3. **Merge overlapping triggers** is on by default. Another trigger during capture or a click on **Extend event** extends the same bag. With merging off, triggers during capture are rejected.
4. Click **Stop monitoring** on either page and wait for the Pi to return to idle. Stop before changing the window. Use **Refresh recordings** to verify saved events.

Normal recording and monitoring are mutually exclusive. Monitoring continues if the radio disconnects. Check the current status before retrying. Event controls require v0.19.3 or later on both the Pi and LoRa laptop. With an older version, use [SNAP Local](user-manual.md#event-recorder).

## Troubleshooting

- **No page** — open the launcher first. For a foreground log run `python3 -B ~/robot-recorder/tools/lora_recorder.py remote` and keep the terminal open.
- **No radio** — check `ls -l /dev/ttyUSB*`. For multiple adapters choose the correct device with `python3 -B ~/robot-recorder/tools/lora_recorder.py open --port /dev/ttyUSB0`. If permission is denied, run `sudo usermod -aG dialout "$USER"` and sign out and back in.
- **Connected but no topics** — check the robot’s publishers and bridge. The controller polls for status every second plus radio latency. Lists transfer in chunks and take longer than status. A radio connection does not imply the robot or cloud is online.
- **Cloud** — upload controls act on the Pi. The Pi needs its own internet connection. See [upload options](user-manual.md#cloud-library).

**Local only** — Open **Event Recorder → Rules** on the Local page for rule details. Use its power button on the bundle’s wired LAN for shutdown.
