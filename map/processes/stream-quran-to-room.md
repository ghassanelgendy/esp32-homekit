---
type: process
status: verified
verified_at: 2026-12-31
commit: e8f0d5d
consumes: [../objects/services/room-media-and-homelab.md]
produces: [../objects/services/room-media-and-homelab.md]
description: Index Batcave Quran folders on port 5010 and auto-merge them into the iPhone 4S room player with offline local fallback
---

# stream-quran-to-room

Serves Batcave's indexed Quran audio library over HTTP (`:5010`) so the iPhone 4S room player auto-merges remote Quran tracks when Batcave is online and continues playing local Quran uninterrupted when Batcave is off.

## Input → Movement → Output

Quran audio files configured in `MEDIA_SOURCES` on Batcave are scanned every 15 minutes by `batcave_media_server.py` (`scan_media()`) and exposed via `/catalog.tsv` and `/stream/<id>` on `192.168.1.100:5010`. On the iPhone 4S (`192.168.1.106`, iOS 6.1.3), `ipod_control_server.py`'s `batcave_watcher_loop()` probes `:5010` every 15 seconds and calls `_merge_batcave_into_active_queue()` when reachable. The room speaker plays Quran continuously (never music), seamlessly falling back to `local_quran_items()` if Batcave shuts down.

## Why this shape

The iPhone 4S on iOS 6.1.3 stays plugged in permanently and must keep playing Quran even when Batcave is turned off. Pushing a lightweight TSV catalog + HTTP range stream from Batcave `:5010` avoids AirPlay drop-outs and lets `ipod_control_server.py` detect playback stalls from `currentTime` (since iOS 6 `AVPlayer.isPlaybackBufferEmpty` always reports `YES`).

## Steps

1. User unit `batcave-media.service` launches `batcave_media_server.py` on `192.168.1.100:5010`; `scan_media()` and `_periodic_scanner()` index `MEDIA_SOURCES` every `900`s using `.batcave_media_cache.json` (`batcave_media_server.py:23-55`, `:191`, `:274`).
2. `MediaHandler` serves `/health`, `/rescan`, `/catalog.tsv?category=...`, and `/stream/<id>` (`batcave_media_server.py:288-345`).
3. On the iPhone 4S (`192.168.1.106`), `ipod_control_server.py`'s `batcave_watcher_loop()` probes `_batcave_is_reachable()` every `15.0`s (`ipod_control_server.py:25-27`, `:250`, `:377`).
4. When Batcave returns online, `_batcave_fetch_catalog()` and `_merge_batcave_into_active_queue()` merge Batcave Quran tracks with local Telegram/Quran items (`local_quran_items()`) without interrupting playback (`ipod_control_server.py:254`, `:324`, `:603`).

## If you change this

- **Hits:** [Room Quran Media & Homelab Stack](../objects/services/room-media-and-homelab.md), `batcave-media.service`, and deployed `ipod_control_server.py` on iPhone 4S (`192.168.1.106`, log `/var/mobile/ipod_control_server.log`).
- **Does not hit:** `ac_proxy.py`, `firmware_usb/firmware_usb.ino`, or `camera_clap_detector.py`.

## Surfaces

| Surface | Role |
|---|---|
| `batcave-media.service` (`batcave_media_server.py` `:5010`) | indexes and streams Batcave Quran folders |
| iPhone 4S (`192.168.1.106`, `ipod_control_server.py`) | plays local + Batcave Quran audio |
| Homebridge `Quran Player` HTTP switch | toggles room playback |

## See

- Objects: [Room Quran Media & Homelab Stack](../objects/services/room-media-and-homelab.md)
- Source: `batcave_media_server.py`
- Source: `ipod_control_server.py`
