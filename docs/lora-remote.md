# SNAP · LoRa remote

**English** | [简体中文](lora-remote.zh-CN.md) · v0.19.1

Complete the [robot setup](user-manual.md) first. The radio carries commands and status. Sensor data travels over Ethernet and recordings stay on the Pi. The operator laptop needs Linux, Python 3, OpenSSL and a paired USB radio. No ROS installation or Pi IP address is required.

## Install or update on the operator laptop

If updating, stop the existing controller first with `python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop`. For an older foreground process, use Ctrl+C in its terminal. Keep the existing pairing and counter files.

```bash
curl -q -fL --retry 3 --retry-all-errors \
  https://github.com/FCosx/robot-recorder/releases/download/v0.19.1/recorder-lora-remote.pyz \
  -o recorder-lora-remote.pyz &&
python3 recorder-lora-remote.pyz install
```

On first installation, enter the pairing passcode supplied privately by the maintainer. An already paired laptop keeps its settings and counter. For offline installation, copy the installer from a USB drive and run only the last line.

## Connect and record

1. Attach both antennas before connecting the radios. Close serial terminals. Open **Robot Recorder LoRa** in the application menu, or run `python3 -B ~/robot-recorder/tools/lora_recorder.py open`.
2. Wait for **Radio connected** at [127.0.0.1:8081](http://127.0.0.1:8081/) on this laptop. The page is local to the operator laptop. Only one controller should use the radio.
3. One online robot connects automatically. If prompted, choose **Robot** in **Available topics**. Check **Robot ROS domain**, click **Refresh topics** and select topics. Optionally set **Split MCAP files**.
4. Choose **Begin recording** and wait for confirmation from the Pi. Click **Stop recording** and wait for finalization. If the reply is lost, check the next status before retrying.
5. **Refresh recordings** lists saved bags. **View topics** shows counts and warnings. Check **In cloud** before using **Delete** to remove a Pi copy. Use the Pi page or [cloud library](user-manual.md#cloud-library) for downloads.

The Pi and radio pages share one robot selection. If the robot link drops, starting is blocked after detection. An active normal recording remains on that robot. With a working radio you can still stop it. Reconnection refreshes the topic list but cannot recover missing data.

Closing the browser leaves the controller running. Stop it explicitly with

```bash
python3 -B ~/robot-recorder/tools/lora_recorder.py remote-stop
```

## Event monitoring

Set the window and start or stop monitoring in [SNAP Local](user-manual.md#event-recorder). Event status is read-only on LoRa. Normal recording buttons stay disabled during monitoring.

- **Auto trigger · 1 rule ready** means one [YAML rule](trigger-integration.md) is ready on the robot. The Pi may still be idle.
- **Filling buffer…** indicates warm-up. Wait for **Ready for a trigger** and the before/after times for a full pre-trigger window.
- **Recording event** indicates capture. Check the reason and final save result in SNAP Local.

Update the Pi and remote to v0.19.1 for these details. Older Pi agents still provide basic event status. Stale rule indicators disappear when the robot disconnects.

## Troubleshooting

- **No page** — open the launcher first. For a foreground log run `python3 -B ~/robot-recorder/tools/lora_recorder.py remote` and keep the terminal open.
- **No radio** — check `ls -l /dev/ttyUSB*`. For multiple adapters choose the correct device with `python3 -B ~/robot-recorder/tools/lora_recorder.py open --port /dev/ttyUSB0`. If permission is denied, run `sudo usermod -aG dialout "$USER"` and sign out and back in.
- **Connected but no topics** — check the robot’s publishers and bridge. The controller polls for status every second plus radio latency. Lists transfer in chunks and take longer than status. A radio connection does not imply the robot or cloud is online.
- **Cloud** — upload controls act on the Pi. The Pi needs its own internet connection. See [upload options](user-manual.md#cloud-library).
