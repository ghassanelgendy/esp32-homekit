---
type: object
cluster: control
universe: live
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
entity: firmware_usb/firmware_usb.ino
description: ESP32 USB-serial firmware driving 4 active-LOW relays, dual NEC IR queues, NVS state, and power-cut LED boot guard
---

# ESP32 USB-Serial Firmware

Product word "ESP32 Firmware"; live sketch is `firmware_usb/firmware_usb.ino` (flashed via `flash_esp32_usb.sh`; do NOT install Arduino toolchain on batcave — review against serial consumers instead).

## Why this shape

Moving all networking off the ESP32 onto USB serial eliminated Wi-Fi disconnects and gave ~5 ms relay latency. A 48-slot non-blocking IR queue (`irEnqueue`), NVS persistence (`Preferences prefs`), and staged `LED_BOOT_OFF_DELAYS_MS` (`1.5s`, `3.5s`, `6.0s`) survive power outages without leaving the LED strip stuck on after power returns.

## Shape

- Pinout: AC IR `GPIO 27` (`kIrAcPin`), LED IR `GPIO 23` (`kIrLedPin`), status LED `GPIO 2`; 4 active-LOW relays (`LOW = ON`): `main=25`, `fairy=26`, `fan=33`, `backlight=32` (`firmware_usb/firmware_usb.ino:16-38`)
- NEC IR code tables: AC codes (`0x80FF*`, `AC_MIN_TEMP = 16.0`, `AC_MAX_TEMP = 34.0`) and 24-key LED strip codes (`0xF7*`), plus `LED_BOOT_OFF_DELAYS_MS = {1500, 3500, 6000}` (`firmware_usb/firmware_usb.ino:41-122`)
- Non-blocking IR queue: `IR_QUEUE_SIZE = 48`, `irEnqueue()` with per-target gaps (`IR_GAP_SINGLE = 100`, `IR_GAP_AC_STEP = 250`, `IR_GAP_LED_STEP = 150`, `IR_GAP_LED_POWER_ON = 300`) (`firmware_usb/firmware_usb.ino:190-241`)
- NVS state & relay control: `saveAcState()`, `loadAcState()`, `saveLampState()`, `loadLampState()`, `setLamp()` (`firmware_usb/firmware_usb.ino:140-181`, `:283`)
- Serial protocol parser: `handleSerialCommand(char* cmd)` handles `PING` -> `PONG`, `STATUS`, `LAMPS`, `LED`, `SET ...` called from `setup()` / `loop()` (`firmware_usb/firmware_usb.ino:402-425`, `:754-838`)

Citations: `firmware_usb/firmware_usb.ino:16-122`, `firmware_usb/firmware_usb.ino:140-283`, `firmware_usb/firmware_usb.ino:402-425`, `firmware_usb/firmware_usb.ino:754-838`

## Connected to

- **owns:** `firmware_usb/firmware_usb.ino`, prebuilt binaries in `firmware_usb/build/` and `room_pc/bin/`
- **owned-by:** None (hardware endpoint)
- **joins:** [AC & Room HTTP-to-Serial Proxy](ac-proxy-bridge.md) (`execute_serial_for_path` sends commands parsed by `handleSerialCommand`)
- **looks-like-but-is-not:** `homekit_full.ino`, `newIp.ino`, `Oct.ino`, `old.ino`, `old_29a268b.ino`, `esp32_firmware/esp32_firmware.ino` — those are `leftover` Wi-Fi sketches, not the live USB-serial firmware.

## If you change this

- **Hits:** [control-room-device](../../processes/control-room-device.md), `ac_proxy.py:299` (`execute_serial_for_path`), and `room_pc/esp_room_bridge.py` if any serial command syntax or JSON response shape changes.
- **Does not hit:** `camera_clap_detector.py`, `batcave_media_server.py`, or `homelab_power_server.py`.

## Surfaces

| Surface | Role |
|---|---|
| `ac_proxy.py` (`LocalSerialManager`) / `room_pc/esp_room_bridge.py` | sends 115200-baud text commands over USB serial |
| Physical room relays & AC/LED IR emitters | actuated directly by GPIO pins |
| `flash_esp32_usb.sh` / `room_pc/flash_esp32.sh` | stops `ac-proxy`, flashes firmware, restarts service |

## See

- Source: `firmware_usb/firmware_usb.ino`
- Source: `flash_esp32_usb.sh`
