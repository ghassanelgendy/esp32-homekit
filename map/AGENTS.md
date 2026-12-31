# homekit — System Map

Walkable catalog of `homekit` nouns, processes, and change impact. Verified `2026-12-31` against `main` (`e8f0d5d`).

## Name collisions (product word vs. code)

| Product / operator word | Code / file reality |
|---|---|
| Room Controller / AC Proxy | `ac_proxy.py` (port `8880`, user systemd `ac-proxy.service`) |
| Room PC Bridge / LAN Failover | `room_pc/esp_room_bridge.py` (`192.168.1.110:8882`, `ROOM_BRIDGE_URL`) |
| ESP32 Firmware (live) | `firmware_usb/firmware_usb.ino` (USB serial 115200 baud; NOT `homekit_full.ino`/`newIp.ino`) |
| Clap Switch | `camera_clap_detector.py` (system unit `/etc/systemd/system/camera-clap-detector.service`) |
| Room Quran Player | `batcave_media_server.py` (`:5010` on batcave) + `ipod_control_server.py` (on iPhone 4S `192.168.1.106`) |
| Homelab Power / Uptime | `homelab_power_server.py` (`:5005`) + `server_monitor.py` (writes `homeassistant_config/server_tracker.json`) |

## Shelves

| Shelf | Open |
|---|---|
| How to walk & universes | [CONTEXT.md](CONTEXT.md) |
| Closed card schema | [_meta/schema.md](_meta/schema.md) |
| Objects (all clusters) | [objects/CONTEXT.md](objects/CONTEXT.md) |
| Objects — control | [objects/control/_index.md](objects/control/_index.md) |
| Objects — services | [objects/services/_index.md](objects/services/_index.md) |
| Processes (verbs) | [processes/_index.md](processes/_index.md) |
| Change impact & external consumers | [effects/CONTEXT.md](effects/CONTEXT.md) |
