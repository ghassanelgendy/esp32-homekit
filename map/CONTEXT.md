# System Map Context — homekit

## How to walk

1. Start at [AGENTS.md](AGENTS.md) for name collisions and shelf links.
2. Open [effects/CONTEXT.md](effects/CONTEXT.md) before any edit to check all active systemd units, Docker containers, Home Assistant links, and LAN hardware devices.
3. Read only the relevant object or process cards, then verify against the cited source file (`path:line`).

## Universes

| Universe | Meaning in `homekit` |
|---|---|
| `live` | `ac_proxy.py`, `firmware_usb/firmware_usb.ino`, `room_pc/esp_room_bridge.py`, `camera_clap_detector.py`, `docker-compose.yml` (`homebridge`, `owntone`, `mosquitto`), `batcave_media_server.py`, `ipod_control_server.py`, `audio_server.py`, `homelab_power_server.py`, `server_monitor.py`. |
| `leftover` | Legacy Wi-Fi sketches (`homekit_full.ino`, `newIp.ino`, `Oct.ino`, `old.ino`, `old_29a268b.ino`, `esp32_firmware/`), `ac_proxy_wifi_backup.py`, macOS `.plist` files, commented-out `frigate`/`ac-proxy` blocks in `docker-compose.yml`, standby inactive units (`airplay-volume`, `esp-serial-monitor`, `esp32-keepalive`, `tv-control`). |
| `ghost` | None currently mapped; check `README.md` against active `systemctl` state if unsure. |

## Maintenance

- Rebuild indexes after adding or editing cards: `python3 -I map/_tools/index.py objects/control objects/services processes`
- Validate links: `python3 -I map/_tools/links.py`
