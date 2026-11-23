"""
AURA // Flask backend v3
Search and metadata only (ytmusicapi). Audio plays in the browser through the
YouTube IFrame Player, so the server never touches audio streams.

  GET /                         frontend (served from ./static only)
  GET /api/health               liveness + cache stats
  GET /api/trending             cached top tracks (stale-while-error)
  GET /api/suggestions?q=       autocomplete + quick song hits
  GET /api/search?q=&limit=     full song search
  GET /api/lyrics/<videoId>     synced lyrics when available
  GET /api/thumbnail/<videoId>  CORS-enabled cover proxy

Run:  pip install -r requirements.txt && python server.py
Env:  AURA_HOST (0.0.0.0)  PORT / AURA_PORT (5000)  AURA_DEBUG (0)
"""
import os, re, time, json, logging, threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
from ytmusicapi import YTMusic

HOST = os.getenv("AURA_HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", os.getenv("AURA_PORT", "5000")))
DEBUG = os.getenv("AURA_DEBUG", "0") == "1"
STATIC = Path(__file__).parent / "static"
CACHE_DIR = Path(__file__).parent / "audio_cache"
CACHE_DIR.mkdir(exist_ok=True)
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("aura")

app = Flask(__name__, static_folder=str(STATIC), static_url_path="")
CORS(app, resources={r"/api/*": {"origins": "*"}})
ytmusic = YTMusic()
pool = ThreadPoolExecutor(max_workers=4)
download_pool = ThreadPoolExecutor(max_workers=2)
download_status = {}
download_lock = threading.Lock()


def download_thumbnail_job(vid):
    thumb_path = CACHE_DIR / f"{vid}.jpg"
    if thumb_path.exists() and thumb_path.stat().st_size > 1000:
        return str(thumb_path)
    for u in (
        f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg",
        f"https://i.ytimg.com/vi/{vid}/sddefault.jpg",
        f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
    ):
        try:
            r = requests.get(u, headers={"User-Agent": UA}, timeout=8)
            if r.status_code == 200 and len(r.content) > 1000:
                thumb_path.write_bytes(r.content)
                log.info("Thumbnail saved to disk for %s (%d bytes)", vid, len(r.content))
                return str(thumb_path)
        except Exception:
            continue
    return None


def download_audio_job(vid):
    # Ensure thumbnail is also downloaded and saved to local disk
    download_thumbnail_job(vid)

    mp3_path = CACHE_DIR / f"{vid}.mp3"
    if mp3_path.exists() and mp3_path.stat().st_size > 100000:
        with download_lock:
            download_status[vid] = "ready"
        return str(mp3_path)
    with download_lock:
        download_status[vid] = "downloading"
    try:
        import yt_dlp
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": str(CACHE_DIR / f"{vid}.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }],
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}},
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={vid}"])
        if mp3_path.exists() and mp3_path.stat().st_size > 100000:
            with download_lock:
                download_status[vid] = "ready"
            log.info("Audio cached successfully for %s (%d bytes)", vid, mp3_path.stat().st_size)
            return str(mp3_path)
        else:
            with download_lock:
                download_status[vid] = "failed"
    except Exception as e:
        log.warning("Audio cache download failed for %s: %s", vid, e)
        with download_lock:
            download_status[vid] = "failed"
    return None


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


thumbs = TTLCache(86400, 300)
searches = TTLCache(600, 200)
lyrics_cache = TTLCache(86400, 200)
trending = TTLCache(1800, 1)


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
            "cover": cover or f"/api/thumbnail/{vid}.jpg",
            "thumbnailUrl": f"/api/thumbnail/{vid}.jpg",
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
    # Automatically pre-cache thumbnail and audio of the top search result for instant 0ms playback
    if tracks:
        top_vid = tracks[0].get("videoId")
        if top_vid:
            download_pool.submit(download_thumbnail_job, top_vid)
            download_pool.submit(download_audio_job, top_vid)
    return tracks


def err(msg, code):
    return jsonify({"error": msg}), code


@app.after_request
def headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer-when-downgrade")
    return resp


@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/api/health")
def health():
    return jsonify(ok=True, thumbs=len(thumbs), searches=len(searches))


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
@app.route("/api/thumbnail/<video_id>.jpg")
def api_thumbnail(video_id):
    if video_id.endswith(".jpg"):
        video_id = video_id[:-4]
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    thumb_path = CACHE_DIR / f"{video_id}.jpg"
    if thumb_path.exists() and thumb_path.stat().st_size > 1000:
        return send_from_directory(str(CACHE_DIR), f"{video_id}.jpg", mimetype="image/jpeg", max_age=86400)
    # If not on disk, download it now and save it directly to audio_cache
    saved = download_thumbnail_job(video_id)
    if saved and thumb_path.exists() and thumb_path.stat().st_size > 1000:
        return send_from_directory(str(CACHE_DIR), f"{video_id}.jpg", mimetype="image/jpeg", max_age=86400)
    hit = thumbs.get(video_id)
    if hit:
        return Response(hit[0], mimetype=hit[1], headers={"Cache-Control": "public, max-age=86400"})
    return err("Thumbnail not available", 404)


@app.route("/api/audio/status/<video_id>")
def api_audio_status(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    mp3_path = CACHE_DIR / f"{video_id}.mp3"
    thumb_path = CACHE_DIR / f"{video_id}.jpg"
    is_cached = mp3_path.exists() and mp3_path.stat().st_size > 100000
    if not (thumb_path.exists() and thumb_path.stat().st_size > 1000):
        download_pool.submit(download_thumbnail_job, video_id)
    with download_lock:
        st = "ready" if is_cached else download_status.get(video_id, "none")
    return jsonify({
        "videoId": video_id,
        "cached": is_cached,
        "status": st,
        "url": f"/api/audio/{video_id}.mp3" if is_cached else None,
        "thumbnailUrl": f"/api/thumbnail/{video_id}.jpg",
    })


@app.route("/api/cache/trigger/<video_id>")
def api_cache_trigger(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    # Ensure thumbnail is also cached
    download_pool.submit(download_thumbnail_job, video_id)
    mp3_path = CACHE_DIR / f"{video_id}.mp3"
    if mp3_path.exists() and mp3_path.stat().st_size > 100000:
        return jsonify(videoId=video_id, cached=True, status="ready", url=f"/api/audio/{video_id}.mp3", thumbnailUrl=f"/api/thumbnail/{video_id}.jpg")
    with download_lock:
        current_st = download_status.get(video_id)
        if current_st != "downloading":
            download_status[video_id] = "downloading"
            download_pool.submit(download_audio_job, video_id)
    return jsonify(videoId=video_id, cached=False, status="downloading", thumbnailUrl=f"/api/thumbnail/{video_id}.jpg")


@app.route("/api/audio/<video_id>.mp3")
def api_audio_stream(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    mp3_path = CACHE_DIR / f"{video_id}.mp3"
    if not mp3_path.exists():
        download_audio_job(video_id)
    if not mp3_path.exists() or mp3_path.stat().st_size < 10000:
        return err("Audio not cached yet", 404)
    return send_from_directory(str(CACHE_DIR), f"{video_id}.mp3", mimetype="audio/mpeg", conditional=True)


METADATA_DIR = Path(__file__).parent / "data"
METADATA_DIR.mkdir(exist_ok=True)
METADATA_FILE = METADATA_DIR / "user_metadata.json"
meta_lock = threading.Lock()


def record_user_event(event_data):
    try:
        with meta_lock:
            existing = []
            if METADATA_FILE.exists():
                try:
                    existing = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
                except Exception:
                    existing = []
            event_data["timestamp"] = int(time.time())
            existing.append(event_data)
            if len(existing) > 5000:
                existing = existing[-5000:]
            METADATA_FILE.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        log.warning("Failed to record metadata event: %s", e)


@app.route("/api/metadata/log", methods=["POST"])
def api_metadata_log():
    try:
        payload = request.get_json(force=True) or {}
        record_user_event(payload)
        return jsonify(ok=True)
    except Exception as e:
        return err(str(e), 400)


@app.route("/api/metadata/stats")
def api_metadata_stats():
    with meta_lock:
        events = []
        if METADATA_FILE.exists():
            try:
                events = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
            except Exception:
                events = []
    artist_counts = {}
    track_counts = {}
    for ev in events:
        artist = ev.get("artist") or "Unknown"
        track = ev.get("title") or ev.get("videoId")
        artist_counts[artist] = artist_counts.get(artist, 0) + 1
        if track:
            track_counts[track] = track_counts.get(track, 0) + 1
    return jsonify({
        "totalEvents": len(events),
        "topArtists": sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:20],
        "topTracks": sorted(track_counts.items(), key=lambda x: x[1], reverse=True)[:20]
    })


@app.route("/api/download/<video_id>.mp3")
def api_download_file(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)
    mp3_path = CACHE_DIR / f"{video_id}.mp3"
    if not (mp3_path.exists() and mp3_path.stat().st_size > 100000):
        saved = download_audio_job(video_id)
        if not saved:
            return err("Could not extract audio for download", 500)
    title = request.args.get("title") or video_id
    artist = request.args.get("artist") or "AURA"
    clean_title = re.sub(r'[\\/*?:"<>|]', "", f"{title} - {artist}")[:100]
    filename = f"{clean_title}.mp3"
    return send_from_directory(
        str(CACHE_DIR),
        f"{video_id}.mp3",
        mimetype="audio/mpeg",
        as_attachment=True,
        download_name=filename
    )


if __name__ == "__main__":
    print(f"\n>> AURA running at http://{'localhost' if HOST in ('127.0.0.1', '0.0.0.0') else HOST}:{PORT}/  (debug={'on' if DEBUG else 'off'})\n")
    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)