# SNAP · Pi validation

**English** | [简体中文](pi-validation.zh-CN.md)

Primary recorder: Raspberry Pi 5 Model B Rev 1.1 / 8 GB, Ubuntu 24.04.5 / ROS 2 Jazzy, active cooler, native ARM64 recorder, Kingston A400 480 GB ext4 SSD over USB 3/UAS and 1-Gbit Ethernet. Lenovo is the robot/source; an operator laptop only opens the UIs and performs maintenance. The Pi receives on domain **1**; the robot source domain is independently selected and saved. Standard ROS messages are supported.

## v0.18.1 · 10-second pre-trigger test · 24 December 2026

A stationary, disabled six-axis arm supplied real joint positions, velocities, command feedback and controller status at 20 Hz. The robot computer sent a software trigger through Zenoh. The updated Pi recorded 200 messages per topic before the trigger and 200 after it, covering both 10-second intervals. MCAP readback confirmed all 1,600 messages in the requested window and 16 more in the receive margins. The 404 controller sample IDs were consecutive, and their timestamps matched all three joint streams. The trigger received a final `saved` receipt.

This test used the Pi build in v0.18.1. The original v0.18.0 Pi package offers up to 5 seconds before a trigger.

## v0.18.0 · 24 December 2026

- A Lenovo NUC sent four simulated arm topics at 20 Hz through Zenoh. The 7.249 s normal recording held 146 messages per topic, 584 total, with consecutive sequences between the first and last samples of each stream.
- Event capture retained all 1,200 source messages expected from 5 s before to 10 s after the trigger, 1,220 including margins. MCAP readback, trigger ID, event ID and the saved receipt agreed.
- The physical LoRa client showed monitoring, capture, resumed monitoring and idle. No new SSD I/O errors or undervoltage occurred. This short regression used simulated telemetry. It did not reproduce a physical arm fault.

## v0.17.0 · 21 December 2026

- One online registered robot connects automatically. When several are present, the operator selects one in the local or LoRa UI. Selection stays locked through recording and finalization.
- A Lenovo NUC publishing on domain 0 was disconnected for 7 and 15 seconds while idle. The Pi detected both outages in about 4.5 seconds, rejected new starts, and restored 12 topics on reconnection. Already selected topics remained checked on the same robot. A page opened offline also recovered.
- A RealSense D435i capture saved 113 messages on each of five streams (565 total) in two MCAP segments over 7.48 seconds. In a separate 10-second bridge interruption, 796 of 1,598 reference messages arrived. Recording continued in the same bag with one interruption warning. Stopping during disconnection was also tested.
- The source count came from an independent test log. An interruption warning does not count missing messages. Multiple simultaneous robots were simulated. Physical multi-robot and long-range radio trials remain field checks.

## Earlier acceptance · November 2026

The following checks ran on 24–25 November; release packaging on 26 November did not repeat the long load tests.

| Check | Result |
| --- | --- |
| Native delivery | November build `20261125.cloudmode1-7b90257d62ed`; all 15 compiled modules and ROS/dependency checks pass. Matching LAN/LoRa resources were deployed. |
| Sustained 110 MiB/s | Lenovo → Pi, 512 KiB × 220 Hz, 180-second measurement window: **39,600 / 39,600** source messages saved; peak CPU **68.3°C**; seven MCAP files and six continuous split boundaries. |
| Sustained 80 MiB/s | Same path, 160 Hz, 300 seconds: **48,000 / 48,000** saved; peak CPU **67.75°C**; eleven MCAP files and ten continuous boundaries. |
| Storage and integrity | No new USB disconnect/reset, UAS, I/O, ext4 or power errors in those runs. Payload hashes, source sequence/time references and MCAP CRC checks pass; no duplicates or bad payloads. |
| Real sensor recording | D435i RGB, depth, organized coloured point cloud, camera calibration and static transforms: **15.016 s**, **1,126 messages**; 225 per main stream, about 14.99 Hz. Message layouts, CRCs and matched source header timestamps pass. Compressed upload passed full checksum verification; three preview indexes were verified. |
| Cloud workflow | Small real-device compression/upload Stop via LAN and LoRa, multipart resume, full download integrity, isolated idle Automatic and recording priority pass. An active upload worker stops before capture; it can continue afterward. |
| Both UIs and domains | LAN/LoRa selected-topic recording, size/time splitting, details and source-domain changes pass; Pi domain remains 1. Existing pairing and increasing command counters are preserved. |
| Startup | Pi reboot restores SSD and native services. After the persistent-buffer fix, an actual Lenovo reboot automatically reconnects **before SSH sign-in**; receive limit remains 8 MiB, unit enabled/active, no service restart increments, post-boot capture **40 / 40** messages. |
| Connection status | Unique helper node names remove the reproduced false-disconnection case. Real source-bridge interruption still produces a warning; recovery and domain changes pass. |
| Cloud mode fix | Both UIs can return to Manual with unknown/unreachable cloud status, including during capture. Enabling Automatic and new uploads still require cloud reachability; recording priority and Stop remain enforced. |

These are bounded measurements of specific configurations, not an absolute throughput ceiling or indefinite loss-free guarantee. Including warmup/tail, the sustained runs saved 41,361/41,361 and 49,281/49,281 messages. At 110 MiB/s the near-network-capacity risk warning correctly remains even though the independent source comparison found no loss. The earlier operator-laptop-source run lost 84/39,600 messages; the source computer/profile/path/domain also changed, so the newer result does not isolate cooling or one hardware component as the cause.

The RealSense source header timestamps align exactly in that driver configuration; this does not establish independent hardware-clock accuracy or completeness for arbitrary sensors. Invalid scene depth remains invalid in recordings. Real sensor data was retained; owned synthetic test bags were removed after their reference evidence was saved.

The reboot test also observed early clock-skew warnings until the existing NTP service synchronized. The 40-message check ran afterward. No clock policy was changed, and time-sensitive recording during that unsynchronized interval is not validated.

The bridge retains its listener-lifetime duplication fix and v2 image-history handling. Setup persists the DDS receive-buffer ceiling even if the runtime value is already sufficient, preserving higher managed limits. Temporary bandwidth readers must close and acknowledge before capture. Warnings detect reported loss or known pressure/interruption risks; absence of a warning is **not** proof of complete delivery for arbitrary publishers.

Cloud supports verified indexed-Zstandard uploads, individual accounts, downloads, single/four-topic full timelines and seeking, Fast/HD, depth colours and interactive 3D point clouds. Previews are sampled copies. Storage display and administrator Trash/Restore/permanent deletion are available; automatic deletion remains off. Preview preparation may still take time on a first read or slow network. No independent bag backup is promised.

## November release checks

120 public Python tests passed; 10 tests requiring the private backend were skipped. All four JavaScript suites passed. Actual public LoRa first installation and update, encrypted-pairing identity, preserved local counters, embedded-guide/runtime agreement, both bridge archive hashes/architectures and temporary x86_64 bridge installation are checked. The Pi ELF matches the privately archived, deployed build. Public files and expanded archives are checked for private credentials, operational state and excluded backend source. These packaging checks do not run publishers or modify recordings/cloud objects.

## Remaining validation

1. **Robot and field workflow:** fresh Humble/ARM64 installation and representative sensors; operator access over reachable Wi-Fi and NoMachine, including download destinations. The released first-time bridge commands have already passed on Lenovo/Jazzy x86_64; this does not replace Orin/Humble field acceptance.
2. **Real-distance LoRa:** command/status reliability, reconnection and topic/catalog latency at the intended site. A large catalog can be slow at the current air rate. One-second polling is a wait after replies, not a one-second delivery or one-mile range guarantee.
3. **Longer/fault-edge evidence:** arbitrary sensor completeness, startup before clock synchronization, abrupt power/cable failure and independently re-reading the low-space auto-stop bag remain outside the completed checks. No destructive full-disk or power-cut test was run.
