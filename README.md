# Robot Recorder · SNAP

**English** | [简体中文](README.zh-CN.md)

When a robot stops unexpectedly, the most useful evidence may be the few seconds **before** the alarm. SNAP (System Node Acquisition Platform) records selected ROS 2 streams on a Raspberry Pi 5. Its browser interface supports continuous recording and trigger-based capture, even when the robot has no internet connection.

[Setup guide](docs/user-manual.md) · [Event Recorder](docs/user-manual.md#event-recorder) · [Bench results](docs/pi-validation.md) · [Downloads](https://github.com/FCosx/robot-recorder/releases)

```mermaid
flowchart LR
    R["Robot · ROS 2"] -->|Zenoh over Ethernet| P["Raspberry Pi 5"]
    B["Local browser"] <-->|Control and status| P
    L["LoRa remote"] <-->|Optional radio link| P
    P -->|Save locally| S["SSD · MCAP"]
    S -.->|Optional upload| C["Cloud · synchronized replay"]
```

## Example · Investigating a robot stop

1. **Choose the evidence.** Select camera images, joint positions, velocities and controller status in the browser. For continuous capture, start and stop a normal recording.
2. **Capture the event.** In Event Recorder, the Pi keeps a rolling buffer in RAM. With the default settings an alarm saves the previous 5 seconds and the following 10 seconds. If a second alarm arrives 8 seconds later, merging keeps both markers and extends the recording to 18 seconds after the first alarm.
3. **Review the sequence.** Open the local MCAP bag or upload it to the cloud. Jump to a trigger marker and scrub up to four topics together to compare the controller report with motion and video.

## Measured results

| Bench test | Observation |
| --- | --- |
| Sustained recording over Gigabit Ethernet | 39,600 of 39,600 messages saved at 110 MiB/s for 180 seconds |
| Stationary six-axis arm, four 20 Hz streams | All 1,600 messages saved across 10 seconds before and 10 seconds after a software trigger on the updated Pi |
| Triggered capture with four simulated 20 Hz streams | All 1,200 messages in the requested 15-second window were present |
| RealSense D435i | 565 messages across five streams and two MCAP segments |

These are separate tests on the [documented hardware and workloads](docs/pi-validation.md). This repository provides the operator guides, installers, integration examples and release downloads for a prepared recorder.

## Start here

1. [Set up the robot and record your first bag](docs/user-manual.md). Download the bridge installer from GitHub on each robot once. A laptop used only for the browser needs no installation.
2. Start the robot’s publishers. The Pi connects to one registered robot automatically. If several are online, select **Robot** under **Available topics**. Each recording uses one robot.
3. For a rolling pre-trigger buffer and automatic capture, see [Event Recorder](docs/user-manual.md#event-recorder) and [automatic YAML triggers](docs/trigger-integration.md). Use **Trigger now** to try it without code.
4. Optional extras include [LoRa remote control](docs/lora-remote.md) without an IP connection to the Pi and [cloud upload and playback](docs/user-manual.md#cloud-library).

On the wired **SNAP Local** page, tap **Wi-Fi** beside the clock to see the network name, address and QR code. Connect your phone to that network and scan the code, or use **Copy URL**. Local has no login. Use a trusted network that allows devices to reach each other.

Choose 5, 10, 15, 20, 30 or 40 seconds on either side of a trigger. For 30 or 40 seconds of history, keep total bandwidth at or below 80 or 60 MiB/s respectively.

## Upgrading to v0.21.1

The shutdown dialog now says “You’ll need to turn it back on manually.” Robots with the v0.21.0 bridge need no reinstall.

Open **SNAP Local → Event Recorder → Rules** to check topics, trigger and rearm conditions, and the last match. When idle, use the power icon on the bundle’s wired network to confirm shutdown.

Update the [Pi executable and Local page](docs/recorder-executable.md) and [LoRa client](docs/lora-remote.md). For bridges older than v0.21.0, rerun the [bridge installer](docs/user-manual.md) once while the robot is idle.

[Release and checksums](https://github.com/FCosx/robot-recorder/releases/tag/v0.21.1) · [Validation](docs/pi-validation.md) · [Pi maintenance](docs/recorder-executable.md) · [Bridge packages](bridge-packages/README.md) · [Notices](THIRD_PARTY_NOTICES.md)
