# SNAP · Robot Recorder

**English** | [简体中文](README.zh-CN.md)

SNAP (System Node Acquisition Platform) records selected ROS 2 topics on a Raspberry Pi 5 with an SSD. Use a browser to select topics, start or stop recording, inspect messages and download MCAP bags. Local recording works offline after setup.

## Start here

1. [Set up the robot and record your first bag](docs/user-manual.md). Download the bridge installer from GitHub on each robot once. A laptop used only for the browser needs no installation.
2. Start the robot’s publishers. The Pi connects to one registered robot automatically. If several are online, select **Robot** under **Available topics**. Each recording uses one robot.
3. For a rolling pre-trigger buffer and automatic capture, see [Event Recorder](docs/user-manual.md#event-recorder) and [robot trigger integration](docs/trigger-integration.md). Use **Trigger now** to try it without code.
4. Optional extras include [LoRa remote control](docs/lora-remote.md) without an IP connection to the Pi and [cloud upload and playback](docs/user-manual.md#cloud-library).

## Upgrading to v0.18.0

Have the maintainer update the prepared Pi first. While idle, rerun step 3 of the manual once on each older robot. Update a separate LoRa laptop with the [matching installer](https://github.com/FCosx/robot-recorder/releases/download/v0.18.0/recorder-lora-remote.pyz). Keep its pairing and counter files.

[Release and checksums](https://github.com/FCosx/robot-recorder/releases/tag/v0.18.0) · [Validation](docs/pi-validation.md) · [Pi maintenance](docs/recorder-executable.md) · [Bridge packages](bridge-packages/README.md) · [Notices](THIRD_PARTY_NOTICES.md)
