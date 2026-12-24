# SNAP · Pi maintenance

**English** | [简体中文](recorder-executable.zh-CN.md)

Operators follow the [user manual](user-manual.md). The [v0.18.1 ARM64 archive](https://github.com/FCosx/robot-recorder/releases/download/v0.18.1/robot-recorder-linux-aarch64.tar.gz) is a maintenance component for a prepared Pi 5 running Ubuntu 24.04.5, Python 3.12.3 and ROS 2 Jazzy. A blank Pi also requires provisioning of system services, dependencies, storage and external resources.

| Item | Value |
| --- | --- |
| Build | `20261224.pre10-745b8966532a` |
| ELF size | 2,996,192 bytes |
| SHA-256 | `0a806e8c1d1b1211c348af5f97a91cb4ae3489d11d9a1512d52df0a8ee21cf29` |
| Entry | `/opt/robot-recorder/current/robot-recorder` |

Install `snap-normal-recorder` and `snap-event-engine` as executables beside `robot-recorder` in the same release directory. Deploy the matching `index.html` to the recorder web root. Keep the matching source gate and clock services. Roll back both helpers and the page together.

1. When idle, stop transfers and preserve the current installation, device identity, settings, pairing counters and storage mount. Verify the release checksums. Keep live counters when rolling back.
2. Use the maintainer’s deployment procedure for the executable and matching external UI, helpers and resources. The source gate service controls robot input on TCP 7447. The matching `snap-source-gate.conf` drop-in is required by both `robot-recorder.service` and `robot-recorder-bridge.service`. Do not enable source selection without the matching gate. The archive includes unit templates. The prepared system supplies external resources and private configuration.
3. Check the installed version and services. Update older robots and LoRa laptops separately as described in the guides. The cloud service is separate.

After restarting the recorder, refresh SNAP Local and check that **Event Recorder → Before trigger (RAM)** offers 10 s. The default remains 5 s. Existing v0.18.0 bridges, LoRa clients and trigger configurations remain compatible.

```bash
/opt/robot-recorder/current/robot-recorder --version
systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service robot-recorder-lora.service
```

See [validation](pi-validation.md) for measured results. Compilation does not protect credentials. Keep them outside release artifacts.
