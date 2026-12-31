---
type: process
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
consumes: [../objects/services/room-media-and-homelab.md, ../objects/control/ac-proxy-bridge.md]
produces: [../objects/control/esp32-usb-firmware.md, ../objects/control/ac-proxy-bridge.md]
description: Route a HomeKit/Home Assistant HTTP room command through ac_proxy to ESP32 USB serial or LAN Room PC failover
---

# control-room-device

Translates an Apple Home, Home Assistant, or curl HTTP command on port `8880` into an ESP32 USB-serial command (or Room PC LAN failover request) that switches a relay or queues NEC IR pulses.

## Input → Movement → Output

An HTTP GET request (e.g. `/lamp/main/on`, `/targetTemperature?value=24`, `/led/on`, `/ac_fan_swap/on`) arrives at `ProxyHandler` in `ac_proxy.py` (`:8880`). `send_to_backend()` sends a line command over local USB serial (`115200` baud) via `LocalSerialManager` or fails over over LAN to `ROOM_BRIDGE_URL` (`192.168.1.110:8882`), where `firmware_usb.ino`'s `handleSerialCommand()` flips the active-LOW relay GPIO or enqueues NEC IR frames via `irEnqueue()`. Updated state is persisted in ESP32 NVS (`prefs`) and `ac_proxy_data/`, and returned as HTTP JSON/text.

## Why this shape

Separating HTTP state management (`ac_proxy.py`) from low-level hardware timing (`firmware_usb.ino`) keeps IR pulse spacing deterministic inside the ESP32's 48-slot non-blocking queue while allowing batcave or the Room PC to own the USB cable without changing any Homebridge accessory URL.

## Steps

1. Homebridge (`homebridge_config/config.json`) or Home Assistant sends HTTP GET to `ac_proxy.py:631` (`ProxyHandler`, port `8880`).
2. For AC state transitions or calibration, `ac_proxy.py` runs `run_state_transition()` / `run_hard_calibration()` (`ac_proxy.py:580-630`) or `ac_fan_swap_loop()` (`:476`) and persists state to `ac_proxy_data/` (`:32-34`, `:69-135`).
3. `send_to_backend(path)` (`ac_proxy.py:273`) checks `local_serial.connect()` (`:173`) and translates the URL via `execute_serial_for_path()` (`:299`); if no local USB port exists, it forwards HTTP to `ROOM_BRIDGE_URL` (`room_pc/esp_room_bridge.py:26`, `:119`).
4. `firmware_usb.ino` receives the serial line in `handleSerialCommand()` (`firmware_usb/firmware_usb.ino:402`), updates relay pins via `setLamp()` + `saveLampState()` (`:173`, `:283`), or enqueues AC/LED NEC IR frames via `irEnqueue()` (`:241`) and cancels `LED_BOOT_OFF` retries (`:664`).

## If you change this

- **Hits:** [AC & Room HTTP-to-Serial Proxy](../objects/control/ac-proxy-bridge.md), [ESP32 USB-Serial Firmware](../objects/control/esp32-usb-firmware.md), `room_pc/esp_room_bridge.py`, and `homebridge_config/config.json`.
- **Does not hit:** `batcave_media_server.py`, `camera_clap_detector.py`, or `server_monitor.py`.

## Surfaces

| Surface | Role |
|---|---|
| `homebridge` / Home Assistant | HTTP clients |
| `ac-proxy.service` (`ac_proxy.py` `:8880`) | HTTP router, state store, USB/LAN failover |
| ESP32 (`firmware_usb.ino`) | relay & NEC IR actuator |

## See

- Objects: [AC & Room HTTP-to-Serial Proxy](../objects/control/ac-proxy-bridge.md), [ESP32 USB-Serial Firmware](../objects/control/esp32-usb-firmware.md)
- Source: `ac_proxy.py`
- Source: `firmware_usb/firmware_usb.ino`
