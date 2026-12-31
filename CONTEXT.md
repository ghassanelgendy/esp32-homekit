# homekit — Workspace Context

One job: route agents working on `<repo>` to the right service/firmware subsystem and into the verified system map.

## Layout

| Area | Role | Universe |
|---|---|---|
| `ac_proxy.py`, `ac_proxy_data/`, `room_pc/` | HTTP `:8880` room hub with local USB serial + LAN Room PC (`:8882`) failover and AC/fan swap | live |
| `firmware_usb/firmware_usb.ino`, `flash_esp32_usb.sh` | Active ESP32 USB-serial firmware (4 relays, AC/LED NEC IR queue, NVS state, boot-off guard) | live |
| `camera_clap_detector.py`, `camera-clap-detector.service` | RTSP 16kHz audio double-clap detector triggering Home Assistant LED webhook + `:8098` health | live |
| `docker-compose.yml`, `homebridge_config/`, `mosquitto/` | Active Docker stack: `homebridge`, `owntone` (`:3689`), `mosquitto` (`:1883`) | live |
| `batcave_media_server.py`, `ipod_control_server.py`, `audio_server.py` | Batcave Quran HTTP catalog/streamer (`:5010`), iPhone 4S player daemon (`192.168.1.106`), audio API (`:5000`) | live |
| `homelab_power_server.py`, `server_monitor.py`, `linux_laptop_agent.py` | Homelab/PC/laptop power API (`:5005`) and Home Assistant uptime tracker (`server_tracker.json`) | live |
| `homekit_full.ino`, `newIp.ino`, `Oct.ino`, `old*.ino`, `ac_proxy_wifi_backup.py`, `frigate/` | Legacy Wi-Fi ESP32 sketches and commented-out Frigate stack | leftover |
| `map/` | Verified ICM System Map of nouns, processes, and blast radius | live (catalog) |

## Next hop

- Open [map/AGENTS.md](map/AGENTS.md) to walk nouns and processes.
- Open [map/effects/CONTEXT.md](map/effects/CONTEXT.md) before modifying any Python daemon, `docker-compose.yml`, or serial protocol command.
