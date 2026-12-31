---
type: object
cluster: services
universe: live
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
entity: docker-compose.yml
description: Homebridge/OwnTone/Mosquitto Docker stack, Batcave+iPhone 4S Quran player, homelab power API, and uptime monitor
---

# Room Quran Media & Homelab Stack

Product words "Homebridge / OwnTone / Room Quran Player / Homelab Power"; combines `docker-compose.yml` (`homebridge`, `owntone`, `mosquitto`) with active host user daemons `batcave_media_server.py` (`:5010`), `audio_server.py` (`:5000`), `homelab_power_server.py` (`:5005`), `server_monitor.py`, and the iPhone 4S companion `ipod_control_server.py`.

## Why this shape

Separating media streaming (`batcave_media_server.py` `:5010` + `owntone` `:3689`), Apple Home bridging (`homebridge` + `homebridge_config/config.json`), MQTT (`mosquitto` `:1883`), and host power/uptime (`homelab_power_server.py` `:5005`, `server_monitor.py`) keeps each room capability restartable on its own and lets the iPhone 4S room player keep playing local Quran offline when batcave powers down.

## Shape

- Docker stack (`docker-compose.yml` in `<repo>`):
  - `homebridge` (host net, `./homebridge_config:/homebridge`; 23 accessories in `homebridge_config/config.json` targeting `:8880`, `:5005`, Quran Player, TV) (`docker-compose.yml:2-15`)
  - `owntone` (`Dockerfile.owntone`, host net, `:3689`, mounts `<owntone_config>/*`, `/mnt/sdc1/Music`, `/mnt/sda5/Quran`, `/dev/snd`) (`docker-compose.yml:17-43`)
  - `mosquitto` (`:1883`, `./mosquitto/{config,data,log}`) (`docker-compose.yml:45-54`)
- Quran media pair:
  - `batcave_media_server.py` (`192.168.1.100:5010`, `batcave-media.service`): 15m scanner (`RESCAN_INTERVAL_SEC = 900`), `.batcave_media_cache.json`, `/health`, `/rescan`, `/catalog.tsv`, `/stream/<id>` (`batcave_media_server.py:23-55`, `:191`, `:288-345`)
  - `ipod_control_server.py` (deployed on iPhone 4S `192.168.1.106`, iOS 6.1.3): probes Batcave `:5010` every 15s (`BATCAVE_PROBE_INTERVAL`), merges Batcave Quran into active queue (`_merge_batcave_into_active_queue`), falls back to `local_quran_items()` (`ipod_control_server.py:25-28`, `:324-377`, `:603`)
- Homelab power & uptime:
  - `homelab_power_server.py` (`PORT = 5005`, `homelab-power.service`): WOL, MQTT (`send_mqtt_command`), reboot/poweroff, Windows/laptop remote power (`homelab_power_server.py:16-79`)
  - `server_monitor.py` (`server-monitor.service`): writes uptime & internet status to `<homeassistant_config>/server_tracker.json` and `www/server_tracker.json` (`server_monitor.py:16-19`, `:92`)

Citations: `docker-compose.yml:1-54`, `batcave_media_server.py:23-55`, `batcave_media_server.py:288-345`, `ipod_control_server.py:25-28`, `ipod_control_server.py:324-377`, `homelab_power_server.py:16-79`, `server_monitor.py:16-92`

## Connected to

- **owns:** `docker-compose.yml`, `homebridge_config/config.json`, `mosquitto/`, `batcave_media_server.py`, `ipod_control_server.py`, `homelab_power_server.py`, `server_monitor.py`, `audio_server.py`
- **owned-by:** None (host service & container layer)
- **joins:** [AC & Room HTTP-to-Serial Proxy](../control/ac-proxy-bridge.md) (Homebridge calls `:8880`), [Camera RTSP Audio Clap Detector](camera-clap-detector.md) (Home Assistant shares host with `server_tracker.json`)
- **looks-like-but-is-not:** Commented-out `frigate` and `ac-proxy` services in `docker-compose.yml:56-99` (`leftover`, not running in Docker).

## If you change this

- **Hits:** [stream-quran-to-room](../../processes/stream-quran-to-room.md), HomeKit accessories in Apple Home (`homebridge_config/config.json`), iPhone 4S room player (`192.168.1.106` must stay Quran-only), and Home Assistant dashboard (`homeassistant_config/server_tracker.json`).
- **Does not hit:** `firmware_usb/firmware_usb.ino` or `camera_clap_detector.py` DSP logic.

## Surfaces

| Surface | Role |
|---|---|
| Docker compose (`homebridge`, `owntone`, `mosquitto`) | HomeKit bridge, AirPlay/OwnTone, MQTT broker |
| User systemd (`batcave-media`, `audio-server`, `homelab-power`, `server-monitor`) | active host daemons |
| iPhone 4S (`192.168.1.106`) | pulls Quran catalog/streams from `:5010` |

## See

- Source: `docker-compose.yml`
- Source: `batcave_media_server.py`
- Source: `ipod_control_server.py`
- Source: `homelab_power_server.py`
- Source: `server_monitor.py`
