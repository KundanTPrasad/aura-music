# 🎵 AURA Music // Next-Gen Intelligent Web Player

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0%2B-black?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES2023-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Firebase](https://img.shields.io/badge/Firebase-Auth%20%26%20Firestore-FFA611?logo=firebase&logoColor=white)](https://firebase.google.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Build-Passing-brightgreen)]()

> **AURA** is an intelligent, high-performance web music streaming platform combining an **adaptive recommendation engine**, **zero-cloud-cost client-side audio caching**, **real-time spectrum audio visualizers**, and **synchronized timestamped lyrics** in a silky 60fps glassmorphic interface.

---

## 📌 Executive Summary

Traditional music streaming applications face two fundamental engineering bottlenecks:
1. **Expensive Cloud Storage & High Bandwidth Costs:** Storing millions of high-bitrate audio files on cloud buckets (AWS S3/GCS) incurs substantial recurring infrastructure expenses.
2. **Generic Static Recommendations:** Most student projects display static or hardcoded track lists with no personalized behavioral adaptation.

**AURA solves both challenges with an elegant dual-layer architecture:**
- **Zero-Cloud-Cost Hybrid Caching:** Leverages client-side browser `CacheStorage` with strict Least-Recently-Used (LRU-50) eviction and background pre-warming, delivering **0ms offline-capable instant playback** with near-zero server storage overhead.
- **Dynamic Content & Collaborative Recommendation Engine:** Synthesizes user listening frequency, likes, downloads, and mathematical exponential recency decay to dynamically compute hyper-personalized music feeds for daily users and high-affinity community feeds for new guests.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Client (Vanilla JS SPA)"]
        UI["Glassmorphism UI (60 FPS)"]
        AC["Browser CacheStorage (LRU 50 MP3s)"]
        VIS["Canvas Spectrum Visualizer (30/60 FPS)"]
        NATIVE["HTML5 Native Audio Engine"]
        YTIFR["YouTube IFrame Stream Fallback"]
    end

    subgraph Server["Backend REST API (Python / Flask)"]
        API["Flask Routing Engine (Gunicorn)"]
        META["Metadata Analytics Engine (user_metadata.json)"]
        ALGO["Recommendation Engine (Affinity + Decay)"]
        YTM["ytmusicapi Search & Catalog Wrapper"]
        CACHE["Server Local Audio Cache"]
        WORKER["Background ThreadPoolExecutor (yt-dlp)"]
    end

    subgraph Cloud["External Services"]
        FB["Firebase Authentication & Firestore Sync"]
        YT["YouTube Global CDN"]
    end

    UI -->|1. Check Local Cache| AC
    AC -->|Hit: 0ms Stream| NATIVE
    AC -->|Miss: Instant Stream| YTIFR
    YTIFR <-->|Stream Audio/Video| YT
    UI -->|Telemetry & Play Logs| API
    API -->|Record Events| META
    API -->|Compute Taste Vectors| ALGO
    API <-->|Fetch Catalog & Charts| YTM
    API -->|Non-blocking Job| WORKER
    WORKER -->|Extract MP3| CACHE
    UI <-->|User Auth & Sync| FB
```

---

## ⚡ Key Highlights & Core Features

### 1. 🧠 Intelligent Adaptive Recommendation Algorithm
The platform differentiates between **New Guests (Cold-Start)** and **Signed-Up / Daily Active Users**:
- **For New Guests:** Computes an aggregated **Community Affinity Score** across all historical user sessions:
  $$\text{CommunityScore}(T) = \Big( \text{Plays} \times 1.0 + \text{Likes} \times 2.5 + \text{Downloads} \times 3.0 \Big) \times e^{-0.1 \times \Delta t_{\text{days}}}$$
  Populates the *Jump back in* cards with community hits and blends 50% community trending with 50% YouTube global charts.
- **For Signed-Up & Daily Users:**
  - Extracts the user's **Top 5 Favorite Artists** and behavioral taste profiles.
  - Dynamically builds a hybrid *Jump back in* feed: **3 Top Replayed Tracks** (for instant resumption) + **3 Fresh Discoveries** from their favorite artists that they haven't heard yet.
  - Re-ranks the *Trending now* feed with an **Artist-Affinity Bonus (+50.0)** to prioritize relevant releases.

### 2. 💾 Zero-Cloud-Cost Client-Side Cache (LRU-50)
- Uses modern Web **`CacheStorage` API** directly on the user's device.
- Songs played or pre-fetched are stored locally as Blobs. Subsequent replays bypass the network entirely (**0ms latency, zero data consumption**).
- Implements strict **LRU (Least Recently Used) 50-track quota** management to prevent browser storage bloat.
- Features **Smart Prefetching**: When track $N$ is playing smoothly, track $N+1$ from the queue is automatically prepared in the background.

### 3. 📊 Real-Time Canvas Audio Visualizer
- Hardware-accelerated dynamic spectrum analyzer rendered via HTML5 `<canvas>`.
- Generates simulated multi-band frequency curves (Bass: 20–250Hz, Mid: 250–4000Hz, Treble: 4000–16000Hz) reacting in real time to playback states.
- Optimized for mobile batteries with automatic 30 FPS vs 60 FPS viewport throttling and tab-visibility pause.

### 4. 🎤 Real-Time Synced Lyrics Engine
- Queries synced timestamped lyric structures via the backend API.
- Automatically synchronizes, highlights, and smoothly scrolls to the active vocal line based on sub-second audio timestamps.

### 5. 📱 Universal Cross-Device Mobile Architecture
- Fully responsive Glassmorphic design with hardware-accelerated momentum scrolling (`-webkit-overflow-scrolling: touch`).
- High-visibility iframe positioning avoiding mobile Chrome background battery-saver occlusion pauses.
- Ergonomic scrubber with 32px touch hit targets and window-level pointer tracking.
- Native **MediaSession API** integration for lockscreen album art, play/pause, seek, and track-skipping controls on Android & iOS.

---

## 🛠️ Technology Stack

| Layer | Technologies Used | Description |
| :--- | :--- | :--- |
| **Frontend Core** | HTML5, CSS3, Vanilla ES2023 JS | Ultra-fast SPA with zero heavyweight framework overhead |
| **UI Design** | Glassmorphism, CSS Custom Properties, Lucide Icons | Modern frosted-glass aesthetic with fluid animations |
| **Audio Processing** | Web Audio, HTML5 Audio, YouTube IFrame API, MediaSession API | Dual-mode hybrid streaming and device cache playback |
| **Graphics** | HTML5 Canvas 2D API | High-refresh-rate spectrum visualizers |
| **Backend Core** | Python 3.10+, Flask 3.0, Gunicorn | Lightweight RESTful microservice |
| **Music Catalog** | `ytmusicapi` | Live YouTube Music integration for search, tracks, suggestions |
| **Audio Pipeline** | `yt-dlp`, FFmpeg | Background audio extraction for offline caching and downloads |
| **Auth & Cloud DB** | Firebase Auth (Google OAuth), Cloud Firestore | User profiles, cloud playlists, and device synchronization |
| **Concurrency** | `concurrent.futures.ThreadPoolExecutor`, Python `threading` | Non-blocking background downloads and thread-safe LRU caching |

---

## 📡 REST API Reference

| Endpoint | Method | Parameters | Description |
| :--- | :---: | :--- | :--- |
| `/api/search` | `GET` | `q` (query), `limit` (int) | Searches songs with instant formatted metadata and covers |
| `/api/suggestions` | `GET` | `q` (query) | Provides search autocomplete recommendations |
| `/api/trending` | `GET` | — | Returns top globally trending tracks (cached via TTLCache) |
| `/api/recommendations` | `GET` | `userId`, `recentArtists` | Computes personalized or community Jump and Trending feeds |
| `/api/lyrics/<videoId>` | `GET` | `videoId` | Fetches timestamp-synchronized or plain-text song lyrics |
| `/api/thumbnail/<videoId>` | `GET` | `videoId` | High-speed CORS-enabled image proxy for album artwork |
| `/api/audio/status/<id>` | `GET` | `videoId` | Checks whether an MP3 is cached and ready on the server |
| `/api/cache/trigger/<id>` | `GET` | `videoId` | Asynchronously triggers server-side background audio download |
| `/api/download/<id>.mp3` | `GET` | `videoId`, `title`, `artist` | Streams clean downloadable tagged MP3 file to user's device |
| `/api/metadata/log` | `POST` | Event JSON payload | Logs user interaction telemetry (plays, likes, downloads) |
| `/api/metadata/stats` | `GET` | — | Aggregated analytics (top tracks, top artists, event counts) |

---

## 🚀 Installation & Local Setup

### Prerequisites
- Python 3.10 or higher
- Node.js (optional, for code validation)
- Modern web browser (Chrome, Edge, Firefox, Safari)

### 1. Clone the Repository
```bash
git clone https://github.com/KundanTPrasad/aura-music.git
cd aura-music
```

### 2. Set Up Virtual Environment (Recommended)
```bash
# On Linux/macOS
python3 -m venv venv
source venv/bin/activate

# On Windows
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the Development Server
```bash
python aura/server.py
```
Open **`http://localhost:5000`** in your browser.

---

## 🌐 Production Deployment

The project includes production-ready configuration for **Render**, **Railway**, and **Heroku**:
- **Procfile:**
  ```text
  web: gunicorn --chdir aura server:app -b 0.0.0.0:$PORT -w 1 --threads 8 -t 120
  ```
- **render.yaml:** Pre-configured for automatic 1-click deployments on [Render.com](https://render.com).

---

## 🎓 Academic Viva & Evaluation Notes

When defending this project in academic vivas or technical interviews, highlight:
1. **Separation of Concerns:** Clear boundary between client-side state machine (`app.js`), styling layers (`style.css`), and REST API services (`server.py`).
2. **Mathematical Rigor in Recommendation:** Explain how exponential decay prevents stale recommendations from dominating user feeds.
3. **Bandwidth Optimization:** Emphasize how `CacheStorage` + `ytmusicapi` eliminates the need for expensive multi-terabyte cloud object storage.
4. **Resilient Fallback Mechanics:** If direct MP3 streaming or device cache fails, the app seamlessly falls back to the YouTube IFrame player with zero playback interruption.

---

## 📄 License
This project is open-source and distributed under the **MIT License**. See [LICENSE](LICENSE) for details.

---

**Developed with ❤️ by [Kundan Prasad](https://github.com/KundanTPrasad)**
