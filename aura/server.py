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


SAAVN_API = os.getenv("SAAVN_API", "https://saavn.dev/api").rstrip("/")
YTDLP_ENABLED = os.getenv("YTDLP_ENABLED", "0") == "1"

streams = TTLCache(3000, 256)
thumbs = TTLCache(86400, 300)
searches = TTLCache(600, 200)
lyrics_cache = TTLCache(86400, 200)
trending = TTLCache(1800, 1)
meta = TTLCache(86400, 3000)         # videoId -> title/artist/duration
saavn_cache = TTLCache(21600, 500)   # videoId -> {"url","type"} ya {} (match nahi mila)
_extract_locks, _locks_guard = {}, threading.Lock()


def _norm(s):
    s = re.sub(r"\(.*?\)|\[.*?\]", "", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def find_saavn(video_id, m=None):
    hit = saavn_cache.get(video_id)
    if hit is not None:
        return hit or None
    m = m or meta.get(video_id)
    if not m or not m.get("title"):
        return None
    found = {}
    try:
        q = f"{m['title']} {m.get('artist', '').split(',')[0]}".strip()
        r = requests.get(f"{SAAVN_API}/search/songs", params={"query": q, "limit": 5},
                         headers={"User-Agent": UA}, timeout=8)
        r.raise_for_status()
        data_obj = r.json()
        if isinstance(data_obj.get("data"), list):
            results = data_obj["data"]
        elif isinstance(data_obj.get("data"), dict):
            results = data_obj["data"].get("results") or []
        else:
            results = data_obj.get("results") or []

        want = _norm(m["title"])
        for it in results:
            got = _norm(it.get("name") or it.get("title"))
            if not got or not (want in got or got in want):
                continue
            d, dur = int(it.get("duration") or 0), int(m.get("duration") or 0)
            if d and dur and abs(d - dur) > 8:      # skip remix/different edit
                continue
            links = it.get("downloadUrl") or it.get("media_url") or []
            if isinstance(links, str):
                found = {"url": links, "type": "audio/mp4"}
                break
            pick = next((l for l in links if isinstance(l, dict) and l.get("quality") == "160kbps"),
                        links[-1] if links and isinstance(links[-1], dict) else None)
            if pick and pick.get("url"):
                found = {"url": pick["url"], "type": "audio/mp4"}
                break
    except Exception as e:
        log.info("saavn lookup failed for %s: %s", video_id, e)
        return None          # temporary error: cache mat karo
    saavn_cache.set(video_id, found)
    return found or None


def proxy_audio(url, ctype, extra=None):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity", **(extra or {})}
    if request.headers.get("Range"):
        h["Range"] = request.headers["Range"]
    up = requests.get(url, headers=h, stream=True, timeout=(5, 20))
    try:
        up.raise_for_status()
    except Exception:
        up.close()
        raise
    out = {"Content-Type": up.headers.get("Content-Type") or ctype,
           "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for k in ("Content-Length", "Content-Range"):
        if k in up.headers:
            out[k] = up.headers[k]
    status = up.status_code if up.status_code in (200, 206) else 200
    if request.method == "HEAD":
        up.close()
        return Response("", status=status, headers=out)

    def body():
        try:
            for chunk in up.iter_content(65536):
                if chunk:
                    yield chunk
        finally:
            up.close()
    return Response(body(), status=status, headers=out, direct_passthrough=True)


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
        dur_sec = parse_duration(text)
        artist_name = ", ".join(a.get("name", "") for a in it.get("artists") or []) or "Unknown artist"
        title_text = it.get("title") or "Unknown title"
        meta.set(vid, {"title": title_text, "artist": artist_name, "duration": dur_sec})
        out.append({
            "videoId": vid,
            "title": title_text,
            "artist": artist_name,
            "album": (it.get("album") or {}).get("name") or "Single",
            "duration": dur_sec,
            "durationText": text,
            "cover": cover or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "isExplicit": bool(it.get("isExplicit")),
        })
    return out


DEFAULT_TRENDING = [
    {"videoId": "725WlG1idPc", "title": "Love Me Like You Do", "artist": "Ellie Goulding", "album": "Fifty Shades Of Grey", "duration": 253, "durationText": "4:13", "cover": "https://i.ytimg.com/vi/725WlG1idPc/hqdefault.jpg", "isExplicit": False},
    {"videoId": "p3S-w_3iK0U", "title": "Tere Hawaale (Audio)", "artist": "Pritam, Arijit Singh, Shilpa Rao", "album": "Laal Singh Chaddha", "duration": 346, "durationText": "5:46", "cover": "https://i.ytimg.com/vi/p3S-w_3iK0U/hqdefault.jpg", "isExplicit": False},
    {"videoId": "JGwWNGJdvx8", "title": "Shape of You", "artist": "Ed Sheeran", "album": "÷ (Divide)", "duration": 233, "durationText": "3:53", "cover": "https://i.ytimg.com/vi/JGwWNGJdvx8/hqdefault.jpg", "isExplicit": False},
    {"videoId": "gCgHSmecw2w", "title": "Kesariya (Audio)", "artist": "Pritam, Arijit Singh, Amitabh Bhattacharya", "album": "Brahmastra", "duration": 268, "durationText": "4:28", "cover": "https://i.ytimg.com/vi/gCgHSmecw2w/hqdefault.jpg", "isExplicit": False},
    {"videoId": "4NRXx6U8ABQ", "title": "Blinding Lights", "artist": "The Weeknd", "album": "After Hours", "duration": 200, "durationText": "3:20", "cover": "https://i.ytimg.com/vi/4NRXx6U8ABQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "YaEG2aWJnZ8", "title": "Unstoppable", "artist": "Sia", "album": "This Is Acting", "duration": 217, "durationText": "3:37", "cover": "https://i.ytimg.com/vi/YaEG2aWJnZ8/hqdefault.jpg", "isExplicit": False},
    {"videoId": "Zp07f2gq1Kk", "title": "Chaleya (Audio)", "artist": "Anirudh Ravichander, Arijit Singh, Shilpa Rao", "album": "Jawan", "duration": 200, "durationText": "3:20", "cover": "https://i.ytimg.com/vi/Zp07f2gq1Kk/hqdefault.jpg", "isExplicit": False},
    {"videoId": "TUVcZfQe-Kw", "title": "Levitating", "artist": "Dua Lipa", "album": "Future Nostalgia", "duration": 203, "durationText": "3:23", "cover": "https://i.ytimg.com/vi/TUVcZfQe-Kw/hqdefault.jpg", "isExplicit": False},
    {"videoId": "k_5k9-h686g", "title": "Apna Bana Le (Audio)", "artist": "Arijit Singh, Sachin-Jigar", "album": "Bhediya", "duration": 261, "durationText": "4:21", "cover": "https://i.ytimg.com/vi/k_5k9-h686g/hqdefault.jpg", "isExplicit": False},
    {"videoId": "cVEepAoZ_bE", "title": "Tum Hi Ho (Audio)", "artist": "Arijit Singh, Mithoon", "album": "Aashiqui 2", "duration": 262, "durationText": "4:22", "cover": "https://i.ytimg.com/vi/cVEepAoZ_bE/hqdefault.jpg", "isExplicit": False},
    {"videoId": "7wtfhZwyrcc", "title": "Believer", "artist": "Imagine Dragons", "album": "Evolve", "duration": 204, "durationText": "3:24", "cover": "https://i.ytimg.com/vi/7wtfhZwyrcc/hqdefault.jpg", "isExplicit": False},
    {"videoId": "syFZfO_wfMQ", "title": "Night Changes", "artist": "One Direction", "album": "FOUR", "duration": 226, "durationText": "3:46", "cover": "https://i.ytimg.com/vi/syFZfO_wfMQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "jfeT8kU_g8E", "title": "Pehle Bhi Main (Audio)", "artist": "Vishal Mishra, Raj Shekhar", "album": "ANIMAL", "duration": 250, "durationText": "4:10", "cover": "https://i.ytimg.com/vi/jfeT8kU_g8E/hqdefault.jpg", "isExplicit": False},
    {"videoId": "aLzF3r2jG6g", "title": "Heeriye (Audio)", "artist": "Jasleen Royal, Arijit Singh, Dulquer Salmaan", "album": "Heeriye", "duration": 194, "durationText": "3:14", "cover": "https://i.ytimg.com/vi/aLzF3r2jG6g/hqdefault.jpg", "isExplicit": False},
    {"videoId": "dqt8Z1k0oWQ", "title": "Starboy", "artist": "The Weeknd ft. Daft Punk", "album": "Starboy", "duration": 230, "durationText": "3:50", "cover": "https://i.ytimg.com/vi/dqt8Z1k0oWQ/hqdefault.jpg", "isExplicit": False},
    {"videoId": "GwgJkH9d84g", "title": "Guli Mata", "artist": "Saad Lamjarred, Shreya Ghoshal", "album": "Guli Mata", "duration": 208, "durationText": "3:28", "cover": "https://i.ytimg.com/vi/GwgJkH9d84g/hqdefault.jpg", "isExplicit": False},
    {"videoId": "hHuG7FIKgtc", "title": "Mi Amor", "artist": "Sharn, 40k, The Paul", "album": "Mi Amor", "duration": 192, "durationText": "3:12", "cover": "https://i.ytimg.com/vi/hHuG7FIKgtc/hqdefault.jpg", "isExplicit": False},
    {"videoId": "Y8J5TqX9_oY", "title": "Lover", "artist": "Diljit Dosanjh", "album": "MoonChild Era", "duration": 185, "durationText": "3:05", "cover": "https://i.ytimg.com/vi/Y8J5TqX9_oY/hqdefault.jpg", "isExplicit": False},
    {"videoId": "cl0a3i2wFcc", "title": "Softly", "artist": "Karan Aujla, Ikky", "album": "Making Memories", "duration": 156, "durationText": "2:36", "cover": "https://i.ytimg.com/vi/cl0a3i2wFcc/hqdefault.jpg", "isExplicit": False},
    {"videoId": "1G4isv_Fylg", "title": "Tauba Tauba (Audio)", "artist": "Karan Aujla", "album": "Bad Newz", "duration": 206, "durationText": "3:26", "cover": "https://i.ytimg.com/vi/1G4isv_Fylg/hqdefault.jpg", "isExplicit": False},
    {"videoId": "k4yXQkGLeAA", "title": "Space Bound", "artist": "Eminem", "album": "Recovery", "duration": 278, "durationText": "4:38", "cover": "https://i.ytimg.com/vi/k4yXQkGLeAA/hqdefault.jpg", "isExplicit": False},
    {"videoId": "I_izvAbhExY", "title": "Cruel Summer", "artist": "Taylor Swift", "album": "Lover", "duration": 178, "durationText": "2:58", "cover": "https://i.ytimg.com/vi/I_izvAbhExY/hqdefault.jpg", "isExplicit": False},
    {"videoId": "fHI8X4893TS", "title": "As It Was", "artist": "Harry Styles", "album": "Harry's House", "duration": 167, "durationText": "2:47", "cover": "https://i.ytimg.com/vi/fHI8X4893TS/hqdefault.jpg", "isExplicit": False},
    {"videoId": "H5v3kku4y6Q", "title": "Sunflower", "artist": "Post Malone, Swae Lee", "album": "Spider-Man: Into the Spider-Verse", "duration": 158, "durationText": "2:38", "cover": "https://i.ytimg.com/vi/H5v3kku4y6Q/hqdefault.jpg", "isExplicit": False}
]

for _t in DEFAULT_TRENDING:
    meta.set(_t["videoId"], {"title": _t["title"], "artist": _t["artist"], "duration": _t["duration"]})


def search_youtube_direct(query, limit=20):
    try:
        url = "https://www.youtube.com/youtubei/v1/search"
        clean_q = query.strip()
        search_query = clean_q if any(w in clean_q.lower() for w in ("song", "audio", "music", "track")) else f"{clean_q} song"
        payload = {
            "context": {
                "client": {
                    "clientName": "WEB",
                    "clientVersion": "2.20240401.01.00",
                    "hl": "en",
                    "gl": "IN"
                }
            },
            "query": search_query
        }
        headers = {"Content-Type": "application/json", "User-Agent": UA}
        r = requests.post(url, json=payload, headers=headers, timeout=6)
        if r.status_code != 200:
            return []
        data = r.json()
        sections = data.get("contents", {}).get("twoColumnSearchResultsRenderer", {}).get("primaryContents", {}).get("sectionListRenderer", {}).get("contents", [])
        out = []
        for sec in sections:
            items = sec.get("itemSectionRenderer", {}).get("contents", [])
            for it in items:
                vr = it.get("videoRenderer")
                if not vr:
                    continue
                vid = vr.get("videoId")
                if not vid or not VIDEO_ID.match(vid):
                    continue
                title_runs = vr.get("title", {}).get("runs", [])
                title = title_runs[0].get("text", "") if title_runs else vr.get("title", {}).get("simpleText", "Unknown")
                owner_runs = vr.get("ownerText", {}).get("runs", [])
                artist = owner_runs[0].get("text", "") if owner_runs else vr.get("shortBylineText", {}).get("runs", [{}])[0].get("text", "Unknown artist")
                dur_text = vr.get("lengthText", {}).get("simpleText", "3:30")
                dur_secs = parse_duration(dur_text)
                thumbs_list = vr.get("thumbnail", {}).get("thumbnails", [])
                cover = thumbs_list[-1].get("url") if thumbs_list else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                meta.set(vid, {"title": title, "artist": artist, "duration": dur_secs})
                out.append({
                    "videoId": vid,
                    "title": title,
                    "artist": artist,
                    "album": "Single",
                    "duration": dur_secs,
                    "durationText": dur_text,
                    "cover": cover,
                    "isExplicit": False
                })
                if len(out) >= limit:
                    return out
        return out
    except Exception as e:
        log.warning("youtube direct search failed: %s", e)
        return []


def search_invidious(query, limit=20):
    instances = [
        "https://inv.nadeko.net",
        "https://invidious.nerdvpn.de",
        "https://yt.artemislena.eu"
    ]
    for base in instances:
        try:
            r = requests.get(f"{base}/api/v1/search", params={"q": query, "type": "video"}, timeout=5, headers={"User-Agent": UA})
            if r.status_code == 200:
                items = r.json()
                if not isinstance(items, list):
                    continue
                out = []
                for it in items[:limit]:
                    vid = it.get("videoId")
                    if not vid or not VIDEO_ID.match(vid):
                        continue
                    dur = it.get("lengthSeconds", 200)
                    out.append({
                        "videoId": vid,
                        "title": it.get("title") or "Unknown title",
                        "artist": it.get("author") or "Unknown artist",
                        "album": "Single",
                        "duration": int(dur),
                        "durationText": f"{int(dur)//60}:{int(dur)%60:02d}",
                        "cover": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                        "isExplicit": False
                    })
                if out:
                    return out
        except Exception:
            continue
    return []


def search_songs(query, limit):
    key = (query.lower().strip(), limit)
    hit = searches.get(key)
    if hit is not None:
        return hit

    # 1. Official YouTube Direct Search (returns full live YouTube catalog)
    tracks = search_youtube_direct(query, limit)
    if tracks:
        searches.set(key, tracks)
        return tracks

    # 2. Invidious API
    tracks = search_invidious(query, limit)
    if tracks:
        searches.set(key, tracks)
        return tracks

    # 3. YouTube Music
    try:
        raw = ytmusic.search(query, limit=limit)
        tracks = format_tracks(raw)
        if tracks:
            searches.set(key, tracks)
            return tracks
    except Exception as e:
        log.warning("ytmusic search failed: %s", e)

    # 4. Piped API
    tracks = search_songs_piped(query, limit)
    if tracks:
        searches.set(key, tracks)
        return tracks

    # 5. Local curated search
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
    suggestions = []
    try:
        r = requests.get(
            "https://suggestqueries.google.com/complete/search",
            params={"client": "firefox", "ds": "yt", "q": q},
            headers={"User-Agent": UA},
            timeout=3
        )
        if r.status_code == 200:
            suggestions = (r.json()[1] or [])[:6]
    except Exception:
        pass

    if not suggestions:
        try:
            suggestions = (ytmusic.get_search_suggestions(q) or [])[:6]
        except Exception:
            pass

    songs = []
    try:
        songs = search_songs(q, 4)
    except Exception:
        pass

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


def _safe(fn, *a):
    try:
        fn(*a)
    except Exception as e:
        log.info("prefetch/async failed: %s", e)


@app.route("/api/prefetch/<video_id>")
def api_prefetch(video_id):
    if VIDEO_ID.match(video_id):
        m = meta.get(video_id)
        pool.submit(lambda: _safe(find_saavn, video_id, m))
    return "", 202


@app.route("/api/stream/<video_id>", methods=["GET", "HEAD"])
def api_stream(video_id):
    if not VIDEO_ID.match(video_id):
        return err("Invalid video id", 400)

    # 1) JioSaavn (server restart ke baad meta na ho to ?t=title&a=artist se)
    m = meta.get(video_id) or {
        "title": request.args.get("t", ""),
        "artist": request.args.get("a", ""),
        "duration": int(request.args.get("d", 0) or 0)
    }
    src = find_saavn(video_id, m)
    if src:
        try:
            return proxy_audio(src["url"], src["type"])
        except Exception as e:
            log.warning("saavn stream %s failed: %s", video_id, e)
            saavn_cache.pop(video_id)

    # 2) yt-dlp (Render pe YTDLP_ENABLED=0 rakho, wahan bot-check aata hai)
    if YTDLP_ENABLED:
        for attempt in (0, 1):
            try:
                s = resolve_stream(video_id, force=bool(attempt))
                return proxy_audio(s["url"], s["type"], {"User-Agent": s["headers"].get("User-Agent") or UA})
            except Exception as e:
                log.warning("ytdlp stream %s attempt %d failed: %s", video_id, attempt, e)
                streams.pop(video_id)

    # 3) frontend ko IFrame player pe jaane ka signal
    return jsonify(error="No audio source", fallback="iframe", videoId=video_id), 502


if __name__ == "__main__":
    print(f"\n>> AURA running at http://{'localhost' if HOST == '127.0.0.1' else HOST}:{PORT}/  (debug={'on' if DEBUG else 'off'})\n")
    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)
