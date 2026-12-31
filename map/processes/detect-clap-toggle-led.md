---
type: process
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
consumes: [../objects/services/camera-clap-detector.md]
produces: [../objects/control/ac-proxy-bridge.md]
description: Detect calibrated double-claps in RTSP camera audio and toggle the room LED strip via Home Assistant webhook
---

# detect-clap-toggle-led

Continuously analyzes 16kHz PCM audio from the room RTSP camera and fires Home Assistant's local webhook on a verified double-clap to toggle the LED strip.

## Input → Movement → Output

Live RTSP audio (`192.168.1.159:554`) enters `camera_clap_detector.py`'s `main()` loop as 10 ms 16-bit PCM frames (`320` bytes/frame). Each frame passes through the 31-tap 2 kHz high-pass FIR filter and `CalibratedClapDetector.process_frame()`; upon a matched double-clap, `trigger_webhook()` POSTs to `http://127.0.0.1:8123/api/webhook/clap_led_toggle`. Home Assistant executes the LED toggle automation against `ac_proxy.py` (`:8880`), while `HealthHandler` (`127.0.0.1:8098`) exposes live stream health.

## Why this shape

Routing through Home Assistant's webhook instead of calling `ac_proxy.py` directly lets Home Assistant own room-level automations/conditions while keeping `camera_clap_detector.py` isolated as a supervised system daemon (`After=docker.service`).

## Steps

1. `/etc/systemd/system/camera-clap-detector.service` starts `camera_clap_detector.py` with `WorkingDirectory=<repo>` and starts the health server on `127.0.0.1:8098` (`camera_clap_detector.py:39-82`, `:201`).
2. `main()` reads 16kHz `s16le` 10ms audio frames (`BUFFER_BYTES = 320`) from `RTSP_URL` via `ffmpeg` (`camera_clap_detector.py:28-36`, `:201`).
3. `CalibratedClapDetector.process_frame()` applies the 31-tap 2 kHz high-pass FIR (`M_TAPS = 31`, `H_HP`) and validates double-clap timing/energy (`camera_clap_detector.py:89-125`).
4. On detection, `trigger_webhook()` POSTs to `http://127.0.0.1:8123/api/webhook/clap_led_toggle` (`camera_clap_detector.py:35`, `:190`), which invokes Home Assistant's LED toggle calling `ac_proxy.py:851-862`.

## If you change this

- **Hits:** [Camera RTSP Audio Clap Detector](../objects/services/camera-clap-detector.md), `/etc/systemd/system/camera-clap-detector.service`, and Home Assistant's `clap_led_toggle` webhook automation.
- **Does not hit:** `firmware_usb/firmware_usb.ino` or `batcave_media_server.py`.

## Surfaces

| Surface | Role |
|---|---|
| `/etc/systemd/system/camera-clap-detector.service` | system supervisor |
| Room RTSP camera (`192.168.1.159:554`) | audio source |
| Home Assistant (`127.0.0.1:8123`) | webhook consumer |

## See

- Objects: [Camera RTSP Audio Clap Detector](../objects/services/camera-clap-detector.md), [AC & Room HTTP-to-Serial Proxy](../objects/control/ac-proxy-bridge.md)
- Source: `camera_clap_detector.py`
