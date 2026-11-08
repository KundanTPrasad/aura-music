"""
AURA // Flask backend v2
  GET /                         frontend (served from ./static only)
  GET /api/health               liveness + cache stats
  GET /api/trending             cached top tracks (stale-while-error)
  GET /api/suggestions?q=       autocomplete + quick song hits
  GET /api/search?q=&limit=     full song search
  GET /api/lyrics/<videoId>     synced lyrics when available
  GET /api/thumbnail/<videoId>  CORS-enabled cover proxy
  GET /api/stream/<videoId>     audio proxy with Range support
  GET /api/prefetch/<videoId>   warm the stream cache (202)

Run:  pip install -r requirements.txt && python server.py
Env:  AURA_HOST (127.0.0.1)  AURA_PORT (5000)  AURA_DEBUG (0)
"""
import os, re, time, logging, threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
import yt_dlp
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
from ytmusicapi import YTMusic

HOST = os.getenv("AURA_HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", os.getenv("AURA_PORT", "5000")))
DEBUG = os.getenv("AURA_DEBUG", "0") == "1"
STATIC = Path(__file__).parent / "static"
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("aura")

app = Flask(__name__, static_folder=str(STATIC), static_url_path="")
CORS(app, resources={r"/api/*": {"origins": "*"}})
ytmusic = YTMusic()
pool = ThreadPoolExecutor(max_workers=4)


class TTLCache:
    """Thread-safe LRU cache with per-entry expiry. get(stale=True) ignores expiry."""
    def __init__(self, ttl, size):
        self.ttl, self.size, self._d, self._lock = ttl, size, OrderedDict(), threading.Lock()

    def get(self, key, stale=False):
        with self._lock:
            hit = self._d.get(key)
            if not hit:
                return None
            ts, val = hit
            if not stale and time.time() - ts > self.ttl:
                return None
            self._d.move_to_end(key)
            return val

    def set(self, key, val):
        with self._lock:
            self._d[key] = (time.time(), val)
            self._d.move_to_end(key)
            while len(self._d) > self.size:
                self._d.popitem(last=False)

    def pop(self, key):
        with self._lock:
            self._d.pop(key, None)

    def __len__(self):
        return len(self._d)


streams = TTLCache(3000, 256)
thumbs = TTLCache(86400, 300)
searches = TTLCache(600, 200)
lyrics_cache = TTLCache(86400, 200)
trending = TTLCache(1800, 1)
_extract_locks, _locks_guard = {}, threading.Lock()


def parse_duration(text):
    try:
        parts = [int(p) for p in (text or "0").split(":")]
    except ValueError:
        return 0
    secs = 0
    for p in parts:
        secs = secs * 60 + p
    return secs


def format_tracks(raw):
    out = []
    for it in raw or []:
        vid = it.get("videoId")
        if not vid:
            continue
        cover = ""
        if it.get("thumbnails"):
            cover = it["thumbnails"][-1].get("url", "")
            if "=" in cover:
                cover = cover.split("=")[0] + "=w400-h400-l90-rj"
        text = it.get("duration") or "0:00"
        out.append({
            "videoId": vid,
            "title": it.get("title") or "Unknown title",
            "artist": ", ".join(a.get("name", "") for a in it.get("artists") or []) or "Unknown artist",
            "album": (it.get("album") or {}).get("name") or "Single",
            "duration": parse_duration(text),
            "durationText": text,
            "cover": cover or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "isExplicit": bool(it.get("isExplicit")),
        })
    return out


DEFAULT_TRENDING = [
    {"videoId": "AJtDXIazrMo", "title": "Love Me Like You Do (From \"Fifty Shades Of Grey\")", "artist": "Ellie Goulding", "album": "Fifty Shades Of Grey", "duration": 253, "durationText": "4:13", "cover": "https://i.ytimg.com/vi/AJtDXIazrMo/hqdefault.jpg", "isExplicit": False},
    {"videoId": "KUpwupYjfqw", "title": "Tere Hawaale", "artist": "Pritam, Arijit Singh, Shilpa Rao", "album": "Laal Singh Chaddha", "duration": 346, "durationText": "5:46", "cover": "https://i.ytimg.com/vi/KUpwupYjfqw/hqdefault.jpg", "isExplicit": False},
    {"videoId": "JGwWNGJdvx8", "title": "Shape of You", "artist": "Ed Sheeran", "album": "÷ (Divide)", "duration": 233, "durationText": "3:53", "cover": "https://i.ytimg.com/vi/JGwWNGJdvx8/hqdefault.jpg", "isExplicit": False},
    {"videoId": "BddP6PYo2gs", "title": "Kesariya", "artist": "Pritam, Arijit Singh, Amitabh Bhattacharya", "album": "Brahmastra", "duration": 268, "durationText": "4:28", "cover": "https://i.ytimg.com/vi/BddP6PYo2gs/hqdefault.jpg", "isExplicit": False},
    {"videoId": "4NRXx6U8ABQ", "title": "Blinding Lights", "artist": "The Weeknd", "album": "After Hours", "duration": 200, "durationText": "3:20", "cover": "https://i.ytimg.com/vi/4NRXx6U8ABQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "YaEG2aWJnZ8", "title": "Unstoppable", "artist": "Sia", "album": "This Is Acting", "duration": 217, "durationText": "3:37", "cover": "https://i.ytimg.com/vi/YaEG2aWJnZ8/hqdefault.jpg", "isExplicit": False},
    {"videoId": "VAdGW7QDJUI", "title": "Chaleya", "artist": "Anirudh Ravichander, Arijit Singh, Shilpa Rao", "album": "Jawan", "duration": 200, "durationText": "3:20", "cover": "https://i.ytimg.com/vi/VAdGW7QDJUI/hqdefault.jpg", "isExplicit": False},
    {"videoId": "TUVcZfQe-Kw", "title": "Levitating", "artist": "Dua Lipa", "album": "Future Nostalgia", "duration": 203, "durationText": "3:23", "cover": "https://i.ytimg.com/vi/TUVcZfQe-Kw/hqdefault.jpg", "isExplicit": False},
    {"videoId": "ElZfdU54Cp8", "title": "Apna Bana Le", "artist": "Arijit Singh, Sachin-Jigar", "album": "Bhediya", "duration": 261, "durationText": "4:21", "cover": "https://i.ytimg.com/vi/ElZfdU54Cp8/hqdefault.jpg", "isExplicit": False},
    {"videoId": "Umqb9KENgmk", "title": "Tum Hi Ho", "artist": "Arijit Singh, Mithoon", "album": "Aashiqui 2", "duration": 262, "durationText": "4:22", "cover": "https://i.ytimg.com/vi/Umqb9KENgmk/hqdefault.jpg", "isExplicit": False},
    {"videoId": "7wtfhZwyrcc", "title": "Believer", "artist": "Imagine Dragons", "album": "Evolve", "duration": 204, "durationText": "3:24", "cover": "https://i.ytimg.com/vi/7wtfhZwyrcc/hqdefault.jpg", "isExplicit": False},
    {"videoId": "syFZfO_wfMQ", "title": "Night Changes", "artist": "One Direction", "album": "FOUR", "duration": 226, "durationText": "3:46", "cover": "https://i.ytimg.com/vi/syFZfO_wfMQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "2v8v10ZMCqQ", "title": "Pehle Bhi Main", "artist": "Vishal Mishra, Raj Shekhar", "album": "ANIMAL", "duration": 250, "durationText": "4:10", "cover": "https://i.ytimg.com/vi/2v8v10ZMCqQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "RLzC55ai0eo", "title": "Heeriye", "artist": "Jasleen Royal, Arijit Singh, Dulquer Salmaan", "album": "Heeriye", "duration": 194, "durationText": "3:14", "cover": "https://i.ytimg.com/vi/RLzC55ai0eo/hqdefault.jpg", "isExplicit": False},
    {"videoId": "dqt8Z1k0oWQ", "title": "Starboy", "artist": "The Weeknd ft. Daft Punk", "album": "Starboy", "duration": 230, "durationText": "3:50", "cover": "https://i.ytimg.com/vi/dqt8Z1k0oWQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "GwgJkH9d84g", "title": "Guli Mata", "artist": "Saad Lamjarred, Shreya Ghoshal", "album": "Guli Mata", "duration": 208, "durationText": "3:28", "cover": "https://i.ytimg.com/vi/GwgJkH9d84g/hqdefault.jpg", "isExplicit": False}
]


def get_stream_from_piped(video_id):
    instances = [
        "https://pipedapi.kavin.rocks",
        "https://api.piped.private.coffee",
        "https://pipedapi.drgns.space",
        "https://pa.il.ax"
    ]
    for base in instances:
        try:
            r = requests.get(f"{base}/streams/{video_id}", timeout=5, headers={"User-Agent": UA})
            if r.status_code == 200:
                data = r.json()
                audio_streams = data.get("audioStreams", [])
                if audio_streams:
                    audio_streams.sort(key=lambda x: (1 if "mp4" in x.get("mimeType", "") else 0, x.get("bitrate", 0)), reverse=True)
                    best = audio_streams[0]
                    return {
                        "url": best["url"],
                        "headers": {"User-Agent": UA},
                        "type": best.get("mimeType", "audio/mp4")
                    }
        except Exception:
            continue
    return None


def search_songs_piped(query, limit):
    instances = ["https://pipedapi.kavin.rocks", "https://api.piped.private.coffee"]
    for base in instances:
        try:
            r = requests.get(f"{base}/search", params={"q": query, "filter": "music_songs"}, timeout=5, headers={"User-Agent": UA})
            if r.status_code == 200:
                items = r.json().get("items", [])
                out = []
                for it in items[:limit]:
                    vid = it.get("url", "").replace("/watch?v=", "")
                    if not vid or not VIDEO_ID.match(vid):
                        continue
                    dur = it.get("duration", 0)
                    out.append({
                        "videoId": vid,
                        "title": it.get("title") or "Unknown title",
                        "artist": it.get("uploaderName") or "Unknown artist",
                        "album": "Single",
                        "duration": dur if isinstance(dur, int) else parse_duration(str(dur)),
                        "durationText": str(dur) if isinstance(dur, str) else f"{dur//60}:{dur%60:02d}",
                        "cover": it.get("thumbnail") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        "isExplicit": False
                    })
                if out:
                    return out
        except Exception:
            continue
    return []


def search_songs(query, limit):
    key = (query.lower(), limit)
    hit = searches.get(key)
    if hit is not None:
        return hit
    try:
        raw = ytmusic.search(query, filter="songs", limit=limit)
        tracks = format_tracks(raw)
        if tracks:
            searches.set(key, tracks)
            return tracks
    except Exception as e:
        log.warning("ytmusic search failed: %s", e)

    piped_tracks = search_songs_piped(query, limit)
    if piped_tracks:
        searches.set(key, piped_tracks)
        return piped_tracks

    q = query.lower()
    local = [t for t in DEFAULT_TRENDING if q in t["title"].lower() or q in t["artist"].lower()]
    if local:
        return local
    return []


def err(msg, code):
    return jsonify({"error": msg}), code


@app.after_request
def headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    return resp


@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/api/health")
def health():
    return jsonify(ok=True, streams=len(streams), thumbs=len(thumbs), searches=len(searches))


@app.route("/api/trending")
def api_trending():
    cached = trending.get("t")
    if cached:
        return jsonify(cached)
    try:
        raw = ytmusic.search("Top Global Hits", filter="songs", limit=30)
        tracks = format_tracks(raw)
        if tracks:
            data = {"tracks": tracks, "count": len(tracks)}
            trending.set("t", data)
            return jsonify(data)
    except Exception as e:
        log.warning("ytmusic trending failed: %s", e)

    stale = trending.get("t", stale=True)
    if stale:
        return jsonify({**stale, "stale": True})

    fallback_data = {"tracks": DEFAULT_TRENDING, "count": len(DEFAULT_TRENDING), "fallback": True}
    trending.set("t", fallback_data)
    return jsonify(fallback_data)


@app.route("/api/suggestions")
def api_suggestions():
    q = request.args.get("q", "").strip()[:100]
    if len(q) < 2:
        return jsonify(suggestions=[], songs=[])
    try:
        sugg = pool.submit(ytmusic.get_search_suggestions, q)
        songs = pool.submit(search_songs, q, 4)
        return jsonify(query=q, suggestions=(sugg.result() or [])[:6], songs=songs.result()[:4])
    except Exception as e:
        log.warning("suggestions failed: %s", e)
        return jsonify(suggestions=[], songs=[], error="suggestions unavailable"), 502


@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()[:100]
    if not q:
        return err("Missing query parameter 'q'", 400)
    try:
        limit = max(1, min(int(request.args.get("limit", 20)), 40))
    except ValueError:
        return err("limit must be an integer", 400)
    try:
        tracks = search_songs(q, limit)
        return jsonify(query=q, count=len(tracks), tracks=tracks)
    except Exception as e:
        log.warning("search failed: %s", e)
        return err("Search failed", 502)


@app.route("/api/lyrics/<video_id>")
def api_lyrics(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    hit = lyrics_cache.get(video_id)
    if hit:
        return jsonify(hit)
    result = {"synced": False, "lines": []}
    try:
        browse_id = ytmusic.get_watch_playlist(video_id).get("lyrics")
        data = ytmusic.get_lyrics(browse_id, timestamps=True) if browse_id else None
        body = (data or {}).get("lyrics")
        if isinstance(body, list):
            result = {"synced": True, "lines": [
                {"t": round((getattr(l, "start_time", None) if not isinstance(l, dict) else l.get("start_time", 0)) / 1000, 2),
                 "text": getattr(l, "text", None) if not isinstance(l, dict) else l.get("text", "")}
                for l in body if (getattr(l, "text", None) if not isinstance(l, dict) else l.get("text"))]}
        elif isinstance(body, str):
            result = {"synced": False, "lines": [{"t": 0, "text": s} for s in body.splitlines() if s.strip()]}
    except Exception as e:
        log.info("no lyrics for %s: %s", video_id, e)
    lyrics_cache.set(video_id, result)
    return jsonify(result)


@app.route("/api/thumbnail/<video_id>")
def api_thumbnail(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    hit = thumbs.get(video_id)
    if not hit:
        for url in (f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg", f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"):
            try:
                r = requests.get(url, headers={"User-Agent": UA}, timeout=5)
                if r.status_code == 200 and len(r.content) > 1000:
                    hit = (r.content, r.headers.get("Content-Type", "image/jpeg"))
                    thumbs.set(video_id, hit)
                    break
            except requests.RequestException:
                continue
    if not hit:
        return err("Thumbnail not available", 404)
    return Response(hit[0], mimetype=hit[1], headers={"Cache-Control": "public, max-age=86400"})


def resolve_stream(video_id, force=False):
    """Return {'url','headers','type'} for the best audio-only format, coalescing duplicate extractions."""
    if not force and (hit := streams.get(video_id)):
        return hit
    with _locks_guard:
        lock = _extract_locks.setdefault(video_id, threading.Lock())
    with lock:
        if not force and (hit := streams.get(video_id)):
            return hit
        opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "nocheckcertificate": True,
            "socket_timeout": 10,
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "ios", "mweb", "web"],
                    "player_skip": ["webpage", "configs"],
                }
            },
            "http_headers": {
                "User-Agent": "com.google.android.youtube/19.29.35 (Linux; U; Android 11; en_US) gzip",
                "Accept-Language": "en-US,en;q=0.9",
            }
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if info.get("url"):
                ctype = {"m4a": "audio/mp4", "webm": "audio/webm", "opus": "audio/ogg", "mp3": "audio/mpeg"}.get(info.get("ext"), "audio/mp4")
                val = {"url": info["url"], "headers": info.get("http_headers", {}), "type": ctype}
                streams.set(video_id, val)
                return val
        except Exception as e:
            log.warning("yt-dlp extraction failed for %s: %s", video_id, e)

        piped_val = get_stream_from_piped(video_id)
        if piped_val:
            streams.set(video_id, piped_val)
            return piped_val

        raise RuntimeError(f"no audio stream available for {video_id}")


@app.route("/api/prefetch/<video_id>")
def api_prefetch(video_id):
    if VIDEO_ID.match(video_id) and not streams.get(video_id):
        pool.submit(lambda: _safe(resolve_stream, video_id))
    return "", 202


def _safe(fn, *a):
    try:
        fn(*a)
    except Exception as e:
        log.info("prefetch failed: %s", e)


@app.route("/api/stream/<video_id>", methods=["GET", "HEAD"])
def api_stream(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    upstream = None
    s = None
    for attempt in (0, 1):  # second pass re-extracts once if the cached URL has expired
        try:
            s = resolve_stream(video_id, force=bool(attempt))
            h = {"User-Agent": s["headers"].get("User-Agent") or UA, "Accept": "*/*", "Accept-Encoding": "identity"}
            if request.headers.get("Range"):
                h["Range"] = request.headers["Range"]
            upstream = requests.get(s["url"], headers=h, stream=True, timeout=(6, 25))
            if upstream.status_code in (403, 404, 410) and not attempt:
                upstream.close()
                streams.pop(video_id)
                continue
            upstream.raise_for_status()
            break
        except Exception as e:
            log.warning("stream %s attempt %d failed: %s", video_id, attempt, e)
            streams.pop(video_id)
            if attempt:
                return err("Could not stream this track", 502)

    if not upstream or not s:
        return err("Could not stream this track", 502)

    out = {"Content-Type": upstream.headers.get("Content-Type") or s["type"], "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for k in ("Content-Length", "Content-Range"):
        if k in upstream.headers:
            out[k] = upstream.headers[k]
    status = upstream.status_code if upstream.status_code in (200, 206) else 200
    if request.method == "HEAD":
        upstream.close()
        return Response("", status=status, headers=out)

    def body():
        try:
            for chunk in upstream.iter_content(65536):
                if chunk:
                    yield chunk
        finally:
            upstream.close()

    return Response(body(), status=status, headers=out, direct_passthrough=True)


if __name__ == "__main__":
    print(f"\n>> AURA running at http://{'localhost' if HOST == '127.0.0.1' else HOST}:{PORT}/  (debug={'on' if DEBUG else 'off'})\n")
    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)
