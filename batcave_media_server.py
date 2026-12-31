#!/usr/bin/env python3
"""
batcave_media_server.py - Unified HTTP media catalog & byte-range streaming server
for Batcave's Quran & Music libraries, consumed by the iPhone 4S (ipod_control_server.py).

Merges all Batcave audio folders into one catalog with HTTP Range (206) streaming
so iOS AVPlayer can play tracks directly when Batcave is online, while the iPhone 4S
falls back seamlessly to its own local storage whenever Batcave is turned off.
"""

import hashlib
import json
import mimetypes
import os
import random
import re
import struct
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST_IP = os.environ.get("BATCAVE_IP", "192.168.1.100")
PORT = int(os.environ.get("BATCAVE_MEDIA_PORT", "5010"))
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".batcave_media_cache.json")
RESCAN_INTERVAL_SEC = 900  # 15 minutes

AUDIO_EXTS = (".mp3", ".m4a", ".aac", ".wav")

# All Batcave Quran sources merged in one place (no Music/songs)
MEDIA_SOURCES = [
    {"path": "/mnt/sda5/Quran", "category": "quran", "default_artist": "Quran"},
]

FOLDER_ARTIST_MAP = {
    "Abdulbasit Abdulsamad - Murattal (Egyptian Radio)": "الشيخ عبد الباسط عبد الصمد",
    "Abdulbasit Abdulsamad - Mujawwad": "الشيخ عبد الباسط عبد الصمد",
    "عبدالباسط عبدالصمد مرتل": "الشيخ عبد الباسط عبد الصمد",
    "Muhammad Siddiq Al-Minshawi - Murattal (Egyptian Radio)": "الشيخ محمد صديق المنشاوي",
    "المنشاوي مرتل جديد": "الشيخ محمد صديق المنشاوي",
    "المنشاوي مرتل كامل": "الشيخ محمد صديق المنشاوي",
    "المنشاوي مصحف الاذاعه كامل": "الشيخ محمد صديق المنشاوي",
    "Maher Al-Muaiqly": "ماهر المعيقلي",
    "أبو العينين شعيشع": "أبو العينين شعيشع",
    "بدر التركي": "بدر التركي",
    "محمد رفعت طلعت": "محمد رفعت",
    "محمود علي البنا مرتل": "محمود علي البنا",
    "مصطفى اسماعيل مرتل": "مصطفى إسماعيل",
}

catalog_lock = threading.RLock()
tracks_by_id = {}      # tid -> track dict (with 'path')
catalog_all = []       # list of public track dicts
catalog_quran = []
catalog_music = []
last_scan_ts = 0.0


def _parse_id3_from_head(head):
    """Lightweight pure-Python ID3v2 title & artist parser from already-read head bytes."""
    title = ""
    artist = ""
    try:
        if len(head) >= 10 and head[:3] == b"ID3":
            ver_major = head[3]
            tag_size = (
                ((head[6] & 0x7F) << 21)
                | ((head[7] & 0x7F) << 14)
                | ((head[8] & 0x7F) << 7)
                | (head[9] & 0x7F)
            )
            data = head[10 : 10 + min(tag_size, len(head) - 10)]
            pos = 0
            if ver_major in (3, 4):
                while pos + 10 <= len(data):
                    fid = data[pos : pos + 4]
                    if fid[0] == 0:
                        break
                    if ver_major == 4:
                        fsize = (
                            ((data[pos + 4] & 0x7F) << 21)
                            | ((data[pos + 5] & 0x7F) << 14)
                            | ((data[pos + 6] & 0x7F) << 7)
                            | (data[pos + 7] & 0x7F)
                        )
                    else:
                        fsize = struct.unpack(">I", data[pos + 4 : pos + 8])[0]
                    pos += 10
                    if fsize <= 0 or pos + fsize > len(data):
                        break
                    if fid in (b"TIT2", b"TPE1"):
                        raw = data[pos : pos + fsize]
                        val = _decode_id3_text(raw)
                        if fid == b"TIT2" and val and not title:
                            title = val
                        elif fid == b"TPE1" and val and not artist:
                            artist = val
                        if title and artist:
                            break
                    pos += fsize
    except Exception:
        pass
    return title, artist


def _decode_id3_text(raw):
    if not raw:
        return ""
    enc = raw[0]
    body = raw[1:]
    try:
        if enc == 0:
            text = body.decode("latin1", "ignore")
        elif enc == 1:
            text = body.decode("utf-16", "ignore")
        elif enc == 2:
            text = body.decode("utf-16-be", "ignore")
        elif enc == 3:
            text = body.decode("utf-8", "ignore")
        else:
            text = body.decode("utf-8", "ignore")
    except Exception:
        text = body.decode("latin1", "ignore")
    return text.replace("\x00", "").strip()


def _clean_filename(fname):
    stem = os.path.splitext(fname)[0]
    stem = stem.replace("_", " ").strip()
    stem = re.sub(r"\s+", " ", stem)
    return stem or fname


def _derive_metadata(filepath, source_root, default_artist, cached_entry=None):
    st = os.stat(filepath)
    mtime = int(st.st_mtime)
    size = int(st.st_size)
    if (
        cached_entry
        and cached_entry.get("mtime") == mtime
        and cached_entry.get("size") == size
        and cached_entry.get("fp")
    ):
        return cached_entry["title"], cached_entry["artist"], size, mtime, cached_entry["fp"]

    head = b""
    with open(filepath, "rb") as f:
        head = f.read(16384)
    fp = f"{size}:{hashlib.md5(head[:4096]).hexdigest()}"
    title, artist = _parse_id3_from_head(head)
    rel = os.path.relpath(filepath, source_root)
    parts = rel.split(os.sep)

    # A known reciter folder beats the ID3 tag, which is often missing or a site name
    if len(parts) >= 2 and parts[0] in FOLDER_ARTIST_MAP:
        artist = FOLDER_ARTIST_MAP[parts[0]]

    if not artist:
        if len(parts) >= 2:
            folder = parts[0]
            artist = FOLDER_ARTIST_MAP.get(folder, folder)
        else:
            artist = default_artist

    if not title:
        title = _clean_filename(os.path.basename(filepath))

    return title, artist, size, mtime, fp


def _load_cache():
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cache(cache):
    try:
        tmp = CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, CACHE_FILE)
    except Exception as e:
        print(f"[Batcave Media] Cache save warning: {e}")


def scan_media():
    global tracks_by_id, catalog_all, catalog_quran, catalog_music, last_scan_ts
    t0 = time.time()
    old_cache = _load_cache()
    new_cache = {}
    seen_fingerprints = set()

    new_by_id = {}
    new_all = []
    new_quran = []
    new_music = []

    for src in MEDIA_SOURCES:
        root_dir = src["path"]
        cat = src["category"]
        default_artist = src["default_artist"]
        if not os.path.isdir(root_dir):
            continue

        for dirpath, _, filenames in os.walk(root_dir):
            for fname in sorted(filenames):
                if not fname.lower().endswith(AUDIO_EXTS):
                    continue
                full_path = os.path.join(dirpath, fname)
                try:
                    title, artist, size, mtime, fp = _derive_metadata(
                        full_path, root_dir, default_artist, old_cache.get(full_path)
                    )
                    if size < 1024:
                        continue
                except OSError:
                    continue

                if fp in seen_fingerprints:
                    continue
                seen_fingerprints.add(fp)

                new_cache[full_path] = {
                    "title": title,
                    "artist": artist,
                    "size": size,
                    "mtime": mtime,
                    "fp": fp,
                }

                short_hash = hashlib.md5(full_path.encode("utf-8", "ignore")).hexdigest()[:12]
                tid = f"bc:{short_hash}"
                url = f"http://{HOST_IP}:{PORT}/stream/{short_hash}"

                pub = {
                    "id": tid,
                    "title": title,
                    "artist": artist,
                    "dur": 0,
                    "cat": cat,
                    "url": url,
                }
                new_by_id[short_hash] = {
                    "path": full_path,
                    "size": size,
                    "pub": pub,
                }
                new_all.append(pub)
                if cat == "quran":
                    new_quran.append(pub)
                else:
                    new_music.append(pub)

    with catalog_lock:
        tracks_by_id = new_by_id
        catalog_all = new_all
        catalog_quran = new_quran
        catalog_music = new_music
        last_scan_ts = time.time()

    _save_cache(new_cache)
    dt = time.time() - t0
    print(
        f"[Batcave Media] Indexed {len(new_all)} tracks "
        f"(quran={len(new_quran)}, music={len(new_music)}) in {dt:.2f}s"
    )


def _periodic_scanner():
    while True:
        time.sleep(RESCAN_INTERVAL_SEC)
        try:
            scan_media()
        except Exception as e:
            print(f"[Batcave Media] Periodic scan error: {e}")


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class MediaHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/stream/"):
            self._handle_stream(parsed.path[len("/stream/") :], head_only=True)
        elif parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/health":
            with catalog_lock:
                self._send_json({
                    "status": "ok",
                    "total": len(catalog_all),
                    "quran": len(catalog_quran),
                    "music": len(catalog_music),
                    "last_scan": int(last_scan_ts),
                })
            return

        if path == "/rescan":
            threading.Thread(target=scan_media, daemon=True).start()
            self._send_json({"status": "ok", "message": "rescan started"})
            return

        if path == "/catalog.tsv":
            cat = qs.get("category", ["all"])[0].lower().strip()
            limit = int(qs.get("limit", ["0"])[0] or 0)
            shuf = qs.get("shuffle", ["0"])[0] in ("1", "true", "on")

            with catalog_lock:
                if cat == "quran":
                    items = list(catalog_quran)
                elif cat == "music":
                    items = list(catalog_music)
                else:
                    items = list(catalog_all)

            if shuf and len(items) > 1:
                random.shuffle(items)
            if limit > 0 and len(items) > limit:
                items = items[:limit]

            lines = []
            for t in items:
                tid = str(t["id"]).replace("\t", " ").replace("\n", " ").replace("\r", "")
                title = str(t["title"]).replace("\t", " ").replace("\n", " ").replace("\r", "")
                artist = str(t["artist"]).replace("\t", " ").replace("\n", " ").replace("\r", "")
                dur = str(int(t.get("dur", 0)))
                tcat = str(t.get("cat", "all")).replace("\t", " ")
                url = str(t["url"]).replace("\t", " ")
                lines.append(f"{tid}\t{title}\t{artist}\t{dur}\t{tcat}\t{url}")
            body = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/tab-separated-values; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/catalog":
            cat = qs.get("category", ["all"])[0].lower().strip()
            limit = int(qs.get("limit", ["0"])[0] or 0)
            shuf = qs.get("shuffle", ["0"])[0] in ("1", "true", "on")

            with catalog_lock:
                if cat == "quran":
                    items = list(catalog_quran)
                elif cat == "music":
                    items = list(catalog_music)
                else:
                    items = list(catalog_all)
                counts = {
                    "all": len(catalog_all),
                    "quran": len(catalog_quran),
                    "music": len(catalog_music),
                }

            if shuf and len(items) > 1:
                random.shuffle(items)
            if limit > 0 and len(items) > limit:
                items = items[:limit]

            self._send_json({
                "status": "ok",
                "host": HOST_IP,
                "port": PORT,
                "counts": counts,
                "tracks": items,
            })
            return

        if path.startswith("/stream/"):
            self._handle_stream(path[len("/stream/") :], head_only=False)
            return

        self._send_json({"error": "not found"}, code=404)

    def _handle_stream(self, short_hash, head_only=False):
        with catalog_lock:
            entry = tracks_by_id.get(short_hash)
        if not entry or not os.path.exists(entry["path"]):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return

        fpath = entry["path"]
        fsize = os.path.getsize(fpath)
        ctype = mimetypes.guess_type(fpath)[0] or "audio/mpeg"
        if fpath.lower().endswith(".mp3"):
            ctype = "audio/mpeg"
        elif fpath.lower().endswith(".m4a"):
            ctype = "audio/mp4"

        range_hdr = self.headers.get("Range")
        start = 0
        end = fsize - 1
        status = 200

        if range_hdr and range_hdr.startswith("bytes="):
            try:
                spec = range_hdr[6:].split(",")[0].strip()
                s_str, e_str = spec.split("-", 1)
                if s_str:
                    start = int(s_str)
                    end = int(e_str) if e_str else fsize - 1
                else:
                    suffix = int(e_str)
                    start = max(0, fsize - suffix)
                    end = fsize - 1
                if start >= fsize or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{fsize}")
                    self.send_header("Content-Length", "0")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    return
                end = min(end, fsize - 1)
                status = 206
            except Exception:
                start = 0
                end = fsize - 1
                status = 200

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{fsize}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()

        if head_only:
            return

        try:
            with open(fpath, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


if __name__ == "__main__":
    threading.Thread(target=scan_media, daemon=True).start()
    threading.Thread(target=_periodic_scanner, daemon=True).start()
    server = ReusableThreadingHTTPServer(("0.0.0.0", PORT), MediaHandler)
    print(f"[Batcave Media] Serving on http://0.0.0.0:{PORT} (LAN: http://{HOST_IP}:{PORT})")
    server.serve_forever()
