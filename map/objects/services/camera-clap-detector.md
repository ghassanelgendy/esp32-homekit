---
type: object
cluster: services
universe: live
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
entity: camera_clap_detector.py
description: System-level RTSP 16kHz audio double-clap detector triggering Home Assistant LED toggle webhook
---

# Camera RTSP Audio Clap Detector

Product word "Clap Switch / Clap Detector"; runs as system systemd service `/etc/systemd/system/camera-clap-detector.service` executing `camera_clap_detector.py` (with `WorkingDirectory=<repo>`).

## Why this shape

Reusing the room camera's continuous RTSP audio sub-stream (`subtype=1`, 16kHz 16-bit PCM) avoids dedicated microphone hardware while a 31-tap 2 kHz high-pass FIR filter and `CalibratedClapDetector` reject door slams, speech, and coin taps before firing Home Assistant's local webhook.

## Shape

- Audio framing: `SAMPLE_RATE = 16000`, `FRAME_MS = 10`, `FRAME_SIZE = 160`, `BYTES_PER_SAMPLE = 2` (`BUFFER_BYTES = 320`) (`camera_clap_detector.py:28-32`)
- DSP filter & detector: 31-tap 2 kHz high-pass FIR (`M_TAPS = 31`, `FC = 2000.0 / SAMPLE_RATE`, `H_HP = -_h_lp`) feeding `CalibratedClapDetector.process_frame()` (`camera_clap_detector.py:89-125`)
- Output trigger: `WEBHOOK_URL = "http://127.0.0.1:8123/api/webhook/clap_led_toggle"` fired by `trigger_webhook()` (`camera_clap_detector.py:35`, `:190`)
- Health endpoint: `HealthHandler` on `127.0.0.1:8098` (`CLAP_HEALTH_PORT`, `start_health_server()`, `update_health()`) (`camera_clap_detector.py:39-82`)
- System unit: `/etc/systemd/system/camera-clap-detector.service` (`After=docker.service`, `User=ghesso`, `Restart=always`, `RestartSec=5`)

Citations: `camera_clap_detector.py:28-98`, `camera_clap_detector.py:125`, `camera_clap_detector.py:190-281`

## Connected to

- **owns:** `camera_clap_detector.py`, `camera-clap-detector.service`
- **owned-by:** None (autonomous input daemon)
- **joins:** [AC & Room HTTP-to-Serial Proxy](../control/ac-proxy-bridge.md) (indirectly via Home Assistant webhook `clap_led_toggle` -> `:8880/led/*`), [Room Quran Media & Homelab Stack](room-media-and-homelab.md) (depends on `docker.service` / Home Assistant on `:8123`)
- **looks-like-but-is-not:** `ac_clap_detector.c` and `com.ghesso.ac-clap-detector.plist` — those are `leftover` macOS/C prototypes.

## If you change this

- **Hits:** [detect-clap-toggle-led](../../processes/detect-clap-toggle-led.md), `/etc/systemd/system/camera-clap-detector.service`, Home Assistant automation listening on `clap_led_toggle`, and anything polling `127.0.0.1:8098`.
- **Does not hit:** `firmware_usb/firmware_usb.ino`, `homebridge`, or `batcave_media_server.py`.

## Surfaces

| Surface | Role |
|---|---|
| System unit `/etc/systemd/system/camera-clap-detector.service` | supervises `camera_clap_detector.py` |
| Room RTSP camera (`192.168.1.159:554`) | audio stream input (via `ffmpeg`) |
| Home Assistant (`127.0.0.1:8123/api/webhook/clap_led_toggle`) | receives double-clap POST trigger |

## See

- Source: `camera_clap_detector.py`
- Source: `camera-clap-detector.service`
