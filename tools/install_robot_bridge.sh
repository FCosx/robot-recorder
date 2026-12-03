#!/usr/bin/env bash
# Download this bootstrap from GitHub, before attempting to reach the Pi.
set -euo pipefail
source_url=${ROBOT_RECORDER_SETUP_SOURCE_URL:-https://raw.githubusercontent.com/FCosx/robot-recorder/setup-v0.16.0}
pi_url=http://192.168.1.182:8080
arguments=()
network_arguments=()
skip_network=0
while (( $# )); do
  case "$1" in
    --pi-url) pi_url=${2:?}; shift 2 ;;
    --interface|--recorder-prefix) network_arguments+=("$1" "${2:?}"); shift 2 ;;
    --dry-run|--check-only) arguments+=("$1"); network_arguments+=("$1"); shift ;;
    --skip-network-setup) skip_network=1; shift ;;
    --help|-h)
      printf '%s\n' 'Robot Recorder first-time bridge setup (normal ROS user).' \
        'Default Pi: http://192.168.1.182:8080. Downloads setup code from GitHub.' \
        'Options: --pi-url URL, --interface IFACE, --recorder-prefix 24,' \
        '  --ros-distro humble|jazzy, --domain N, --dry-run, --check-only,' \
        '  --skip-network-setup, --install-dir PATH, --configure-only.' \
        'Only a secondary Ethernet address may be added. Original IPs, DNS,' \
        'gateway, DHCP method and Wi-Fi settings are preserved.'
      exit 0 ;;
    *) arguments+=("$1"); shift ;;
  esac
done
[[ $EUID -ne 0 ]] || { echo 'Run as your normal ROS user; setup requests sudo when needed.' >&2; exit 1; }
pi_url=$(python3 - "$pi_url" <<'PYCODE'
import ipaddress,sys
from urllib.parse import urlsplit
value=urlsplit(sys.argv[1])
if (value.scheme!='http' or not value.hostname or not value.port or value.username or value.password
    or value.path not in ('','/') or value.query or value.fragment):
    raise SystemExit('Use --pi-url http://PI_WIRED_IP:8080')
ipaddress.IPv4Address(value.hostname)
print(sys.argv[1].rstrip('/'))
PYCODE
)
setup_stage=$(mktemp -d)
cleanup() {
  result=$?
  trap - EXIT
  # Exit 2 means installed with a self-check issue; preserve its connectivity.
  if (( result != 0 && result != 2 )) && [[ -f "$setup_stage/network-result.json" ]]; then
    python3 -B "$setup_stage/robot_network.py" --undo-result "$setup_stage/network-result.json" || \
      echo 'Network rollback needs attention; see the printed root-owned record.' >&2
  fi
  rm -rf -- "$setup_stage"
  exit "$result"
}
trap cleanup EXIT
for name in install_robot_bridge.py robot_environment.py bridge_packages.py robot_network.py; do
  curl -q -fL --retry 2 --connect-timeout 5 --max-time 60 \
    "$source_url/tools/$name" -o "$setup_stage/$name"
done
if (( ! skip_network )); then
  python3 -B "$setup_stage/robot_network.py" --pi-url "$pi_url" \
    --result "$setup_stage/network-result.json" "${network_arguments[@]}"
fi
ROBOT_RECORDER_SETUP_SOURCE_URL="$source_url" python3 -B "$setup_stage/install_robot_bridge.py" \
  --pi-url "$pi_url" "${arguments[@]}"
