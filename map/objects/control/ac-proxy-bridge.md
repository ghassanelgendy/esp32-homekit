---
type: object
cluster: control
universe: live
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
entity: ac_proxy.py
description: HTTP port 8880 room controller with local USB serial, LAN Room PC failover, AC calibration, and AC/fan swap
---

# AC & Room HTTP-to-Serial Proxy

Product word "AC Proxy / Room Controller"; `ac_proxy.py` runs on port `8880` under user systemd `ac-proxy.service` and bridges Homebridge/Home Assistant HTTP requests to the ESP32 over local USB serial or the Room PC LAN bridge (`room_pc/esp_room_bridge.py`).

## Why this shape

Direct Wi-Fi on the ESP32 dropped intermittently, so `ac_proxy.py` speaks 115200-baud text over USB serial (`stty -hupcl` + `dtr=False, rts=False` to prevent ESP32 auto-reset on reconnect) and transparently falls back to `ROOM_BRIDGE_URL` (`192.168.1.110:8882`) when no local USB serial port is attached. Persisted state in `ac_proxy_data/` keeps AC target temp, fan level, and AC/fan swap schedules intact across restarts.

## Shape

- HTTP server: `PORT = 8880`, `ProxyHandler` serving `/status`, `/targetHeatingCoolingState`, `/targetTemperature`, `/calibrate`, `/ac_fan_swap/*`, `/lamp/*`, `/led/*`, `/ac/*`, `/sync_ac` (`ac_proxy.py:24`, `:631-950`)
- Serial manager: `LocalSerialManager` resolves `/dev/serial/by-id/usb-Silicon_Labs*` (falling back to `/dev/ttyUSB*`/`/dev/ttyACM*`), disables HUPCL, opens 115200 baud with `dtr=False`/`rts=False` (`ac_proxy.py:156-195`)
- Failover router: `send_to_backend()` tries `local_serial.connect()` -> `execute_serial_for_path()` first; raises if a local USB port is present but fails; otherwise forwards HTTP to `ROOM_BRIDGE_URL` (`http://192.168.1.110:8882`) (`ac_proxy.py:25`, `:273-320`)
- Automation & state: `ac_proxy_data/{ac_last_temp.txt,ac_last_fan_level.txt,ac_swap_state.json}`, `ac_fan_swap_loop()`, `run_state_transition()`, `run_hard_calibration()` (`ac_proxy.py:26-34`, `:476-630`)
- Room PC peer: `room_pc/esp_room_bridge.py` (`PORT = 8882`, `SerialManager`, `RoomBridgeHandler`) (`room_pc/esp_room_bridge.py:26-119`)

Citations: `ac_proxy.py:24-34`, `ac_proxy.py:156-195`, `ac_proxy.py:273-320`, `ac_proxy.py:476-630`, `ac_proxy.py:631-950`, `room_pc/esp_room_bridge.py:26-119`

## Connected to

- **owns:** `ac_proxy_data/*`, `logs/LOGSMAIN.log`, `logs/ac_proxy.log`, `room_pc/esp_room_bridge.py`
- **owned-by:** None (central HTTP room control hub)
- **joins:** [ESP32 USB-Serial Firmware](esp32-usb-firmware.md) (serial protocol), [Room Quran Media & Homelab Stack](../services/room-media-and-homelab.md) (Homebridge HTTP accessories call `:8880`), [Camera RTSP Audio Clap Detector](../services/camera-clap-detector.md) (Home Assistant webhook toggles LED via `:8880`)
- **looks-like-but-is-not:** `ac_proxy_wifi_backup.py` (leftover Wi-Fi era backup) and the commented-out `ac-proxy` Docker block in `docker-compose.yml:87-99` (live `ac_proxy.py` runs via host systemd `ac-proxy.service`).

## If you change this

- **Hits:** [control-room-device](../../processes/control-room-device.md), `homebridge_config/config.json` accessory URLs, `room_pc/esp_room_bridge.py` (keep serial/HTTP contract aligned), and `firmware_usb/firmware_usb.ino:402` (`handleSerialCommand`).
- **Does not hit:** `batcave_media_server.py`, `homelab_power_server.py`, or `mosquitto`.

## Surfaces

| Surface | Role |
|---|---|
| User systemd `ac-proxy.service` (`:8880`) | runs `ac_proxy.py` on batcave |
| Homebridge & Home Assistant | send HTTP GET commands to `:8880` |
| ESP32 USB serial / Room PC (`:8882`) | receives line-oriented serial commands |

## See

- Source: `ac_proxy.py`
- Source: `room_pc/esp_room_bridge.py`
