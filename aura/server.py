"""
AURA // Flask backend v3
  Metadata & Search backend (Client-side YouTube IFrame playback engine)
  GET /                         frontend (served from ./static only)
  GET /api/health               liveness + cache stats
  GET /api/trending             cached top tracks (stale-while-error)
  GET /api/suggestions?q=       autocomplete + quick song hits
  GET /api/search?q=&limit=     full song search via ytmusicapi
  GET /api/lyrics/<videoId>     synced lyrics when available
  GET /api/thumbnail/<videoId>  CORS-enabled cover proxy

Run:  pip install -r requirements.txt && python server.py
Env:  AURA_HOST (0.0.0.0)  AURA_PORT (5000)  AURA_DEBUG (0)
"""
import os, re, time, logging, threading
from collections import OrderedDict
from pathlib import Path

import requests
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


class TTLCache:
    """Thread-safe LRU cache with per-entry expiry."""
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
        dur_sec = parse_duration(text)
        artist_name = ", ".join(a.get("name", "") for a in it.get("artists") or []) or "Unknown artist"
        title_text = it.get("title") or "Unknown title"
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


def search_songs(query, limit):
    key = (query.lower().strip(), limit)
    hit = searches.get(key)
    if hit is not None:
        return hit

    # 1. Official YouTube Direct Search
    tracks = search_youtube_direct(query, limit)
    if tracks:
        searches.set(key, tracks)
        return tracks

    # 2. YouTube Music API
    try:
        raw = ytmusic.search(query, limit=limit)
        tracks = format_tracks(raw)
        if tracks:
            searches.set(key, tracks)
            return tracks
    except Exception as e:
        log.warning("ytmusic search failed: %s", e)

    # 3. Local curated fallback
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
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return resp


@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/api/health")
def health():
    return jsonify(ok=True, searches=len(searches), thumbs=len(thumbs))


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


if __name__ == "__main__":
    print(f"\n>> AURA running at http://{'localhost' if HOST == '127.0.0.1' else HOST}:{PORT}/  (debug={'on' if DEBUG else 'off'})\n")
    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)
