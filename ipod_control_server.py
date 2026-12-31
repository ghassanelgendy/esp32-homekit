#!/usr/bin/env python
# -*- coding: utf-8 -*-
import cgi
import ctypes
import os
import random
import socket
import sqlite3
import struct
import sys
import threading
import time
import urllib
import urlparse
import traceback
import SocketServer
import BaseHTTPServer

HTTP_PORT = 5005
DEFAULT_VOLUME_PCT = 25
DB_PATH = '/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb'
AUDIO_DIR = '/var/mobile/Media/TelegramAudio'
TRACKS_TSV = '/var/mobile/Media/TelegramAudio/tracks.tsv'

BATCAVE_HOST = '192.168.1.100'
BATCAVE_PORT = 5010
BATCAVE_PROBE_INTERVAL = 15.0
BATCAVE_MIX_LIMIT = 120

# Load Objective-C and iOS frameworks
objc = ctypes.cdll.LoadLibrary('/usr/lib/libobjc.dylib')
cf = ctypes.cdll.LoadLibrary('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
mp = ctypes.cdll.LoadLibrary('/System/Library/Frameworks/MediaPlayer.framework/MediaPlayer')
av = ctypes.cdll.LoadLibrary('/System/Library/Frameworks/AVFoundation.framework/AVFoundation')

objc.objc_getClass.restype = ctypes.c_void_p
objc.objc_getClass.argtypes = [ctypes.c_char_p]
objc.sel_registerName.restype = ctypes.c_void_p
objc.sel_registerName.argtypes = [ctypes.c_char_p]
objc.objc_msgSend.restype = ctypes.c_void_p
objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

def msg(obj, sel_name, *args, **kwargs):
    restype = kwargs.get('restype', ctypes.c_void_p)
    argtypes = kwargs.get('argtypes', [])
    func = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes))
    sel = objc.sel_registerName(str(sel_name))
    return func(obj, sel, *args)

def to_utf8(s):
    if s is None:
        return ''
    if isinstance(s, unicode):
        return s.encode('utf-8', 'ignore')
    return str(s)

def to_unicode(s):
    if s is None:
        return u''
    if isinstance(s, unicode):
        return s
    try:
        return str(s).decode('utf-8', 'ignore')
    except Exception:
        return unicode(str(s), 'latin1', 'ignore')

def to_ns(py_str):
    return msg(objc.objc_getClass('NSString'), 'stringWithUTF8String:', to_utf8(py_str), argtypes=[ctypes.c_char_p])

def to_py(ns_str):
    if not ns_str: return ''
    cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint]
    cf.CFStringGetCString.restype = ctypes.c_int
    buf = ctypes.create_string_buffer(2048)
    cf.CFStringGetCString(ns_str, buf, 2048, 0x08000100)
    return buf.value

def json_escape(s):
    if s is None:
        return ""
    if isinstance(s, unicode):
        s = s.encode('utf-8', 'ignore')
    elif not isinstance(s, str):
        s = str(s)
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').replace('\r', '').replace('\t', ' ')

def pump_runloop(secs=0.1):
    try:
        runloop = msg(objc.objc_getClass('NSRunLoop'), 'currentRunLoop')
        date = msg(objc.objc_getClass('NSDate'), 'dateWithTimeIntervalSinceNow:', ctypes.c_double(secs), argtypes=[ctypes.c_double])
        msg(runloop, 'runUntilDate:', date, argtypes=[ctypes.c_void_p])
    except Exception:
        pass

player_cls = objc.objc_getClass('MPMusicPlayerController')
player = msg(player_cls, 'iPodMusicPlayer')

query_cls = objc.objc_getClass('MPMediaQuery')
avsc_cls = objc.objc_getClass('AVSystemController')
pred_cls = objc.objc_getClass('MPMediaPropertyPredicate')
num_cls = objc.objc_getClass('NSNumber')

player_lock = threading.RLock()
user_paused = False
current_playlist_name = ""
shuffle_enabled = True
repeat_mode = 'all'  # 'all', 'one', 'off'

def init_audio_session():
    try:
        sess = msg(objc.objc_getClass('AVAudioSession'), 'sharedInstance')
        if sess:
            err = ctypes.c_void_p(0)
            msg(sess, 'setCategory:error:', to_ns('AVAudioSessionCategoryPlayback'), ctypes.byref(err),
                argtypes=[ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)], restype=ctypes.c_byte)
            msg(sess, 'setActive:error:', ctypes.c_byte(1), ctypes.byref(err),
                argtypes=[ctypes.c_byte, ctypes.POINTER(ctypes.c_void_p)], restype=ctypes.c_byte)
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] AudioSession init warning: %s' % e)

def apply_modes_to_ipod():
    try:
        sh_code = 2 if shuffle_enabled else 1
        rp_code = 3 if repeat_mode == 'all' else (2 if repeat_mode == 'one' else 1)
        msg(player, 'setShuffleMode:', sh_code, argtypes=[ctypes.c_long])
        msg(player, 'setRepeatMode:', rp_code, argtypes=[ctypes.c_long])
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] Error applying modes to iPod: %s' % e)

def ensure_queue():
    player_lock.acquire()
    try:
        apply_modes_to_ipod()
        pump_runloop(0.05)
        item = msg(player, 'nowPlayingItem')
        if not item:
            squery = msg(query_cls, 'songsQuery')
            msg(player, 'setQueueWithQuery:', squery, argtypes=[ctypes.c_void_p])
            apply_modes_to_ipod()
            pump_runloop(0.05)
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] Error ensuring queue: %s' % e)
    finally:
        player_lock.release()

def get_volume():
    try:
        sc = msg(avsc_cls, 'sharedAVSystemController')
        vol = ctypes.c_float(0.0)
        func = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_void_p))
        sel = objc.sel_registerName('getVolume:forCategory:')
        func(sc, sel, ctypes.byref(vol), to_ns('Audio/Video'))
        return int(round(vol.value * 100))
    except Exception:
        return DEFAULT_VOLUME_PCT

def set_volume(val_pct):
    try:
        sc = msg(avsc_cls, 'sharedAVSystemController')
        val_float = max(0.0, min(1.0, float(val_pct) / 100.0))
        func = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_float, ctypes.c_void_p))
        sel = objc.sel_registerName('setVolumeTo:forCategory:')
        func(sc, sel, ctypes.c_float(val_float), to_ns('Audio/Video'))
        func(sc, sel, ctypes.c_float(val_float), to_ns('MediaPlayback'))
        return True
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] Error setting volume: %s' % e)
        return False

def route_watchdog():
    """Ensure Soundcore Flare 2 is picked if available"""
    try:
        sc = msg(avsc_cls, 'sharedAVSystemController')
        routes = msg(sc, 'pickableRoutesForCategory:', to_ns('MediaPlayback'), argtypes=[ctypes.c_void_p])
        if not routes: return
        count = msg(routes, 'count', restype=ctypes.c_ulong)
        for i in range(count):
            r = msg(routes, 'objectAtIndex:', i, argtypes=[ctypes.c_ulong])
            rname = to_py(msg(r, 'objectForKey:', to_ns('RouteName'), argtypes=[ctypes.c_void_p]))
            if 'Soundcore' in rname or 'Flare' in rname:
                picked = msg(r, 'objectForKey:', to_ns('RouteCurrentlyPicked'), argtypes=[ctypes.c_void_p])
                is_picked = False
                if picked:
                    val_bool = msg(picked, 'boolValue', restype=ctypes.c_byte)
                    is_picked = bool(val_bool)
                if not is_picked:
                    uid = msg(r, 'objectForKey:', to_ns('RouteUID'), argtypes=[ctypes.c_void_p])
                    if uid:
                        print('[Route Watchdog] Activating route: %s' % rname)
                        sel = objc.sel_registerName('pickRouteWithUID:')
                        func = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p))
                        func(sc, sel, uid)
                break
    except Exception:
        pass

# ----------------- BATCAVE MEDIA INTEGRATION -----------------
batcave_lock = threading.RLock()
batcave_online = False
batcave_all_items = []
batcave_quran_items = []
batcave_music_items = []
batcave_by_id = {}
batcave_fallback_from = None  # remembers Batcave playlist if we fell back to local while offline

def _is_remote_loc(loc):
    return bool(loc and (loc.startswith('http://') or loc.startswith('https://')))

def _is_batcave_loc(loc):
    return bool(loc and loc.startswith('http://%s:%d/' % (BATCAVE_HOST, BATCAVE_PORT)))

def _batcave_http_get(path, timeout=2.0):
    """Python 2.5-safe timed HTTP/1.0 GET against Batcave media server."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((BATCAVE_HOST, BATCAVE_PORT))
        req = 'GET %s HTTP/1.0\r\nHost: %s:%d\r\nConnection: close\r\n\r\n' % (path, BATCAVE_HOST, BATCAVE_PORT)
        s.sendall(req)
        chunks = []
        while True:
            chunk = s.recv(8192)
            if not chunk:
                break
            chunks.append(chunk)
        raw = ''.join(chunks)
        sep = raw.find('\r\n\r\n')
        if sep < 0:
            return 0, ''
        header = raw[:sep]
        body = raw[sep + 4:]
        first_line = header.split('\r\n', 1)[0]
        parts = first_line.split(' ')
        code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
        return code, body
    except Exception:
        return 0, ''
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass

def _batcave_is_reachable(timeout=1.5):
    code, _ = _batcave_http_get('/health', timeout=timeout)
    return code == 200

def _batcave_fetch_catalog(timeout=6.0):
    code, body = _batcave_http_get('/catalog.tsv', timeout=timeout)
    if code != 200 or not body:
        return False
    all_items = []
    quran_items = []
    music_items = []
    by_id = {}
    for line in body.splitlines():
        if not line:
            continue
        parts = line.split('\t')
        if len(parts) < 6:
            continue
        tid, title, artist, dur_s, cat, url = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
        try:
            dur = float(dur_s)
        except Exception:
            dur = 0.0
        item = {
            'id': tid,
            'title': title or 'Unknown Title',
            'artist': artist or 'Batcave',
            'loc': url,
            'dur': dur,
            'cat': cat
        }
        all_items.append(item)
        by_id[tid] = item
        if cat == 'quran':
            quran_items.append(item)
        else:
            music_items.append(item)

    batcave_lock.acquire()
    try:
        global batcave_all_items, batcave_quran_items, batcave_music_items, batcave_by_id, batcave_online
        batcave_all_items = all_items
        batcave_quran_items = quran_items
        batcave_music_items = music_items
        batcave_by_id = by_id
        batcave_online = True
    finally:
        batcave_lock.release()
    return True

def get_batcave_items(category='all', limit=0, shuffle_sample=False):
    batcave_lock.acquire()
    try:
        if not batcave_online:
            return []
        if category == 'quran':
            src = list(batcave_quran_items)
        elif category == 'music':
            src = list(batcave_music_items)
        else:
            src = list(batcave_all_items)
    finally:
        batcave_lock.release()
    if not src:
        return []
    if shuffle_sample and len(src) > 1:
        if limit and len(src) > limit:
            return random.sample(src, limit)
        random.shuffle(src)
        return src
    if limit and len(src) > limit:
        return src[:limit]
    return src

def _merge_batcave_into_active_queue():
    """When Batcave comes back online, blend Batcave tracks into the upcoming queue
    without interrupting the currently playing track."""
    global url_base_queue, url_queue, url_playlist_name, current_playlist_name, batcave_fallback_from
    player_lock.acquire()
    try:
        if not url_mode or not url_queue:
            return
        target_cat = None
        if batcave_fallback_from == 'Batcave Quran':
            target_cat = 'quran'
        elif batcave_fallback_from == 'Batcave Music':
            target_cat = 'music'
        elif batcave_fallback_from == 'Batcave All':
            target_cat = 'all'
        elif url_playlist_name in ('Telegram + Local', 'Batcave All', 'Batcave Quran', 'Batcave Music'):
            if url_playlist_name == 'Batcave Quran':
                target_cat = 'quran'
            elif url_playlist_name == 'Batcave Music':
                target_cat = 'music'
            else:
                target_cat = 'all'
        else:
            return

        bc_items = get_batcave_items(target_cat, limit=0 if (batcave_fallback_from or url_playlist_name) == 'Batcave Quran' else BATCAVE_MIX_LIMIT, shuffle_sample=True)
        if not bc_items:
            return

        existing_locs = {}
        for x in url_queue:
            existing_locs[x.get('loc', '')] = True
        additions = [_normalize_queue_item(x, default_artist='Batcave') for x in bc_items if x.get('loc', '') not in existing_locs]
        if not additions:
            return

        # Keep current track untouched; blend additions into upcoming tracks
        upcoming = list(url_queue[url_index + 1:]) + additions
        if shuffle_enabled and len(upcoming) > 1:
            random.shuffle(upcoming)
        url_queue = url_queue[:url_index + 1] + upcoming
        url_base_queue = list(url_base_queue) + additions
        if batcave_fallback_from:
            url_playlist_name = batcave_fallback_from
            current_playlist_name = batcave_fallback_from
            batcave_fallback_from = None
        print('[Batcave Watcher] Merged %d Batcave tracks into active queue (%s)' % (len(additions), url_playlist_name))
    except Exception:
        e = sys.exc_info()[1]
        print('[Batcave Watcher] Merge warning: %s' % e)
    finally:
        player_lock.release()

def batcave_watcher_loop():
    """Background daemon that monitors Batcave availability and merges its media
    when online without ever stopping local playback when Batcave goes offline."""
    global batcave_online
    was_online = False
    fails = 0
    last_catalog_refresh = 0.0
    while True:
        try:
            # the 4S Wi-Fi can take 3s+ to answer, so allow 5s and require two misses
            reachable = _batcave_is_reachable(timeout=5.0)
            now = time.time()
            if reachable:
                fails = 0
                need_fetch = (not was_online) or (not batcave_all_items) or ((now - last_catalog_refresh) > 900.0)
                if need_fetch:
                    if _batcave_fetch_catalog(timeout=6.0):
                        last_catalog_refresh = now
                        invalidate_tracks_cache()
                        if not was_online:
                            print('[Batcave Watcher] Batcave ONLINE (%d tracks). Merging into queue...' % len(batcave_all_items))
                            _merge_batcave_into_active_queue()
                        was_online = True
                else:
                    batcave_online = True
                    was_online = True
            else:
                fails += 1
                if fails >= 2 and (was_online or batcave_online):
                    print('[Batcave Watcher] Batcave OFFLINE. Staying on local 4S media without stopping.')
                    batcave_online = False
                    was_online = False
                    invalidate_tracks_cache()
        except Exception:
            pass
        time.sleep(BATCAVE_PROBE_INTERVAL)

# ----------------- TELEGRAM & DB HELPERS -----------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.text_factory = unicode
    return conn

def load_telegram_meta():
    meta = {}
    if os.path.exists(TRACKS_TSV):
        try:
            f = open(TRACKS_TSV, 'r')
            try:
                for line in f:
                    line = line.rstrip('\r\n')
                    if not line:
                        continue
                    parts = line.split('\t')
                    fname = parts[0]
                    title = parts[1] if len(parts) > 1 and parts[1] else fname
                    artist = parts[2] if len(parts) > 2 and parts[2] else 'Telegram'
                    dur = 0.0
                    if len(parts) > 3 and parts[3]:
                        try:
                            dur = float(parts[3])
                        except Exception:
                            dur = 0.0
                    meta[fname] = (title, artist, dur)
            finally:
                f.close()
        except Exception:
            e = sys.exc_info()[1]
            print('[iPod Server] load_telegram_meta error: %s' % e)
    return meta

def save_telegram_meta_entry(fname, title, artist='Telegram', dur=0):
    if not title:
        return
    meta = load_telegram_meta()
    meta[fname] = (title, artist or 'Telegram', float(dur or 0))
    try:
        if not os.path.exists(AUDIO_DIR):
            os.makedirs(AUDIO_DIR)
        f = open(TRACKS_TSV, 'w')
        try:
            for k in sorted(meta.keys()):
                t, a, d = meta[k]
                if isinstance(t, unicode): t = t.encode('utf-8', 'ignore')
                if isinstance(a, unicode): a = a.encode('utf-8', 'ignore')
                f.write('%s\t%s\t%s\t%d\n' % (k, t.replace('\t', ' ').replace('\n', ' '), a.replace('\t', ' ').replace('\n', ' '), int(d)))
        finally:
            f.close()
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] save_telegram_meta_entry error: %s' % e)

def _derive_tg_title_artist(fname):
    stem = os.path.splitext(fname)[0]
    if stem.startswith('tg_'):
        rest = stem[3:]
        idx = rest.rfind('_')
        if idx > 0:
            ch = rest[:idx]
            mid = rest[idx+1:]
            return ('%s %s' % (ch, mid), 'Telegram (%s)' % ch)
    return (stem, 'Telegram')

def telegram_audio_items():
    items = []
    if not os.path.exists(AUDIO_DIR):
        return items
    meta = load_telegram_meta()
    try:
        all_files = [f for f in os.listdir(AUDIO_DIR) if f.lower().endswith(('.mp3', '.m4a'))]
    except Exception:
        return items
    # If prefixed files exist, skip legacy unprefixed duplicate tg<digits>.mp3 files
    prefixed_ids = set()
    for f in all_files:
        if f.startswith('tg_') and '_' in f[3:]:
            prefixed_ids.add(f.rsplit('_', 1)[-1])
    filtered = []
    for f in sorted(all_files, reverse=True):
        if f.startswith('tg') and not f.startswith('tg_') and f[2:] in prefixed_ids:
            continue
        filtered.append(f)
    for fname in filtered:
        if fname in meta:
            title, artist, dur = meta[fname]
        else:
            title, artist = _derive_tg_title_artist(fname)
            dur = 0.0
        items.append({
            'id': 'tg:' + fname,
            'title': title,
            'artist': artist,
            'loc': fname,
            'dur': dur
        })
    return items

def local_library_items():
    """Songs already in the phone's Music library as dicts with title, loc, dur, artist."""
    items = []
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT ie.item_pid, ie.title, bl.path, ie.location, ia.item_artist, ie.duration "
                  "FROM item_extra ie "
                  "JOIN item i ON ie.item_pid=i.item_pid "
                  "LEFT JOIN base_location bl ON i.base_location_id=bl.base_location_id "
                  "LEFT JOIN item_artist ia ON i.item_artist_pid=ia.item_artist_pid "
                  "WHERE ie.location IS NOT NULL AND ie.location != ''")
        for pid, title, base, loc, artist, dur in c.fetchall():
            full = '/var/mobile/Media/' + (base or '') + '/' + loc
            if os.path.exists(full):
                t = title or 'Unknown Title'
                if isinstance(t, unicode):
                    t = t.encode('utf-8', 'ignore')
                a = artist or 'Local Library'
                if isinstance(a, unicode):
                    a = a.encode('utf-8', 'ignore')
                items.append({
                    'id': str(pid),
                    'title': t,
                    'artist': a,
                    'loc': full,
                    'dur': float(dur or 0) / 1000.0 if (dur and dur > 10000) else float(dur or 0)
                })
        conn.close()
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] local_library_items error: %s' % e)
    return items

def db_playlist_file_items(playlist_name):
    """Return file-backed items for an iTunes DB playlist in order."""
    items = []
    try:
        pl_u = to_unicode(playlist_name)
        pl_utf8 = to_utf8(playlist_name)
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT container_pid FROM container WHERE name=? LIMIT 1", (pl_u,))
        crow = c.fetchone()
        if not crow:
            conn.close()
            return []
        cpid = crow[0]
        c.execute("SELECT item_pid_data FROM container_items WHERE container_pid=?", (cpid,))
        r = c.fetchone()
        if not r or not r[0]:
            conn.close()
            return []
        pids = list(struct.unpack("<%dq" % (len(r[0]) / 8), r[0]))
        if not pids:
            conn.close()
            return []
        placeholders = ",".join("?" for _ in pids)
        query = ("SELECT ie.item_pid, ie.title, bl.path, ie.location, ia.item_artist "
                 "FROM item_extra ie "
                 "JOIN item i ON ie.item_pid=i.item_pid "
                 "LEFT JOIN base_location bl ON i.base_location_id=bl.base_location_id "
                 "LEFT JOIN item_artist ia ON i.item_artist_pid=ia.item_artist_pid "
                 "WHERE ie.item_pid IN (%s)" % placeholders)
        c.execute(query, pids)
        tmap = {}
        for row in c.fetchall():
            tmap[row[0]] = row
        for pid in pids:
            if pid in tmap:
                _, title, base, loc, artist = tmap[pid]
                if loc:
                    full = '/var/mobile/Media/' + (base or '') + '/' + loc
                    if os.path.exists(full):
                        t = to_utf8(title or 'Unknown Title')
                        a = to_utf8(artist or pl_utf8)
                        items.append({
                            'id': str(pid),
                            'title': t,
                            'artist': a,
                            'loc': full,
                            'dur': 0.0
                        })
        conn.close()
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] db_playlist_file_items error: %s' % e)
    return items

def local_quran_items():
    """Return local Quran tracks on the 4S (TelegramAudio + local Quran playlists, no songs)."""
    seen = {}
    items = []
    for x in telegram_audio_items():
        loc = x.get('loc', '')
        if loc and loc not in seen:
            seen[loc] = True
            items.append(x)
    for pl in ('قرآن', 'AA - Quran', 'AB - Quran', 'المنشاوي جديد'):
        for x in db_playlist_file_items(pl):
            loc = x.get('loc', '')
            if loc and loc not in seen:
                seen[loc] = True
                items.append(x)
    return items

def list_playlists():
    tg = telegram_audio_items()
    playlists = []
    bc_quran = get_batcave_items('quran')
    if tg:
        playlists.append({
            "pid": "tg_all",
            "name": "Telegram",
            "count": len(tg)
        })
        playlists.append({
            "pid": "tg_mix",
            "name": "Telegram + Local",
            "count": len(tg) + 40 + (min(len(bc_quran), BATCAVE_MIX_LIMIT) if bc_quran else 0)
        })
    if bc_quran:
        playlists.append({
            "pid": "bc_quran",
            "name": "Batcave Quran",
            "count": len(bc_quran)
        })
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT container_pid, name FROM container WHERE is_hidden=0 AND smart_is_dynamic=0 ORDER BY name ASC")
    rows = c.fetchall()
    for pid, name in rows:
        c.execute("SELECT item_pid_data FROM container_items WHERE container_pid=?", (pid,))
        r = c.fetchone()
        cnt = (len(r[0]) / 8) if (r and r[0]) else 0
        playlists.append({
            "pid": str(pid),
            "name": name,
            "count": cnt
        })
    conn.close()
    return playlists

def list_tracks(playlist_name=None):
    pl_utf8 = to_utf8(playlist_name) if playlist_name is not None else None
    if pl_utf8 == "Telegram":
        return [{
            "id": x['id'],
            "title": x['title'],
            "artist": x['artist'],
            "duration": int(x['dur'])
        } for x in telegram_audio_items()]
    if pl_utf8 == "Telegram + Local":
        return list_tracks("Telegram") + list_tracks("__local_only__")
    if pl_utf8 == "Batcave All":
        return [{
            "id": x['id'],
            "title": x['title'],
            "artist": x['artist'],
            "duration": int(x['dur'])
        } for x in get_batcave_items('all')]
    if pl_utf8 == "Batcave Quran":
        return [{
            "id": x['id'],
            "title": x['title'],
            "artist": x['artist'],
            "duration": int(x['dur'])
        } for x in get_batcave_items('quran')]
    if pl_utf8 == "Batcave Music":
        return [{
            "id": x['id'],
            "title": x['title'],
            "artist": x['artist'],
            "duration": int(x['dur'])
        } for x in get_batcave_items('music')]

    conn = get_db()
    c = conn.cursor()
    if pl_utf8 and pl_utf8 != "__local_only__":
        c.execute("SELECT container_pid FROM container WHERE name=? LIMIT 1", (to_unicode(playlist_name),))
        crow = c.fetchone()
        if not crow:
            conn.close()
            return []
        cpid = crow[0]
        c.execute("SELECT item_pid_data FROM container_items WHERE container_pid=?", (cpid,))
        r = c.fetchone()
        if not r or not r[0]:
            conn.close()
            return []
        pids = list(struct.unpack("<%dq" % (len(r[0]) / 8), r[0]))
        if not pids:
            conn.close()
            return []
        placeholders = ",".join("?" for _ in pids)
        query = ("SELECT ie.item_pid, ie.title, ia.item_artist, ie.duration "
                 "FROM item_extra ie "
                 "LEFT JOIN item i ON ie.item_pid=i.item_pid "
                 "LEFT JOIN item_artist ia ON i.item_artist_pid=ia.item_artist_pid "
                 "WHERE ie.item_pid IN (%s)" % placeholders)
        c.execute(query, pids)
        track_map = {}
        for row in c.fetchall():
            track_map[row[0]] = row
        tracks = []
        for pid in pids:
            if pid in track_map:
                row = track_map[pid]
                tracks.append({
                    "id": str(row[0]),
                    "title": row[1] if row[1] else "Unknown Title",
                    "artist": row[2] if row[2] else "",
                    "duration": row[3] or 0
                })
        conn.close()
        return tracks
    else:
        query = ("SELECT ie.item_pid, ie.title, ia.item_artist, ie.duration "
                 "FROM item_extra ie "
                 "LEFT JOIN item i ON ie.item_pid=i.item_pid "
                 "LEFT JOIN item_artist ia ON i.item_artist_pid=ia.item_artist_pid "
                 "ORDER BY ie.title ASC")
        c.execute(query)
        tracks = []
        if playlist_name is None:
            for x in telegram_audio_items():
                tracks.append({
                    "id": x['id'],
                    "title": x['title'],
                    "artist": x['artist'],
                    "duration": int(x['dur'])
                })
        for row in c.fetchall():
            tracks.append({
                "id": str(row[0]),
                "title": row[1] if row[1] else "Unknown Title",
                "artist": row[2] if row[2] else "",
                "duration": row[3] or 0
            })
        conn.close()
        return tracks

def get_playlist_named_tracks(playlist_name=None):
    raw = list_tracks(playlist_name if playlist_name else None)
    title_counts = {}
    for t in raw:
        t_str = t.get('title') or 'Unknown Title'
        if isinstance(t_str, unicode):
            t_str = t_str.encode('utf-8', 'ignore')
        t_str = t_str.strip() or 'Unknown Title'
        title_counts[t_str] = title_counts.get(t_str, 0) + 1

    used_labels = {}
    named = []
    for t in raw:
        t_str = t.get('title') or 'Unknown Title'
        if isinstance(t_str, unicode):
            t_str = t_str.encode('utf-8', 'ignore')
        t_str = t_str.strip() or 'Unknown Title'
        a_str = t.get('artist') or ''
        if isinstance(a_str, unicode):
            a_str = a_str.encode('utf-8', 'ignore')
        a_str = a_str.strip()

        if title_counts.get(t_str, 0) > 1 and a_str:
            base_label = '%s — %s' % (t_str, a_str)
        else:
            base_label = t_str

        if base_label in used_labels:
            used_labels[base_label] += 1
            label = '%s (%d)' % (base_label, used_labels[base_label])
        else:
            used_labels[base_label] = 1
            label = base_label

        named.append({
            'label': label,
            'id': str(t.get('id', '')),
            'title': t_str,
            'artist': a_str,
            'duration': int(t.get('duration', 0))
        })
    return named

_cached_playlist_tracks_map_json = None

def invalidate_tracks_cache():
    global _cached_playlist_tracks_map_json
    _cached_playlist_tracks_map_json = None

def get_playlist_tracks_map_json():
    global _cached_playlist_tracks_map_json
    if _cached_playlist_tracks_map_json is not None:
        return _cached_playlist_tracks_map_json
    pls = list_playlists()
    pl_entries = []
    for p in pls:
        pname = p['name']
        if isinstance(pname, unicode):
            pname_u = pname
        else:
            try:
                pname_u = pname.decode('utf-8')
            except Exception:
                pname_u = pname
        if p['count'] <= 0 and pname_u not in (u'Telegram', u'Telegram + Local', u'1', u'AA - Quran', u'AB - Quran', u'قرآن'):
            continue
        named = get_playlist_named_tracks(pname_u)
        if pname_u in (u'Batcave All', u'Batcave Quran', u'Batcave Music') and len(named) > 150:
            named = named[:150]
        labels_json = ','.join('"%s"' % json_escape(x['label']) for x in named)
        pl_entries.append('"%s": [%s]' % (json_escape(pname_u), labels_json))
    _cached_playlist_tracks_map_json = '{"status": "ok", "playlists": {%s}}' % (','.join(pl_entries))
    return _cached_playlist_tracks_map_json

# ---------------------------------------------------------------------------
# Telegram/file stream queue: plays MP3s from AUDIO_DIR (or local files/URLs)
# with AVAudioPlayer (or AVPlayer for remote http URLs), fully thread-safe
# and synced with Home Assistant's /play /pause /toggle /next /prev /status
# /shuffle /repeat endpoints.
# ---------------------------------------------------------------------------
av_player = None
av_is_audio_player = True
url_mode = False
url_base_queue = []     # unshuffled list of dicts: title, artist, loc, dur
url_queue = []          # active list of dicts: title, artist, loc, dur
url_index = 0
url_paused = False
url_elapsed = 0.0
url_last_tick = 0.0
url_started_at = 0.0
url_last_pos = 0.0
url_stall_pos = 0.0
url_stall_since = 0.0
url_playlist_name = "Telegram"

def _loc_to_url(loc):
    if loc.startswith('http://') or loc.startswith('https://') or loc.startswith('file://'):
        return loc
    if loc.startswith('/'):
        return 'file://' + urllib.quote(loc)
    return 'file://' + AUDIO_DIR + '/' + urllib.quote(loc)

def _loc_to_filepath(loc):
    if loc.startswith('http://') or loc.startswith('https://'):
        return None
    if loc.startswith('file://'):
        return urllib.unquote(loc[7:])
    if loc.startswith('/'):
        return loc
    return os.path.join(AUDIO_DIR, loc)

def _av_stop_current():
    global av_player, av_is_audio_player
    if av_player:
        try:
            if av_is_audio_player:
                msg(av_player, 'stop')
            else:
                msg(av_player, 'pause')
                msg(av_player, 'replaceCurrentItemWithPlayerItem:', 0, argtypes=[ctypes.c_void_p])
            msg(av_player, 'release')
        except Exception:
            pass
        av_player = None

def _av_is_actually_playing():
    if not url_mode or not av_player:
        return False
    try:
        if av_is_audio_player:
            return bool(msg(av_player, 'isPlaying', restype=ctypes.c_byte))
        else:
            rate = msg(av_player, 'rate', restype=ctypes.c_float)
            return rate > 0.01
    except Exception:
        return not url_paused

def _validate_audio_file(fpath):
    """Verify a local audio file exists, is non-empty, and AVAudioPlayer can decode it.
    Returns (ok, duration_seconds)."""
    try:
        if not fpath or not os.path.exists(fpath) or os.path.getsize(fpath) < 128:
            return False, 0.0
        nsurl = msg(objc.objc_getClass('NSURL'), 'fileURLWithPath:', to_ns(fpath), argtypes=[ctypes.c_void_p])
        if not nsurl:
            return False, 0.0
        err = ctypes.c_void_p(0)
        ap = msg(msg(objc.objc_getClass('AVAudioPlayer'), 'alloc'),
                 'initWithContentsOfURL:error:', nsurl, ctypes.byref(err),
                 argtypes=[ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)])
        if not ap:
            return False, 0.0
        dur = 0.0
        try:
            dur = float(msg(ap, 'duration', restype=ctypes.c_double))
        except Exception:
            dur = 0.0
        msg(ap, 'release')
        if dur <= 0.0:
            return False, 0.0
        return True, dur
    except Exception:
        e = sys.exc_info()[1]
        print('[iPod Server] _validate_audio_file error: %s' % e)
        return False, 0.0

def _av_start(index, step=1, allow_fallback=True):
    global av_player, av_is_audio_player, url_index, url_paused, url_elapsed, url_last_tick, url_started_at, url_last_pos, user_paused, url_stall_since
    global batcave_online, batcave_fallback_from, url_queue, url_base_queue, url_playlist_name, current_playlist_name
    player_lock.acquire()
    try:
        if not url_queue:
            return False
        qlen = len(url_queue)
        step_dir = -1 if step < 0 else 1
        _av_stop_current()
        user_paused = True
        try:
            msg(player, 'pause')
        except Exception:
            pass
        init_audio_session()

        for attempt in range(qlen):
            cand_idx = (index + attempt * step_dir) % qlen
            item = url_queue[cand_idx]
            loc = item.get('loc') or ''
            is_remote = _is_remote_loc(loc)
            ap_started = False

            if not is_remote:
                fpath = _loc_to_filepath(loc)
                if not fpath or not os.path.exists(fpath):
                    print('[iPod Server] Skipping missing track: %s' % item.get('title', loc))
                    continue
                nsurl = msg(objc.objc_getClass('NSURL'), 'fileURLWithPath:', to_ns(fpath), argtypes=[ctypes.c_void_p])
                if not nsurl:
                    print('[iPod Server] Skipping track with bad URL: %s' % item.get('title', loc))
                    continue
                err = ctypes.c_void_p(0)
                ap = msg(msg(objc.objc_getClass('AVAudioPlayer'), 'alloc'),
                         'initWithContentsOfURL:error:', nsurl, ctypes.byref(err),
                         argtypes=[ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)])
                if not ap:
                    print('[iPod Server] Skipping unplayable track (init failed): %s' % item.get('title', loc))
                    continue
                try:
                    dur = float(msg(ap, 'duration', restype=ctypes.c_double))
                except Exception:
                    dur = 0.0
                if dur <= 0.0:
                    print('[iPod Server] Skipping 0s/corrupt track: %s' % item.get('title', loc))
                    msg(ap, 'release')
                    continue
                msg(ap, 'prepareToPlay', restype=ctypes.c_byte)
                play_ok = bool(msg(ap, 'play', restype=ctypes.c_byte))
                if not play_ok:
                    init_audio_session()
                    play_ok = bool(msg(ap, 'play', restype=ctypes.c_byte))
                if not play_ok:
                    print('[iPod Server] Skipping track (play returned False): %s' % item.get('title', loc))
                    try:
                        msg(ap, 'stop')
                    except Exception:
                        pass
                    msg(ap, 'release')
                    continue
                item['dur'] = dur
                av_player = ap
                av_is_audio_player = True
                ap_started = True
            else:
                if _is_batcave_loc(loc):
                    if not batcave_online:
                        continue
                    if not _batcave_is_reachable(timeout=4.0):
                        print('[iPod Server] Batcave became unreachable; skipping remote track: %s' % item.get('title', loc))
                        batcave_online = False
                        continue
                nsurl = msg(objc.objc_getClass('NSURL'), 'URLWithString:', to_ns(_loc_to_url(loc)), argtypes=[ctypes.c_void_p])
                if not nsurl:
                    print('[iPod Server] Skipping remote track with bad URL: %s' % item.get('title', loc))
                    continue
                ap = msg(msg(objc.objc_getClass('AVPlayer'), 'alloc'), 'initWithURL:', nsurl, argtypes=[ctypes.c_void_p])
                if not ap:
                    print('[iPod Server] Skipping remote track (AVPlayer init failed): %s' % item.get('title', loc))
                    continue
                av_player = ap
                av_is_audio_player = False
                msg(av_player, 'play')
                ap_started = True

            if ap_started:
                url_index = cand_idx
                url_paused = False
                url_elapsed = 0.0
                url_last_pos = 0.0
                url_stall_since = 0.0
                now = time.time()
                url_started_at = now
                url_last_tick = now
                pump_runloop(0.15)
                return True

        # No playable tracks in current queue (e.g. Batcave-only playlist when Batcave turned off).
        # Fall back seamlessly to local 4S Quran media so playback NEVER stops (and never plays songs).
        if allow_fallback:
            local_fallback = [_normalize_queue_item(x) for x in local_quran_items()]
            if not local_fallback:
                local_fallback = [_normalize_queue_item(x) for x in telegram_audio_items()]
            if local_fallback:
                if url_playlist_name in ('Batcave All', 'Batcave Quran', 'Batcave Music'):
                    batcave_fallback_from = url_playlist_name
                if shuffle_enabled and len(local_fallback) > 1:
                    random.shuffle(local_fallback)
                if len(local_fallback) > 150:
                    local_fallback = local_fallback[:150]
                url_base_queue = list(local_fallback)
                url_queue = list(local_fallback)
                url_playlist_name = 'Telegram + Local'
                current_playlist_name = 'Telegram + Local'
                print('[iPod Server] Batcave unavailable; seamlessly fell back to %d local 4S Quran tracks' % len(url_queue))
                return _av_start(0, step=1, allow_fallback=False)

        print('[iPod Server] No playable tracks in queue (%d checked)' % qlen)
        url_paused = True
        return False
    finally:
        player_lock.release()

def _normalize_queue_item(i, default_artist='Telegram'):
    if isinstance(i, dict):
        title = i.get('title') or 'Unknown Title'
        loc = i.get('loc') or ''
        dur = float(i.get('dur') or 0.0)
        artist = i.get('artist') or default_artist
        tid = i.get('id') or ('tg:' + os.path.basename(loc))
    else:
        loc = i[1] if len(i) > 1 else ''
        title = i[0] if len(i) > 0 and i[0] else loc
        dur = float(i[2]) if len(i) > 2 and i[2] else 0.0
        artist = i[3] if len(i) > 3 and i[3] else default_artist
        tid = 'tg:' + os.path.basename(loc)
    # Enrich from tracks.tsv if title looks like a generic ID (e.g. "Neinaa 648")
    bname = os.path.basename(loc)
    meta = load_telegram_meta()
    if bname in meta:
        m_title, m_artist, m_dur = meta[bname]
        if m_title and (title == bname or title.startswith('Neinaa ') or title.startswith('Qu_Arabia ') or title.startswith('Faeel_khair_41 ')):
            title = m_title
        if m_artist and artist == 'Telegram':
            artist = m_artist
        if not dur and m_dur:
            dur = m_dur
    if isinstance(title, unicode):
        title = title.encode('utf-8', 'ignore')
    if isinstance(artist, unicode):
        artist = artist.encode('utf-8', 'ignore')
    return {'id': tid, 'title': title, 'artist': artist, 'loc': loc, 'dur': dur}

def play_queue(items, start=0, mix_local=False, shuffle=None, local_max=0, playlist_name='Telegram', keep_start=False, mix_batcave=False, batcave_category='all', batcave_max=0):
    """items: list of [title, location, duration_seconds] or dicts. mix_local adds the Music
    library songs; mix_batcave adds Batcave media when online; shuffle randomises the final order."""
    global url_mode, url_base_queue, url_queue, user_paused, shuffle_enabled, url_playlist_name, current_playlist_name
    player_lock.acquire()
    try:
        raw_items = [_normalize_queue_item(x) for x in items]
        if not raw_items and not mix_local and not mix_batcave:
            raw_items = [_normalize_queue_item(x) for x in telegram_audio_items()]
        if mix_local:
            loc = local_library_items()
            if local_max and len(loc) > local_max:
                loc = random.sample(loc, local_max)
            raw_items += [_normalize_queue_item(x, default_artist='Local Library') for x in loc]
        if mix_batcave and batcave_online:
            bc = get_batcave_items(batcave_category, limit=(batcave_max or BATCAVE_MIX_LIMIT), shuffle_sample=True)
            raw_items += [_normalize_queue_item(x, default_artist='Batcave') for x in bc]
        if not raw_items:
            return False, "Empty queue"

        url_base_queue = list(raw_items)
        if shuffle is not None:
            shuffle_enabled = bool(shuffle)
            apply_modes_to_ipod()

        url_queue = list(url_base_queue)
        if shuffle_enabled and len(url_queue) > 1:
            if (keep_start or start > 0) and 0 <= start < len(url_queue):
                first = url_queue[start]
                rest = url_queue[:start] + url_queue[start+1:]
                random.shuffle(rest)
                url_queue = [first] + rest
                start = 0
            else:
                random.shuffle(url_queue)
                start = 0

        url_playlist_name = playlist_name or 'Telegram'
        current_playlist_name = url_playlist_name
        user_paused = True
        msg(player, 'pause')
        url_mode = True
        _av_start(start)
        return True, "Playing %d tracks" % len(url_queue)
    except Exception:
        e = sys.exc_info()[1]
        return False, str(e)
    finally:
        player_lock.release()

def url_control(path):
    global url_paused, url_last_tick, url_started_at
    player_lock.acquire()
    try:
        playing = _av_is_actually_playing()
        if path == '/pause' or (path == '/toggle' and playing):
            if av_player:
                msg(av_player, 'pause')
            url_paused = True
            pump_runloop(0.1)
            return 'paused'
        if path == '/play' or path == '/toggle':
            if not av_player and url_queue:
                _av_start(url_index)
            elif av_player:
                init_audio_session()
                msg(av_player, 'play')
                url_paused = False
                now = time.time()
                url_last_tick = now
                url_started_at = now
                pump_runloop(0.1)
                if not _av_is_actually_playing():
                    _av_start(url_index)
            return 'playing'
        if path == '/next':
            _av_start(url_index + 1)
            return 'next'
        if path == '/prev':
            _av_start(url_index - 1, step=-1)
            return 'prev'
        return 'noop'
    finally:
        player_lock.release()

class _CMTime(ctypes.Structure):
    _fields_ = [('value', ctypes.c_longlong), ('timescale', ctypes.c_int),
                ('flags', ctypes.c_uint), ('epoch', ctypes.c_longlong)]

def _stream_position():
    """Playback position of the AVPlayer in seconds (CMTime is returned as a struct)."""
    fn = ctypes.cast(objc.objc_msgSend_stret, ctypes.CFUNCTYPE(None, ctypes.POINTER(_CMTime), ctypes.c_void_p, ctypes.c_void_p))
    t = _CMTime()
    fn(ctypes.byref(t), av_player, objc.sel_registerName('currentTime'))
    if not t.timescale:
        return 0.0
    return float(t.value) / t.timescale

def url_tick():
    """Called from the main loop and before /status: keep url_paused synced with actual
    AVAudioPlayer state and advance when the current track has finished."""
    global url_elapsed, url_last_tick, url_last_pos, url_paused, url_stall_pos, url_stall_since
    player_lock.acquire()
    try:
        if not url_mode or not url_queue:
            url_last_tick = time.time()
            return
        if not av_player:
            if not url_paused:
                _av_start((url_index + 1) % len(url_queue))
            url_last_tick = time.time()
            return
        now = time.time()
        playing = _av_is_actually_playing()

        # If currently streaming from Batcave, detect offline or AVPlayerItem failure immediately
        if not av_is_audio_player and av_player and not url_paused:
            cur_loc = url_queue[url_index].get('loc', '')
            stream_broken = False
            if _is_batcave_loc(cur_loc) and not batcave_online:
                print('[iPod Server] Batcave offline during stream; switching to local track immediately')
                stream_broken = True
            else:
                try:
                    cur_item = msg(av_player, 'currentItem')
                    if cur_item:
                        item_status = msg(cur_item, 'status', restype=ctypes.c_long)
                        if item_status == 2 or msg(cur_item, 'error'):
                            print('[iPod Server] Remote stream failed (status=%d): %s' % (item_status, url_queue[url_index].get('title', '')))
                            stream_broken = True
                except Exception:
                    pass
            # A starved stream can keep rate > 0, so watch that the position moves.
            # (isPlaybackBufferEmpty is always YES on iOS 6, so it cannot be used.)
            if not stream_broken:
                try:
                    pos = _stream_position()
                    if not url_stall_since or pos != url_stall_pos:
                        url_stall_pos = pos
                        url_stall_since = now
                    elif now - url_stall_since >= 6.0 and now - url_started_at >= 10.0:
                        print('[iPod Server] Stream stuck at %.1fs; skipping: %s' % (pos, url_queue[url_index].get('title', '')))
                        stream_broken = True
                except Exception:
                    pass
            if stream_broken:
                _av_start((url_index + 1) % len(url_queue))
                url_last_tick = time.time()
                return

        if playing:
            if url_paused:
                url_paused = False
            try:
                if msg(player, 'playbackState', restype=ctypes.c_long) == 1:
                    msg(player, 'pause')
            except Exception:
                pass
            url_elapsed += max(0.0, now - url_last_tick)
            url_last_tick = now
            if av_is_audio_player:
                try:
                    pos = float(msg(av_player, 'currentTime', restype=ctypes.c_double))
                    if pos > 0:
                        url_last_pos = pos
                except Exception:
                    pass
            return

        # Not playing right now
        url_last_tick = now
        if url_paused:
            url_stall_since = 0.0
            try:
                if msg(player, 'playbackState', restype=ctypes.c_long) == 1:
                    stop_queue()
            except Exception:
                pass
            return

        # Grace period immediately after _av_start
        if now - url_started_at < 1.5:
            return

        finished = False
        dur = url_queue[url_index].get('dur', 0.0)
        if av_is_audio_player:
            try:
                pos = float(msg(av_player, 'currentTime', restype=ctypes.c_double))
            except Exception:
                pos = 0.0
            if pos < 0.5 and (url_last_pos > 0.5 or (now - url_started_at) >= 1.5):
                finished = True
            elif dur > 0 and url_last_pos >= dur - 1.5:
                finished = True
            else:
                # Paused externally mid-track (e.g. Bluetooth speaker powered off)
                url_paused = True
                return
        else:
            if dur > 0 and url_elapsed >= dur - 1.0:
                finished = True
            elif url_elapsed > 3.0:
                finished = True
            elif (now - url_started_at) > 8.0 and url_elapsed < 0.5:
                print('[iPod Server] Skipping stalled stream: %s' % url_queue[url_index].get('title', ''))
                finished = True

        if finished:
            if repeat_mode == 'one':
                _av_start(url_index)
            elif repeat_mode == 'all':
                _av_start((url_index + 1) % len(url_queue))
            else:
                if url_index + 1 < len(url_queue):
                    _av_start(url_index + 1)
                else:
                    url_paused = True
    finally:
        player_lock.release()

def stop_queue():
    global url_mode, user_paused
    player_lock.acquire()
    try:
        _av_stop_current()
        url_mode = False
        user_paused = False
    finally:
        player_lock.release()

def set_shuffle_mode(mode_str):
    global shuffle_enabled, url_queue, url_index
    player_lock.acquire()
    try:
        m = str(mode_str or '').lower().strip()
        if m in ('on', 'true', '1'):
            shuffle_enabled = True
        elif m in ('off', 'false', '0'):
            shuffle_enabled = False
        else:
            shuffle_enabled = not shuffle_enabled

        apply_modes_to_ipod()

        if url_mode and url_queue:
            cur = url_queue[url_index]
            base = url_base_queue if url_base_queue else list(url_queue)
            if shuffle_enabled:
                rest = [x for x in base if x.get('loc') != cur.get('loc')]
                random.shuffle(rest)
                url_queue = [cur] + rest
                url_index = 0
            else:
                url_queue = list(base)
                for idx, x in enumerate(url_queue):
                    if x.get('loc') == cur.get('loc'):
                        url_index = idx
                        break
        return shuffle_enabled
    finally:
        player_lock.release()

def set_repeat_mode(mode_str):
    global repeat_mode
    player_lock.acquire()
    try:
        m = str(mode_str or '').lower().strip()
        if m in ('all', 'repeat'):
            repeat_mode = 'all'
        elif m in ('one', 'once', 'repeat_one', 'repeat_once', '1'):
            repeat_mode = 'one'
        elif m in ('off', 'none', 'false', '0'):
            repeat_mode = 'off'
        else:
            if repeat_mode == 'all':
                repeat_mode = 'one'
            elif repeat_mode == 'one':
                repeat_mode = 'off'
            else:
                repeat_mode = 'all'
        apply_modes_to_ipod()
        return repeat_mode
    finally:
        player_lock.release()

def play_by_playlist(pl_name):
    global current_playlist_name, user_paused, batcave_fallback_from
    player_lock.acquire()
    try:
        pl_utf8 = to_utf8(pl_name)
        batcave_fallback_from = None
        if pl_utf8 == 'Telegram':
            tg_items = telegram_audio_items()
            if not tg_items:
                return False, "No Telegram tracks found"
            return play_queue(tg_items, start=0, mix_local=False, shuffle=shuffle_enabled, playlist_name='Telegram')
        if pl_utf8 == 'Telegram + Local':
            lq_items = local_quran_items()
            if len(lq_items) > 120:
                lq_items = random.sample(lq_items, 120)
            return play_queue(lq_items, start=0, mix_local=False, shuffle=shuffle_enabled,
                              playlist_name='Telegram + Local', mix_batcave=True, batcave_category='quran',
                              batcave_max=BATCAVE_MIX_LIMIT)
        if pl_utf8 in ('Batcave All', 'Batcave Quran', 'Batcave Music'):
            cat = 'quran' if pl_utf8 == 'Batcave Quran' else ('music' if pl_utf8 == 'Batcave Music' else 'all')
            bc_items = get_batcave_items(cat, limit=0 if cat == 'quran' else 250, shuffle_sample=True)
            if bc_items:
                return play_queue(bc_items, start=0, mix_local=False, shuffle=shuffle_enabled, playlist_name=pl_utf8)
            # Batcave is currently offline: never stop — fall back to local and remember desired playlist
            batcave_fallback_from = pl_utf8
            tg_items = telegram_audio_items()
            return play_queue(tg_items, start=0, mix_local=True, shuffle=shuffle_enabled, local_max=40,
                              playlist_name='Telegram + Local')

        db_items = db_playlist_file_items(pl_name)
        if len(db_items) > 0:
            return play_queue(db_items, start=0, mix_local=False, shuffle=shuffle_enabled, playlist_name=pl_utf8)

        stop_queue()
        pred = msg(pred_cls, 'predicateWithValue:forProperty:',
                   to_ns(pl_utf8), to_ns('name'),
                   argtypes=[ctypes.c_void_p, ctypes.c_void_p])
        pl_query = msg(query_cls, 'playlistsQuery')
        msg(pl_query, 'addFilterPredicate:', pred, argtypes=[ctypes.c_void_p])
        items = msg(pl_query, 'items')
        mp_count = msg(items, 'count', restype=ctypes.c_ulong) if items else 0
        if mp_count == 0:
            return False, "Playlist empty or not found"

        msg(player, 'setQueueWithQuery:', pl_query, argtypes=[ctypes.c_void_p])
        apply_modes_to_ipod()
        msg(player, 'play')
        pump_runloop(0.1)
        current_playlist_name = pl_utf8
        user_paused = False
        return True, "Playing playlist %s (%d tracks)" % (pl_utf8, mp_count)
    except Exception:
        e = sys.exc_info()[1]
        return False, str(e)
    finally:
        player_lock.release()

def play_by_track_id(track_id, pl_name=None):
    global user_paused, current_playlist_name
    player_lock.acquire()
    try:
        tid_str = to_utf8(track_id).strip()
        pl_utf8 = to_utf8(pl_name).strip() if pl_name else ''
        if not tid_str:
            return False, "No track specified"

        # Resolve human-readable track label / title / search query if not a raw ID
        is_raw_id = tid_str.startswith('tg:') or tid_str.startswith('bc:')
        if not is_raw_id:
            try:
                int(tid_str)
                is_raw_id = True
            except Exception:
                is_raw_id = False

        if not is_raw_id:
            search_pl = pl_utf8 or current_playlist_name or 'Telegram + Local'
            named = get_playlist_named_tracks(search_pl)
            matched = None
            for entry in named:
                if entry['label'] == tid_str or entry['title'] == tid_str:
                    matched = entry
                    break
            if not matched:
                all_named = get_playlist_named_tracks(None)
                for entry in all_named:
                    if entry['label'] == tid_str or entry['title'] == tid_str:
                        matched = entry
                        break
                # Substring search fallback (case-insensitive)
                if not matched:
                    q_low = tid_str.lower()
                    for entry in named:
                        if q_low in entry['label'].lower() or q_low in entry['title'].lower() or q_low in entry['artist'].lower():
                            matched = entry
                            break
                if not matched:
                    q_low = tid_str.lower()
                    for entry in all_named:
                        if q_low in entry['label'].lower() or q_low in entry['title'].lower() or q_low in entry['artist'].lower():
                            matched = entry
                            break
            if not matched:
                return False, "Track not found: %s" % tid_str
            tid_str = matched['id']

        if tid_str.startswith('bc:'):
            batcave_lock.acquire()
            try:
                bc_item = batcave_by_id.get(tid_str)
            finally:
                batcave_lock.release()
            if not bc_item or not batcave_online:
                return False, "Batcave track unavailable (Batcave offline)"
            cat = 'quran' if pl_utf8 == 'Batcave Quran' else ('music' if pl_utf8 == 'Batcave Music' else 'all')
            rest_bc = [x for x in get_batcave_items(cat, limit=0 if cat == 'quran' else 200, shuffle_sample=True) if x.get('id') != tid_str]
            target_pl = pl_utf8 if pl_utf8 in ('Batcave All', 'Batcave Quran', 'Batcave Music') else 'Batcave All'
            return play_queue([bc_item] + rest_bc, start=0, mix_local=False, shuffle=shuffle_enabled,
                              playlist_name=target_pl, keep_start=True)

        if tid_str.startswith('tg:'):
            fname = tid_str[3:]
            tg_items = telegram_audio_items()
            start_idx = 0
            for idx, x in enumerate(tg_items):
                if x['loc'] == fname or x['id'] == tid_str:
                    start_idx = idx
                    break
            mix = (pl_utf8 == 'Telegram + Local') or (not pl_utf8 and current_playlist_name == 'Telegram + Local')
            target_pl = 'Telegram + Local' if mix else 'Telegram'
            return play_queue(tg_items, start=start_idx, mix_local=mix, shuffle=shuffle_enabled,
                              local_max=40 if mix else 0, playlist_name=target_pl, keep_start=True)

        tid_int = int(tid_str)
        if pl_utf8 and pl_utf8 not in ('Telegram', 'Telegram + Local'):
            db_items = db_playlist_file_items(pl_utf8)
            for idx, x in enumerate(db_items):
                if x['id'] == str(tid_int):
                    return play_queue(db_items, start=idx, mix_local=False, shuffle=shuffle_enabled,
                                      playlist_name=pl_utf8, keep_start=True)

        # Fallback: find the track in SQLite and queue it with the active playlist or local library
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT ie.title, bl.path, ie.location, ia.item_artist "
                  "FROM item_extra ie "
                  "JOIN item i ON ie.item_pid=i.item_pid "
                  "LEFT JOIN base_location bl ON i.base_location_id=bl.base_location_id "
                  "LEFT JOIN item_artist ia ON i.item_artist_pid=ia.item_artist_pid "
                  "WHERE ie.item_pid=? LIMIT 1", (tid_int,))
        row = c.fetchone()
        conn.close()
        if row and row[2]:
            full = '/var/mobile/Media/' + (row[1] or '') + '/' + row[2]
            if os.path.exists(full):
                t = to_utf8(row[0] or 'Unknown Title')
                a = to_utf8(row[3] or pl_utf8 or 'Local Library')
                target_item = {'id': str(tid_int), 'title': t, 'artist': a, 'loc': full, 'dur': 0.0}
                all_loc = local_library_items()
                rest_loc = [x for x in all_loc if x['id'] != str(tid_int)]
                if len(rest_loc) > 60:
                    rest_loc = random.sample(rest_loc, 60)
                return play_queue([target_item] + rest_loc,
                                  start=0, mix_local=False, shuffle=shuffle_enabled,
                                  playlist_name=pl_utf8 or current_playlist_name or 'Local Library', keep_start=True)
        return False, "Track not found"
    except Exception:
        e = sys.exc_info()[1]
        return False, str(e)
    finally:
        player_lock.release()

def modify_playlist_subproc(action, pl_name, track_id):
    import subprocess
    script = """
import sqlite3, struct, sys, time

action = sys.argv[1]
pl_name = sys.argv[2].decode('utf-8')
tid = int(sys.argv[3])

conn = sqlite3.connect('/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb')
conn.text_factory = unicode
c = conn.cursor()
c.execute("SELECT container_pid FROM container WHERE name=? LIMIT 1", (pl_name,))
crow = c.fetchone()
if not crow:
    print "ERROR: Playlist not found"
    sys.exit(1)
cpid = crow[0]

c.execute("SELECT item_pid_data FROM container_items WHERE container_pid=?", (cpid,))
r = c.fetchone()
pids = []
if r and r[0]:
    pids = list(struct.unpack("<%dq" % (len(r[0]) / 8), r[0]))

if action == 'add':
    if tid not in pids:
        pids.append(tid)
        new_blob = struct.pack("<%dq" % len(pids), *pids)
        c.execute("INSERT OR REPLACE INTO container_items (container_pid, item_pid_data) VALUES (?, ?)", (cpid, sqlite3.Binary(new_blob)))
        c.execute("UPDATE container SET date_modified=? WHERE container_pid=?", (int(time.time()), cpid))
        conn.commit()
    print "OK: Total tracks: %d" % len(pids)
elif action == 'remove':
    if tid in pids:
        pids.remove(tid)
        new_blob = struct.pack("<%dq" % len(pids), *pids) if len(pids) > 0 else ""
        c.execute("INSERT OR REPLACE INTO container_items (container_pid, item_pid_data) VALUES (?, ?)", (cpid, sqlite3.Binary(new_blob)))
        c.execute("UPDATE container SET date_modified=? WHERE container_pid=?", (int(time.time()), cpid))
        conn.commit()
        print "OK: Remaining: %d" % len(pids)
    else:
        print "ERROR: Track not in playlist"
        sys.exit(1)
conn.close()
"""
    try:
        p = subprocess.Popen(
            ["/usr/bin/python", "-c", script, action, pl_name.encode('utf-8'), str(track_id)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        out, err = p.communicate()
        out = out.strip()
        if p.returncode == 0 and out.startswith("OK:"):
            return True, out[4:]
        else:
            return False, out if out else (err.strip() if err else "Unknown error")
    except Exception:
        e = sys.exc_info()[1]
        return False, str(e)

def add_track_to_playlist(pl_name, track_id):
    invalidate_tracks_cache()
    return modify_playlist_subproc('add', pl_name, track_id)

def remove_track_from_playlist(pl_name, track_id):
    invalidate_tracks_cache()
    return modify_playlist_subproc('remove', pl_name, track_id)

# ----------------- HTTP SERVER -----------------
class ReusableHTTPServer(SocketServer.ThreadingMixIn, BaseHTTPServer.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True

class iPodHandler(BaseHTTPServer.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json_str(self, body, code=200):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_POST(self):
        pool_cls = objc.objc_getClass('NSAutoreleasePool')
        pool = msg(pool_cls, 'alloc')
        msg(pool, 'init')
        try:
            parsed = urlparse.urlparse(self.path)
            path = parsed.path

            if path == '/upload':
                content_len = int(self.headers.getheader('content-length', 0))
                environ = {
                    'REQUEST_METHOD': 'POST',
                    'CONTENT_TYPE': self.headers.getheader('content-type', ''),
                    'CONTENT_LENGTH': str(content_len)
                }
                form = cgi.FieldStorage(fp=self.rfile, environ=environ)
                if 'file' not in form:
                    self.send_json_str('{"status": "error", "message": "No file parameter"}', 400)
                    return
                file_item = form['file']
                pl_item = form.getvalue('playlist', '')
                
                filename = getattr(file_item, 'filename', '') or 'uploaded_track.mp3'
                filename = os.path.basename(filename)
                file_bytes = file_item.value
                if not file_bytes or len(file_bytes) < 128:
                    self.send_json_str('{"status": "error", "message": "Invalid or unplayable audio file"}', 400)
                    return

                # Save to F00
                fdir = "/var/mobile/Media/iTunes_Control/Music/F00"
                if not os.path.exists(fdir):
                    os.makedirs(fdir)
                import string
                rand_code = "".join(random.choice(string.ascii_uppercase) for _ in range(4))
                ext = os.path.splitext(filename)[1].lower() or ".mp3"
                disk_filename = rand_code + ext
                disk_path = os.path.join(fdir, disk_filename)

                f = open(disk_path, "wb")
                try:
                    f.write(file_bytes)
                finally:
                    f.close()
                os.chmod(disk_path, int('666', 8))

                ok, audio_dur = _validate_audio_file(disk_path)
                if not ok:
                    try:
                        os.remove(disk_path)
                    except Exception:
                        pass
                    self.send_json_str('{"status": "error", "message": "Invalid or unplayable audio file"}', 400)
                    return

                # Also save to TelegramAudio if uploaded to Telegram playlist
                clean_title = os.path.splitext(filename)[0]
                if pl_item == 'Telegram':
                    if not os.path.exists(AUDIO_DIR):
                        os.makedirs(AUDIO_DIR)
                    tg_dest = os.path.join(AUDIO_DIR, 'tg_upload_' + disk_filename)
                    f2 = open(tg_dest, "wb")
                    try:
                        f2.write(file_bytes)
                    finally:
                        f2.close()
                    os.chmod(tg_dest, int('666', 8))
                    save_telegram_meta_entry('tg_upload_' + disk_filename, clean_title, 'Uploaded', int(audio_dur))

                # Update SQLite database via subproc helper
                import subprocess
                code = """
import sqlite3, random, struct, sys, time

item_pid = random.randint(1000000000000000000, 8000000000000000000)
title = sys.argv[1].decode('utf-8')
location = sys.argv[2]
size = int(sys.argv[3])
pl_name = sys.argv[4].decode('utf-8') if len(sys.argv) > 4 else ""
now_ts = int(time.time())

conn = sqlite3.connect('/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb')
conn.text_factory = unicode
c = conn.cursor()

c.execute("SELECT base_location_id FROM base_location WHERE path LIKE '%F00%' LIMIT 1")
brow = c.fetchone()
base_loc_id = brow[0] if brow else 0

c.execute("INSERT INTO item (item_pid, media_type, base_location_id, location_kind_id) VALUES (?, ?, ?, ?)",
          (item_pid, 8, base_loc_id, 7586312160907434959))

c.execute("INSERT INTO item_extra (item_pid, title, location, date_created, date_modified, file_size) VALUES (?, ?, ?, ?, ?, ?)",
          (item_pid, title, location, now_ts, now_ts, size))

if pl_name:
    c.execute("SELECT container_pid FROM container WHERE name=? LIMIT 1", (pl_name,))
    crow = c.fetchone()
    if crow:
        cpid = crow[0]
        c.execute("SELECT item_pid_data FROM container_items WHERE container_pid=?", (cpid,))
        r = c.fetchone()
        pids = []
        if r and r[0]:
            pids = list(struct.unpack("<%dq" % (len(r[0]) / 8), r[0]))
        pids.append(item_pid)
        new_blob = struct.pack("<%dq" % len(pids), *pids)
        c.execute("INSERT OR REPLACE INTO container_items (container_pid, item_pid_data) VALUES (?, ?)", (cpid, sqlite3.Binary(new_blob)))
        c.execute("UPDATE container SET date_modified=? WHERE container_pid=?", (now_ts, cpid))

conn.commit()
conn.close()
print "SUCCESS"
"""
                title_bytes = clean_title.encode('utf-8') if isinstance(clean_title, unicode) else clean_title
                args = ["/usr/bin/python", "-c", code, title_bytes, disk_filename, str(len(file_bytes))]
                if pl_item:
                    args.append(pl_item)
                p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                out, err = p.communicate()
                invalidate_tracks_cache()

                self.send_json_str('{"status": "ok", "message": "Uploaded %s successfully"}' % json_escape(clean_title))
            elif path == '/put':
                qparams = cgi.parse_qs(parsed.query) if parsed.query else {}
                name = os.path.basename(urllib.unquote(qparams.get('name', [''])[0]))
                if not name or not name.lower().endswith(('.mp3', '.m4a', '.tsv', '.txt')):
                    self.send_json_str('{"status": "error", "message": "bad name"}', 400)
                    return
                if not os.path.exists(AUDIO_DIR):
                    os.makedirs(AUDIO_DIR)
                    os.chmod(AUDIO_DIR, int('777', 8))
                remaining = int(self.headers.getheader('content-length', 0))
                dest = os.path.join(AUDIO_DIR, name)
                f = open(dest, 'wb')
                try:
                    while remaining > 0:
                        chunk = self.rfile.read(min(65536, remaining))
                        if not chunk:
                            break
                        f.write(chunk)
                        remaining -= len(chunk)
                finally:
                    f.close()
                os.chmod(dest, int('666', 8))
                title_p = urllib.unquote(qparams.get('title', [''])[0])
                artist_p = urllib.unquote(qparams.get('artist', ['Telegram'])[0])
                dur_p = urllib.unquote(qparams.get('dur', ['0'])[0])
                if title_p and name.lower().endswith(('.mp3', '.m4a')):
                    save_telegram_meta_entry(name, title_p, artist_p, dur_p)
                invalidate_tracks_cache()
                self.send_json_str('{"status": "ok", "message": "saved %s"}' % json_escape(name))
            else:
                self.send_json_str('{"error": "not found"}', 404)
        except Exception:
            e = sys.exc_info()[1]
            print('[iPod Server] do_POST Exception:\n%s' % traceback.format_exc())
            self.send_json_str('{"error": "%s"}' % json_escape(str(e)), 500)
        finally:
            msg(pool, 'release')

    def do_GET(self):
        global user_paused, current_playlist_name
        pool_cls = objc.objc_getClass('NSAutoreleasePool')
        pool = msg(pool_cls, 'alloc')
        msg(pool, 'init')

        try:
            parsed = urlparse.urlparse(self.path)
            path = parsed.path
            query = cgi.parse_qs(parsed.query) if parsed.query else {}

            if path == '/shuffle':
                mode_arg = query.get('mode', query.get('state', ['toggle']))[0]
                new_sh = set_shuffle_mode(mode_arg)
                self.send_json_str('{"status": "ok", "shuffle": %s}' % ('true' if new_sh else 'false'))
                return

            elif path == '/repeat':
                mode_arg = query.get('mode', query.get('state', ['cycle']))[0]
                new_rp = set_repeat_mode(mode_arg)
                self.send_json_str('{"status": "ok", "repeat": "%s"}' % new_rp)
                return

            elif url_mode and path in ('/play', '/pause', '/toggle', '/next', '/prev'):
                self.send_json_str('{"status": "ok", "action": "%s"}' % url_control(path))
                return

            elif url_mode and (path == '/status' or path == '/'):
                player_lock.acquire()
                try:
                    url_tick()
                    if not url_mode:
                        # url_tick exited url_mode because iPodMusicPlayer took over
                        pass
                    else:
                        cur = url_queue[url_index] if url_queue else {'title': 'None', 'artist': 'Telegram'}
                        actual_playing = _av_is_actually_playing() or (not url_paused and (time.time() - url_started_at < 1.5))
                        st_str = 'playing' if actual_playing else 'paused'
                        art_str = cur.get('artist') or 'Telegram'
                        pl_str = url_playlist_name or 'Telegram'
                        self.send_json_str('{"state": "%s", "title": "%s", "artist": "%s", "album": "%d/%d", "volume": %d, "current_track_id": "%s", "playlist": "%s", "shuffle": %s, "repeat": "%s", "batcave_online": %s}' % (
                            st_str, json_escape(cur.get('title', '')), json_escape(art_str),
                            url_index + 1, len(url_queue), get_volume(),
                            json_escape(cur.get('id', 'q%d' % url_index)),
                            json_escape(pl_str),
                            'true' if shuffle_enabled else 'false',
                            repeat_mode,
                            'true' if batcave_online else 'false'))
                        return
                finally:
                    player_lock.release()

            if path == '/play':
                player_lock.acquire()
                try:
                    user_paused = False
                    ensure_queue()
                    msg(player, 'play')
                    pump_runloop(0.1)
                finally:
                    player_lock.release()
                self.send_json_str('{"status": "ok", "action": "play"}')

            elif path == '/pause':
                player_lock.acquire()
                try:
                    user_paused = True
                    msg(player, 'pause')
                    pump_runloop(0.1)
                finally:
                    player_lock.release()
                self.send_json_str('{"status": "ok", "action": "pause"}')

            elif path == '/toggle':
                player_lock.acquire()
                try:
                    pump_runloop(0.05)
                    state = msg(player, 'playbackState', restype=ctypes.c_long)
                    if state == 1:
                        user_paused = True
                        msg(player, 'pause')
                        pump_runloop(0.1)
                        act = 'paused'
                    else:
                        user_paused = False
                        ensure_queue()
                        msg(player, 'play')
                        pump_runloop(0.1)
                        act = 'playing'
                finally:
                    player_lock.release()
                self.send_json_str('{"status": "ok", "action": "%s"}' % act)

            elif path == '/next':
                player_lock.acquire()
                try:
                    user_paused = False
                    msg(player, 'skipToNextItem')
                    pump_runloop(0.1)
                finally:
                    player_lock.release()
                self.send_json_str('{"status": "ok", "action": "next"}')

            elif path == '/prev':
                player_lock.acquire()
                try:
                    user_paused = False
                    msg(player, 'skipToPreviousItem')
                    pump_runloop(0.1)
                finally:
                    player_lock.release()
                self.send_json_str('{"status": "ok", "action": "prev"}')

            elif path == '/volume':
                lvl = query.get('level', [''])[0]
                if lvl:
                    set_volume(lvl)
                self.send_json_str('{"status": "ok", "volume": %d}' % get_volume())

            elif path == '/playlists':
                pls = list_playlists()
                items_str = []
                for p in pls:
                    items_str.append('{"id": "%s", "name": "%s", "count": %d}' % (
                        p['pid'], json_escape(p['name']), p['count']
                    ))
                body = '{"status": "ok", "playlists": [%s]}' % (",".join(items_str))
                self.send_json_str(body)

            elif path == '/playlist_tracks_map':
                self.send_json_str(get_playlist_tracks_map_json())

            elif path == '/track_names':
                pl_name = query.get('playlist', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                named = get_playlist_named_tracks(pl_name if pl_name else None)
                labels_str = ','.join('"%s"' % json_escape(x['label']) for x in named)
                body = '{"status": "ok", "playlist": "%s", "count": %d, "tracks": [%s]}' % (
                    json_escape(pl_name or 'All'), len(named), labels_str
                )
                self.send_json_str(body)

            elif path == '/tracks':
                pl_name = query.get('playlist', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                tracks = list_tracks(pl_name if pl_name else None)
                items_str = []
                for t in tracks:
                    items_str.append('{"id": "%s", "title": "%s", "artist": "%s", "duration": %d}' % (
                        json_escape(t['id']), json_escape(t['title']), json_escape(t['artist']), t['duration']
                    ))
                body = '{"status": "ok", "tracks": [%s]}' % (",".join(items_str))
                self.send_json_str(body)

            elif path == '/play_playlist':
                pl_name = query.get('name', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                ok, message = play_by_playlist(pl_name)
                self.send_json_str('{"status": "%s", "message": "%s"}' % (
                    "ok" if ok else "error", json_escape(message)
                ))

            elif path == '/play_queue':
                try:
                    items = []
                    for rec in query.get('q', [''])[0].split(';'):
                        if rec:
                            parts = [urllib.unquote(x) for x in rec.split(',')]
                            if len(parts) >= 2 and parts[0] and parts[1]:
                                bname = os.path.basename(parts[1])
                                if bname.lower().endswith(('.mp3', '.m4a')) and not parts[0].startswith('Neinaa '):
                                    save_telegram_meta_entry(bname, parts[0], 'Telegram', parts[2] if len(parts) > 2 else 0)
                            items.append(parts)
                    start_i = int(query.get('start', ['0'])[0])
                    mix = query.get('local', ['0'])[0] == '1'
                    shuf_param = query.get('shuffle', [None])[0]
                    shuf = (shuf_param == '1') if shuf_param is not None else None
                    lmax = int(query.get('localmax', ['0'])[0])
                    pl_label = 'Telegram + Local' if mix else 'Telegram'
                    ok, message = play_queue(items, start_i, mix, shuf, lmax, playlist_name=pl_label)
                except Exception:
                    e = sys.exc_info()[1]
                    ok, message = False, str(e)
                self.send_json_str('{"status": "%s", "message": "%s"}' % (
                    "ok" if ok else "error", json_escape(message)))

            elif path == '/stop_queue':
                stop_queue()
                self.send_json_str('{"status": "ok", "action": "stop_queue"}')

            elif path == '/play_track':
                track_id = query.get('id', query.get('title', ['']))[0]
                if track_id:
                    try:
                        track_id = urllib.unquote(track_id).decode('utf-8')
                    except Exception:
                        track_id = urllib.unquote(track_id)
                pl_name = query.get('playlist', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                ok, message = play_by_track_id(track_id, pl_name if pl_name else None)
                self.send_json_str('{"status": "%s", "message": "%s"}' % (
                    "ok" if ok else "error", json_escape(message)
                ))

            elif path == '/add_to_playlist':
                pl_name = query.get('playlist', [''])[0]
                track_id = query.get('track_id', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                ok, message = add_track_to_playlist(pl_name, track_id)
                self.send_json_str('{"status": "%s", "message": "%s"}' % (
                    "ok" if ok else "error", json_escape(message)
                ))

            elif path == '/remove_from_playlist':
                pl_name = query.get('playlist', [''])[0]
                track_id = query.get('track_id', [''])[0]
                if pl_name:
                    try:
                        pl_name = urllib.unquote(pl_name).decode('utf-8')
                    except Exception:
                        pl_name = urllib.unquote(pl_name)
                ok, message = remove_track_from_playlist(pl_name, track_id)
                self.send_json_str('{"status": "%s", "message": "%s"}' % (
                    "ok" if ok else "error", json_escape(message)
                ))

            elif path == '/status' or path == '/':
                player_lock.acquire()
                try:
                    pump_runloop(0.05)
                    state_code = msg(player, 'playbackState', restype=ctypes.c_long)
                    state_str = 'playing' if state_code == 1 else ('paused' if state_code == 2 else 'paused')
                    
                    title = ''
                    artist = ''
                    album = ''
                    cur_pid = 0
                    item = msg(player, 'nowPlayingItem')
                    if item:
                        title = to_py(msg(item, 'valueForProperty:', to_ns('title'), argtypes=[ctypes.c_void_p]))
                        artist = to_py(msg(item, 'valueForProperty:', to_ns('artist'), argtypes=[ctypes.c_void_p]))
                        album = to_py(msg(item, 'valueForProperty:', to_ns('albumTitle'), argtypes=[ctypes.c_void_p]))
                        pid_num = msg(item, 'valueForProperty:', to_ns('persistentID'), argtypes=[ctypes.c_void_p])
                        if pid_num:
                            u64 = msg(pid_num, 'unsignedLongLongValue', restype=ctypes.c_ulonglong)
                            cur_pid = ctypes.c_longlong(u64).value
                finally:
                    player_lock.release()

                body = '{"state": "%s", "title": "%s", "artist": "%s", "album": "%s", "volume": %d, "current_track_id": "%s", "playlist": "%s", "shuffle": %s, "repeat": "%s", "batcave_online": %s}' % (
                    state_str, json_escape(title), json_escape(artist), json_escape(album),
                    get_volume(), str(cur_pid), json_escape(current_playlist_name),
                    'true' if shuffle_enabled else 'false',
                    repeat_mode,
                    'true' if batcave_online else 'false'
                )
                self.send_json_str(body)
            else:
                self.send_json_str('{"error": "not found"}', 404)
        except Exception:
            e = sys.exc_info()[1]
            print('[iPod Server] do_GET Exception:\n%s' % traceback.format_exc())
            self.send_json_str('{"error": "%s"}' % json_escape(str(e)), 500)
        finally:
            msg(pool, 'release')

def run_server():
    print('[iPod Server] Starting iPod Music REST API Server on port %d...' % HTTP_PORT)
    init_audio_session()
    ensure_queue()
    set_volume(DEFAULT_VOLUME_PCT)

    # Quick initial Batcave check (never blocks >1.5s if Batcave is off)
    if _batcave_is_reachable(timeout=1.5):
        _batcave_fetch_catalog(timeout=5.0)

    watcher = threading.Thread(target=batcave_watcher_loop)
    watcher.setDaemon(True)
    watcher.start()

    lq_items = local_quran_items()
    if lq_items or batcave_online:
        if len(lq_items) > 120:
            lq_items = random.sample(lq_items, 120)
        # Start with Local Quran + Batcave Quran mixed (never songs)
        play_queue(lq_items, start=0, mix_local=False, shuffle=True,
                   playlist_name='Telegram + Local', mix_batcave=True, batcave_category='quran',
                   batcave_max=BATCAVE_MIX_LIMIT)
    else:
        msg(player, 'play')
        pump_runloop(0.2)

    server = ReusableHTTPServer(('0.0.0.0', HTTP_PORT), iPodHandler)
    server.timeout = 1.0
    last_route_check = 0.0

    while True:
        server.handle_request()
        
        # Periodic watchdog
        pool_cls = objc.objc_getClass('NSAutoreleasePool')
        pool = msg(pool_cls, 'alloc')
        msg(pool, 'init')
        try:
            now = time.time()
            if now - last_route_check >= 5.0:
                route_watchdog()
                last_route_check = now
            pump_runloop(0.05)
            if url_mode:
                url_tick()
            elif not user_paused and repeat_mode != 'off':
                player_lock.acquire()
                try:
                    state_code = msg(player, 'playbackState', restype=ctypes.c_long)
                    if state_code != 1:
                        ensure_queue()
                        msg(player, 'play')
                        pump_runloop(0.05)
                finally:
                    player_lock.release()
        except Exception:
            pass
        msg(pool, 'release')

if __name__ == '__main__':
    run_server()
