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
import os, re, time, json, logging, threading, math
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


def format_ytdlp_tracks(entries, limit=20):
    out = []
    seen = set()
    for it in entries or []:
        if not isinstance(it, dict):
            continue
        vid = it.get("id")
        if not vid or not VIDEO_ID.match(vid) or vid in seen:
            continue
        dur = it.get("duration")
        try:
            dur = int(round(float(dur))) if dur is not None else 0
        except (TypeError, ValueError):
            dur = 0
        # Skip livestreams and long multi-hour compilations when searching songs
        if dur <= 20 or dur > 900:
            continue
        seen.add(vid)
        mins, secs = divmod(dur, 60)
        dur_text = f"{mins}:{secs:02d}"
        cover = ""
        thumbs_list = it.get("thumbnails") or []
        if thumbs_list:
            cover = thumbs_list[-1].get("url", "")
        artist = it.get("artist") or it.get("channel") or it.get("uploader") or "Unknown artist"
        out.append({
            "videoId": vid,
            "title": it.get("title") or "Unknown title",
            "artist": artist,
            "album": it.get("album") or "Single",
            "duration": dur,
            "durationText": dur_text,
            "cover": cover or f"/api/thumbnail/{vid}.jpg",
            "thumbnailUrl": f"/api/thumbnail/{vid}.jpg",
            "isExplicit": False,
        })
        if len(out) >= limit:
            break
    return out


def yt_dlp_search_songs(query, limit):
    try:
        import yt_dlp
        fetch_n = max(limit + 4, 8)
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "ignoreerrors": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{fetch_n}:{query} song", download=False)
        return format_ytdlp_tracks((info or {}).get("entries"), limit=limit)
    except Exception as e:
        log.warning("yt_dlp fallback search failed for %r: %s", query, e)
        return []


def yt_dlp_playlist_tracks(playlist_id, limit=30):
    try:
        import yt_dlp
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "ignoreerrors": True,
            "playlistend": limit + 5,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/playlist?list={playlist_id}", download=False)
        return format_ytdlp_tracks((info or {}).get("entries"), limit=limit)
    except Exception as e:
        log.warning("yt_dlp playlist fallback failed for %s: %s", playlist_id, e)
        return []


def search_songs(query, limit):
    key = (query.lower(), limit)
    hit = searches.get(key)
    if hit:
        return hit

    tracks = []
    # Tier 1: ytmusicapi filtered songs search (thread-safe fresh instance fallback if needed)
    try:
        tracks = format_tracks(ytmusic.search(query, filter="songs", limit=limit))
    except Exception as e:
        log.warning("ytmusic filtered search failed for %r: %s", query, e)

    # Tier 2: ytmusicapi unfiltered search (handles cloud IPs where filter='songs' returns empty)
    if not tracks:
        try:
            raw = ytmusic.search(query, limit=max(limit, 15))
            songs_and_videos = [
                it for it in (raw or [])
                if it.get("videoId") and it.get("resultType") in ("song", "video", None)
            ]
            tracks = format_tracks(songs_and_videos)[:limit]
        except Exception as e:
            log.warning("ytmusic unfiltered search failed for %r: %s", query, e)

    # Tier 3: yt_dlp flat search fallback (works reliably on Render / datacenter IPs)
    if not tracks:
        tracks = yt_dlp_search_songs(query, limit)

    # Only cache non-empty results so failed upstream responses never poison the cache
    if tracks:
        searches.set(key, tracks)
        top_vid = tracks[0].get("videoId")
        if top_vid:
            download_pool.submit(download_thumbnail_job, top_vid)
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


def get_trending_tracks(limit=30):
    cached = trending.get("t")
    if cached and cached.get("tracks"):
        return cached["tracks"][:limit]

    tracks = []
    # Tier 1: ytmusicapi search
    try:
        tracks = format_tracks(ytmusic.search("Top Global Hits", filter="songs", limit=limit))
    except Exception as e:
        log.warning("trending search failed: %s", e)

    # Tier 2: ytmusicapi charts -> playlist
    if not tracks:
        for country in ("IN", "ZZ"):
            try:
                charts = ytmusic.get_charts(country)
                videos = charts.get("videos") or []
                for v in videos:
                    pid = v.get("playlistId")
                    if pid:
                        pl = ytmusic.get_playlist(pid, limit=limit)
                        tracks = format_tracks(pl.get("tracks"))
                        if tracks:
                            break
                if tracks:
                    break
            except Exception as e:
                log.warning("trending charts (%s) failed: %s", country, e)

    # Tier 3: yt_dlp chart playlist / search fallback (works on datacenter IPs)
    if not tracks:
        tracks = yt_dlp_playlist_tracks("PL4fGSI1pDJn6t3TXLGiiJdD-sZbrG3tG0", limit=limit)
    if not tracks:
        tracks = yt_dlp_search_songs("Top Global English Hindi Hits", limit=limit)

    if tracks:
        trending.set("t", {"tracks": tracks, "count": len(tracks)})
    return tracks[:limit]


@app.route("/api/trending")
def api_trending():
    cached = trending.get("t")
    if cached and cached.get("tracks"):
        return jsonify(cached)
    tracks = get_trending_tracks(30)
    if tracks:
        return jsonify({"tracks": tracks, "count": len(tracks)})
    stale = trending.get("t", stale=True)
    if stale and stale.get("tracks"):
        return jsonify({**stale, "stale": True})
    return err("Trending is unavailable right now", 502)


@app.route("/api/suggestions")
def api_suggestions():
    q = request.args.get("q", "").strip()[:100]
    if len(q) < 2:
        return jsonify(suggestions=[], songs=[])
    sugg_future = pool.submit(ytmusic.get_search_suggestions, q)
    songs_future = pool.submit(search_songs, q, 4)
    suggestions = []
    songs = []
    try:
        suggestions = (sugg_future.result(timeout=8) or [])[:6]
    except Exception as e:
        log.warning("suggestions text failed for %r: %s", q, e)
    try:
        songs = (songs_future.result(timeout=10) or [])[:4]
    except Exception as e:
        log.warning("suggestions songs failed for %r: %s", q, e)
    return jsonify(query=q, suggestions=suggestions, songs=songs)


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


recommendations_cache = TTLCache(ttl=45, size=100)


def compute_recommendations(user_id=None, recent_artists=None):
    cache_key = f"{user_id or 'guest'}:{(','.join(recent_artists or []))[:100]}"
    hit = recommendations_cache.get(cache_key)
    if hit is not None:
        return hit

    with meta_lock:
        events = []
        if METADATA_FILE.exists():
            try:
                events = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
            except Exception:
                events = []

    now = int(time.time())

    # 1. Aggregate Community Tracks with recency decay
    track_stats = {}
    for ev in events:
        vid = ev.get("videoId")
        if not vid or not VIDEO_ID.match(vid):
            continue
        ts = ev.get("timestamp") or now
        age_days = max(0.0, (now - ts) / 86400.0)
        recency = math.exp(-0.1 * min(age_days, 60.0))

        act = ev.get("action")
        weight = 3.0 if act == "download" else (2.5 if ev.get("liked") else 1.0)
        score = weight * recency

        if vid not in track_stats:
            dur = ev.get("duration") or 0
            dur_text = ev.get("durationText") or ""
            if not dur_text and dur:
                mins = int(dur) // 60
                secs = int(dur) % 60
                dur_text = f"{mins}:{secs:02d}"
            track_stats[vid] = {
                "videoId": vid,
                "title": ev.get("title") or "Unknown Title",
                "artist": ev.get("artist") or "Unknown Artist",
                "album": ev.get("album") or "Single",
                "duration": dur,
                "durationText": dur_text or "3:30",
                "cover": ev.get("cover") or f"/api/thumbnail/{vid}.jpg",
                "thumbnailUrl": f"/api/thumbnail/{vid}.jpg",
                "score": 0.0,
                "plays": 0,
                "likes": 0,
                "downloads": 0,
            }

        track_stats[vid]["score"] += score
        if act == "download":
            track_stats[vid]["downloads"] += 1
        elif ev.get("liked"):
            track_stats[vid]["likes"] += 1
        else:
            track_stats[vid]["plays"] += 1

    sorted_community = sorted(track_stats.values(), key=lambda x: x["score"], reverse=True)

    # 2. Extract user persona profile
    user_events = []
    if user_id and user_id != "guest":
        user_events = [ev for ev in events if ev.get("userId") == user_id]

    user_top_artists = []
    user_played_vids = set()
    user_track_scores = {}

    if recent_artists:
        for a in recent_artists:
            a_clean = a.strip()
            if a_clean and a_clean not in user_top_artists:
                user_top_artists.append(a_clean)

    if user_events:
        user_artist_weights = {}
        for ev in user_events:
            vid = ev.get("videoId")
            if vid:
                user_played_vids.add(vid)
                weight = 3 if ev.get("action") == "download" else (2 if ev.get("liked") else 1)
                user_track_scores[vid] = user_track_scores.get(vid, 0) + weight
            a = ev.get("artist")
            if a:
                user_artist_weights[a] = user_artist_weights.get(a, 0) + 1
        for a, _ in sorted(user_artist_weights.items(), key=lambda x: x[1], reverse=True):
            if a not in user_top_artists:
                user_top_artists.append(a)

    is_personalized = bool(user_events or user_top_artists)

    # Global trending tracks pool
    global_trending = get_trending_tracks(25)

    # --- BUILD JUMP SECTION (6 tracks) ---
    jump_tracks = []
    jump_vids = set()

    if is_personalized:
        # Step A: Up to 3 user's highest scored / most replayed tracks for quick continuation
        user_sorted_vids = sorted(user_track_scores.keys(), key=lambda v: user_track_scores[v], reverse=True)
        for vid in user_sorted_vids:
            if vid in track_stats and vid not in jump_vids:
                jump_tracks.append(track_stats[vid])
                jump_vids.add(vid)
            if len(jump_tracks) >= 3:
                break

        # Step B: 3 Fresh Discoveries from user's favorite artists that they haven't heard yet
        for tr in sorted_community:
            if tr["videoId"] not in user_played_vids and tr["videoId"] not in jump_vids:
                if any(fav.lower() in tr["artist"].lower() for fav in user_top_artists[:3]):
                    jump_tracks.append(tr)
                    jump_vids.add(tr["videoId"])
                    if len(jump_tracks) >= 6:
                        break

        # If still < 6, query YouTube Music for user's #1 favorite artist to discover fresh songs
        if len(jump_tracks) < 6 and user_top_artists:
            try:
                fresh_results = search_songs(f"{user_top_artists[0]} songs", 8)
                for tr in fresh_results:
                    if tr["videoId"] not in user_played_vids and tr["videoId"] not in jump_vids:
                        jump_tracks.append(tr)
                        jump_vids.add(tr["videoId"])
                        if len(jump_tracks) >= 6:
                            break
            except Exception:
                pass

        # Fill remaining slots with top community or global hits
        for tr in sorted_community + global_trending:
            if tr["videoId"] not in jump_vids:
                jump_tracks.append(tr)
                jump_vids.add(tr["videoId"])
                if len(jump_tracks) >= 6:
                    break
    else:
        # New User flow: Top Community Tracks
        for tr in sorted_community:
            if tr["videoId"] not in jump_vids:
                jump_tracks.append(tr)
                jump_vids.add(tr["videoId"])
                if len(jump_tracks) >= 6:
                    break
        # Fallback to global trending if community has < 6 songs
        for tr in global_trending:
            if tr["videoId"] not in jump_vids:
                jump_tracks.append(tr)
                jump_vids.add(tr["videoId"])
                if len(jump_tracks) >= 6:
                    break

    # --- BUILD TRENDING SECTION (15 tracks) ---
    trending_tracks = []
    trending_vids = set()

    if is_personalized:
        all_pool = sorted_community + global_trending
        ranked = []
        for tr in all_pool:
            vid = tr.get("videoId")
            if not vid or vid in trending_vids:
                continue
            trending_vids.add(vid)
            base_score = tr.get("score", 1.0)
            if any(fav.lower() in tr.get("artist", "").lower() for fav in user_top_artists[:5]):
                base_score += 50.0
            ranked.append((base_score, tr))

        ranked.sort(key=lambda x: x[0], reverse=True)
        trending_tracks = [item[1] for item in ranked[:15]]
    else:
        # New User flow: 50% Top Community Hits + 50% Global Hits
        for tr in sorted_community[:8]:
            if tr["videoId"] not in trending_vids:
                trending_tracks.append(tr)
                trending_vids.add(tr["videoId"])
        for tr in global_trending:
            if tr["videoId"] not in trending_vids:
                trending_tracks.append(tr)
                trending_vids.add(tr["videoId"])
            if len(trending_tracks) >= 15:
                break

    result = {
        "ok": True,
        "type": "personalized" if is_personalized else "community",
        "topArtists": user_top_artists[:5],
        "jump": jump_tracks[:6],
        "trending": trending_tracks[:15]
    }
    if jump_tracks or trending_tracks:
        recommendations_cache.set(cache_key, result)
    return result


@app.route("/api/recommendations")
def api_recommendations():
    user_id = request.args.get("userId", "").strip() or None
    raw_artists = request.args.get("recentArtists", "").strip()
    recent_artists = [a.strip() for a in raw_artists.split(",") if a.strip()] if raw_artists else None
    data = compute_recommendations(user_id=user_id, recent_artists=recent_artists)
    return jsonify(data)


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