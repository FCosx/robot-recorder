# SNAP · Pi maintenance

**English** | [简体中文](recorder-executable.zh-CN.md)

Operators follow the [user manual](user-manual.md). The [v0.17.0 ARM64 archive](https://github.com/FCosx/robot-recorder/releases/tag/v0.17.0) is a maintenance component for a prepared Pi 5 running Ubuntu 24.04.5, Python 3.12.3 and ROS 2 Jazzy. A blank Pi also requires provisioning of system services, dependencies, storage and external resources.

| Item | Value |
| --- | --- |
| Build | `20261221.reconnect1-6d57d6fba140` |
| ELF size | 2,384,088 bytes |
| SHA-256 | `8d425a9112cb03f05da8842d8a7d6e1fbe6c46305bb1867123ef31a1c2b3ffd0` |
| Entry | `/opt/robot-recorder/current/robot-recorder` |

1. When idle, stop transfers and preserve the current installation, device identity, settings, pairing counters and storage mount. Verify the release checksums. Keep live counters when rolling back.
2. Use the maintainer’s deployment procedure for the executable and matching external UI, helpers and resources. The source gate service controls robot input on TCP 7447. The matching `snap-source-gate.conf` drop-in is required by both `robot-recorder.service` and `robot-recorder-bridge.service`. Do not enable source selection without the matching gate. The archive includes unit templates. The prepared system supplies external resources and private configuration.
3. Check the installed version and services. Update older robots and LoRa laptops separately as described in the guides. The cloud service is separate.

```bash
/opt/robot-recorder/current/robot-recorder --version
systemctl is-active snap-source-gate.service robot-recorder-bridge.service robot-recorder.service robot-recorder-lora.service
```

See [validation](pi-validation.md) for measured results. Compilation does not protect credentials. Keep them outside release artifacts.
