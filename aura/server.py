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


def search_songs(query, limit):
    key = (query.lower(), limit)
    hit = searches.get(key)
    if hit is not None:
        return hit
    tracks = format_tracks(ytmusic.search(query, filter="songs", limit=limit))
    searches.set(key, tracks)
    return tracks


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
        tracks = format_tracks(ytmusic.search("Top Global Hits", filter="songs", limit=30))
        data = {"tracks": tracks, "count": len(tracks)}
        trending.set("t", data)
        return jsonify(data)
    except Exception as e:
        log.warning("trending failed: %s", e)
        stale = trending.get("t", stale=True)
        return jsonify({**stale, "stale": True}) if stale else err("Trending is unavailable right now", 502)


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
        opts = {"format": "bestaudio[ext=m4a]/bestaudio/best", "quiet": True, "no_warnings": True, "skip_download": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
        if not info.get("url"):
            raise RuntimeError("no audio url")
        ctype = {"m4a": "audio/mp4", "webm": "audio/webm", "opus": "audio/ogg", "mp3": "audio/mpeg"}.get(info.get("ext"), "audio/mp4")
        val = {"url": info["url"], "headers": info.get("http_headers", {}), "type": ctype}
        streams.set(video_id, val)
        return val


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
    for attempt in (0, 1):  # second pass re-extracts once if the cached URL has expired
        try:
            s = resolve_stream(video_id, force=bool(attempt))
            h = {"User-Agent": s["headers"].get("User-Agent") or UA, "Accept": "*/*", "Accept-Encoding": "identity"}
            if request.headers.get("Range"):
                h["Range"] = request.headers["Range"]
            upstream = requests.get(s["url"], headers=h, stream=True, timeout=(5, 20))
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
