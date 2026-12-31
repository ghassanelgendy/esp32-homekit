# Change Impact Index — homekit

Before editing, find what you are touching below and open the listed cards. Verified `2026-12-31` (`e8f0d5d`).

## Internal impact index

| If you are changing... | Open these cards first |
|---|---|
| `ac_proxy.py`, `ac_proxy_data/`, or `room_pc/esp_room_bridge.py` | [AC & Room HTTP-to-Serial Proxy](../objects/control/ac-proxy-bridge.md), [control-room-device](../processes/control-room-device.md) |
| `firmware_usb/firmware_usb.ino` or `flash_esp32_usb.sh` | [ESP32 USB-Serial Firmware](../objects/control/esp32-usb-firmware.md), [control-room-device](../processes/control-room-device.md) |
| `camera_clap_detector.py` or `camera-clap-detector.service` | [Camera RTSP Audio Clap Detector](../objects/services/camera-clap-detector.md), [detect-clap-toggle-led](../processes/detect-clap-toggle-led.md) |
| `docker-compose.yml`, `homebridge_config/config.json`, `mosquitto/` | [Room Quran Media & Homelab Stack](../objects/services/room-media-and-homelab.md), [control-room-device](../processes/control-room-device.md) |
| `batcave_media_server.py` or `ipod_control_server.py` | [Room Quran Media & Homelab Stack](../objects/services/room-media-and-homelab.md), [stream-quran-to-room](../processes/stream-quran-to-room.md) |
| `homelab_power_server.py` or `server_monitor.py` | [Room Quran Media & Homelab Stack](../objects/services/room-media-and-homelab.md) |

## External Consumers (Walk Backwards)

Nothing inside the repo warns you when these break — check them before moving files, changing ports, or editing serial/HTTP contracts:

| External consumer | What it points to | Notes |
|---|---|---|
| System systemd `/etc/systemd/system/camera-clap-detector.service` (**active**) | `WorkingDirectory=<repo>`, `ExecStart=/usr/bin/python3 -u <repo>/camera_clap_detector.py` | Runs as `ghesso`, `After=docker.service`; posts to Home Assistant `:8123/api/webhook/clap_led_toggle` and exposes health on `127.0.0.1:8098`. |
| User systemd `~/.config/systemd/user/ac-proxy.service` (**active**) | `ExecStart=/usr/bin/python3 -u <repo>/ac_proxy.py` (`ESP32_IP=192.168.1.112`, logs -> `logs/ac_proxy.log`) | Live `:8880` room hub; moving `ac_proxy.py` or changing `:8880` breaks all HomeKit/HA room controls. |
| User systemd `~/.config/systemd/user/batcave-media.service` (**active**) | `ExecStart=/usr/bin/python3 -u <repo>/batcave_media_server.py` (`BATCAVE_IP=192.168.1.100`, `BATCAVE_MEDIA_PORT=5010`) | Polled every 15s by iPhone 4S (`192.168.1.106`) `ipod_control_server.py`. |
| User systemd `~/.config/systemd/user/audio-server.service` (**active**) | `ExecStart=/usr/bin/python3 <repo>/audio_server.py` (port `5000`) | Active host audio control API. |
| User systemd `~/.config/systemd/user/homelab-power.service` (**active**) | `ExecStart=/usr/bin/python3 <repo>/homelab_power_server.py` (port `5005`) | Called by Homebridge power/restart switches for Homelab, Windows PC, and Ubuntu Laptop. |
| User systemd `~/.config/systemd/user/server-monitor.service` (**active**) | `ExecStart=/usr/bin/python3 <repo>/server_monitor.py` | Writes `<homeassistant_config>/server_tracker.json` and `www/server_tracker.json` consumed by `homeassistant`. |
| Standby user systemd units (**inactive**) | `airplay-volume.service`, `esp-serial-monitor.service`, `esp32-keepalive.service`, `tv-control.service` | Reference root scripts (`airplay_volume_manager.py`, `esp_serial_service.py`, `esp32_keepalive.py`, `tv_control_server.py`); do not delete without checking units. |
| Docker stack (`docker-compose.yml`, **Up**) | `homebridge` (host net, `./homebridge_config`), `owntone` (`:3689`, mounts `<owntone_config>/*`, `/mnt/sdc1/Music`, `/mnt/sda5/Quran`), `mosquitto` (`:1883`) | Sibling container `homeassistant` (**Up**) consumes `server_tracker.json`, MQTT `:1883`, `ac_proxy` `:8880`, and receives clap webhooks on `:8123`. |
| External LAN hardware | ESP32 on USB `/dev/serial/by-id/*`, Room PC bridge (`192.168.1.110:8882`), iPhone 4S player (`192.168.1.106`, `/var/mobile/ipod_control_server.log`), RTSP camera (`192.168.1.159:554`) | Do not install Arduino toolchain locally; verify firmware serial changes against `ac_proxy.py` and `room_pc/esp_room_bridge.py`. |
