# SNAP · Pi maintenance

**English** | [简体中文](recorder-executable.zh-CN.md)

Operators follow the [user manual](user-manual.md). The [v0.19.1 ARM64 archive](https://github.com/FCosx/robot-recorder/releases/download/v0.19.1/robot-recorder-linux-aarch64.tar.gz) is a maintenance component for a prepared Pi 5 running Ubuntu 24.04.5, Python 3.12.3 and ROS 2 Jazzy. A blank Pi also requires provisioning of system services, dependencies, storage and external resources.

| Item | Value |
| --- | --- |
| Build | `20261225.lora19-2c8dddf17e55` |
| ELF size | 2,997,392 bytes |
| SHA-256 | `696f488ec1137d3a1e5a4ab2dd30f50ba8b2b8f3a2b0f488168cc04ab56d2461` |
| Entry | `/opt/robot-recorder/current/robot-recorder` |

Install `snap-normal-recorder` and `snap-event-engine` as executables beside `robot-recorder` in the same release directory. Deploy the matching `index.html` to the recorder web root. Keep the matching source gate and clock services. Roll back both helpers and the page together.

1. When idle, stop transfers and preserve the current installation, device identity, settings, pairing counters and storage mount. Verify the release checksums. Keep live counters when rolling back.
2. Use the maintainer’s deployment procedure for the executable and matching external UI, helpers and resources. The source gate service controls robot input on TCP 7447. The matching `snap-source-gate.conf` drop-in is required by both `robot-recorder.service` and `robot-recorder-bridge.service`. Do not enable source selection without the matching gate. The archive includes unit templates. The prepared system supplies external resources and private configuration.
3. Check the installed version and services. Update older robots and LoRa laptops separately as described in the guides. The cloud service is separate.

Update the executable and page together. While idle, upgrade the robot bridge and follow the [YAML guide](https://github.com/FCosx/robot-recorder/blob/v0.19.1/docs/trigger-integration.md). Verify the automatic trigger status in Event Recorder. For trigger status over LoRa, update the Pi LoRa service and the [operator laptop](https://github.com/FCosx/robot-recorder/blob/v0.19.1/docs/lora-remote.md). Older clients retain basic monitoring.

```bash
/opt/robot-recorder/current/robot-recorder --version
systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service robot-recorder-lora.service
```

See [validation](pi-validation.md) for measured results. Compilation does not protect credentials. Keep them outside release artifacts.
