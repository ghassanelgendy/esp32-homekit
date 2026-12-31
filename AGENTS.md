# homekit

Local-first smart-room hardware controller, Homebridge/OwnTone/Mosquitto Docker stack, RTSP clap detector, iPhone 4S Quran player, and homelab power/uptime services running on batcave.

## Where to go

| Task | Open |
|---|---|
| Workspace overview & live runtimes | [CONTEXT.md](CONTEXT.md) |
| Navigate nouns, processes & name collisions | [map/AGENTS.md](map/AGENTS.md) |
| Before editing anything (blast radius + external consumers) | [map/effects/CONTEXT.md](map/effects/CONTEXT.md) |
| Hardware wiring, box fabrication & quickstart | [README.md](README.md) |
| Visual architecture & control-flow diagrams | `docs/system-architecture.html`, `docs/control-flow.html` |

## Hard rules

- **Do NOT install the Arduino toolchain locally.** Review `firmware_usb/firmware_usb.ino` against live serial consumers (`ac_proxy.py`, `room_pc/esp_room_bridge.py`).
- Never commit `secrets.h`, `homebridge_config/config.json`, or RTSP credentials; never paste credentials into docs.
- Multiple live systemd services (including system unit `/etc/systemd/system/camera-clap-detector.service` and 5 active user units) plus Docker compose run directly out of `<repo>` — check [map/effects/CONTEXT.md](map/effects/CONTEXT.md) before moving or renaming any script.
- iPhone 4S room player (`ipod_control_server.py` + `batcave_media_server.py` `:5010`) must play **Quran only** (never music) and stay resilient when batcave is offline.
