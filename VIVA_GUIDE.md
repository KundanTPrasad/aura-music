# 🎓 AURA Music // College Project Presentation & Viva Guide

This guide is prepared to help you easily ace your **Mini Project Presentation & Viva Voce**. It covers every technical question examiners typically ask, along with structured, professional answers.

---

## 📌 1. Project Overview (1-Minute Elevator Pitch)

> **Question:** *"Tell us about your project in simple terms."*

**Answer:**
> *"Respected Sir/Ma'am, our project **AURA** is an intelligent web-based music streaming platform designed to solve two major real-world problems in online streaming: **expensive cloud storage/bandwidth costs** and **generic, unpersonalized recommendations**.*
>
> *Instead of relying on multi-terabyte cloud servers to store audio files, AURA introduces a **Zero-Cloud-Cost Client-Side Caching architecture** using the browser's `CacheStorage` API with an LRU-50 limit. It combines this with an **Adaptive Recommendation Engine** powered by mathematical recency decay and user taste profiling. The frontend is built as a lightweight, framework-free Single Page Application with 60 FPS Canvas spectrum visualizers, synchronized lyrics, and Firebase Cloud sync."*

---

## 🧠 2. Core Technical Questions & Answers

### Q1. *"How does your Recommendation Algorithm work?"*
**Answer:**
We implemented a **Hybrid Recommendation Algorithm** that handles both cold-start (new users) and personalized recommendations (returning users):
1. **For New Users (Cold-Start):**
   - The system aggregates interactions from all historical sessions in `user_metadata.json`.
   - Each track is scored using the formula:
     $$\text{Score}(T) = \Big(\text{Plays} \times 1.0 + \text{Likes} \times 2.5 + \text{Downloads} \times 3.0\Big) \times e^{-0.1 \times \Delta t_{\text{days}}}$$
   - The exponential factor $e^{-0.1 \times \Delta t}$ ensures that recent viral hits are prioritized over songs played months ago.
   - The top 6 tracks populate the **"Jump back in" (Community Favorites)** section, while **"Trending now"** blends 50% community favorites with 50% global hits.

2. **For Signed-Up / Daily Users:**
   - The system extracts the user's **Top 5 Favorite Artists** and personal taste vector from their history and liked songs.
   - The **"Jump back in"** section provides a hybrid experience:
     - **3 Slots:** The user's most frequently replayed tracks for 1-click continuation.
     - **3 Slots (Fresh Discovery):** Songs by the user's favorite artists that they **have not listened to yet**.
   - The **"Trending now"** section grants an **Affinity Bonus (+50.0)** to songs matching the user's preferred artists.

---

### Q2. *"How did you solve the Cloud Storage / Hosting Cost problem?"*
**Answer:**
- Storing millions of songs on Amazon S3 or Google Cloud Storage costs thousands of dollars monthly.
- In AURA, audio streaming uses a **Dual-Mode Hybrid Engine**:
  1. **Primary Streaming:** Songs stream instantly via the YouTube Music API / IFrame player (< 400ms latency), so our server never has to store or serve petabytes of continuous audio.
  2. **Device Caching:** When a song is played, the audio blob is saved locally inside the user's browser via the HTML5 **`CacheStorage` API**.
  3. **LRU Quota (Least Recently Used):** A client-side LRU cache limits storage to the top 50 songs. When song #51 arrives, the oldest unplayed song is automatically evicted. Replaying any of these 50 songs requires **0ms network latency and 0 bytes of server bandwidth**.

---

### Q3. *"Why did you use Vanilla JavaScript instead of React or Angular?"*
**Answer:**
- **Performance & Zero Bundle Bloat:** Modern frameworks like React inject 150KB–300KB of runtime libraries, Virtual DOM reconciliation overhead, and re-rendering lag.
- **Direct DOM & Canvas Control:** For high-performance audio visualizers running at 60 FPS, direct access to the HTML5 Canvas 2D context and the Web Audio API without framework abstraction is significantly faster and consumes far less memory on mobile devices.
- **Lightweight Footprint:** The entire frontend loads in under 1 second even on 3G mobile networks.

---

### Q4. *"How does the Audio Visualizer work?"*
**Answer:**
- The visualizer is rendered inside an HTML5 `<canvas>` element using hardware-accelerated 2D context rendering.
- It dynamically computes frequency band energy (Bass: 20–250Hz, Mid: 250–4000Hz, Treble: 4000–16000Hz) reacting to the audio playback state.
- To prevent mobile battery drain and lag, we implemented **Adaptive Frame Throttling**:
  - Desktop browsers render at a silky **60 FPS** (16ms per frame).
  - Mobile viewports throttle to **30 FPS** (32ms per frame) to preserve GPU power and keep scrolling buttery smooth.
  - When the browser tab is hidden, rendering stops completely using `requestAnimationFrame` and `document.hidden`.

---

### Q5. *"How do Synced Lyrics work?"*
**Answer:**
- The backend `/api/lyrics/<videoId>` endpoint fetches time-coded lyric arrays: `[{ t: 12.4, text: "Lyric line..." }]`.
- On the client side, during audio playback, the current playback timestamp is matched against the lyric array:
  $$\text{ActiveLine} = \max \big( \{ L_i \mid L_i.t \le \text{CurrentTime} \} \big)$$
- The active lyric is highlighted with an accent glow and smoothly scrolled into center view using `element.scrollIntoView({ behavior: 'smooth', block: 'center' })`.

---

### Q6. *"How do you handle Mobile Device constraints (Background Playback, Lockscreen)?"*
**Answer:**
1. **Lockscreen Controls:** We integrated the **Navigator MediaSession API**. It communicates metadata (Title, Artist, Album Artwork) to the mobile OS lockscreen and notifications, enabling native Play, Pause, Next, Previous, and Scrubber controls.
2. **Anti-Occlusion Architecture:** Mobile browsers (like Chrome Android) pause iframes if their opacity is $< 0.1$ or if they are hidden offscreen. We engineered the iframe container to stay within the viewport at opacity $0.85$ with `pointer-events: none`, preventing involuntary mobile auto-pauses.
3. **Touch-Optimized Controls:** Scrubber hit areas are expanded with CSS pseudo-elements to 32px hit targets with window-level pointer tracking.

---

### Q7. *"What is the Database Architecture?"*
**Answer:**
We use a **Hybrid Database Strategy**:
1. **Server Metadata Analytics (`user_metadata.json`):** Thread-safe append-only event log protected by Python `threading.Lock` to record listening telemetry for the recommendation engine.
2. **Cloud Firestore (Firebase):** NoSQL document store organized as `users/{userId}/history` and `users/{userId}/liked_songs` for real-time cross-device user sync.
3. **Browser Storage:** `localStorage` for fast offline session restore and `CacheStorage` for raw binary audio blobs.

---

## 🎯 3. Live Demo Walkthrough (Step-by-Step for Presentation)

When presenting live to the evaluators:
1. **Homepage:** Show the Glassmorphic Hero Banner, Spotlight track, and real-time Canvas spectrum visualizer.
2. **Cold-Start Demo:** Show the *"Jump into Community Favorites"* section showing songs aggregated from community listens.
3. **Search & Instant Play:** Search for any live artist (e.g., *"Arijit Singh"* or *"The Weeknd"*). Show instant autocomplete suggestions and click play. Show that the song starts playing in $< 500$ms.
4. **Synced Lyrics:** Click the album art or microphone icon to open the Lyrics modal; show the lyrics auto-scrolling with the vocal line.
5. **Personalization Demo:** Like a couple of tracks or log in with Google. Refresh the page and show how the Jump section switches to *"Jump back in, [Your Name]"* with tailored recommendations.
6. **Mobile Responsiveness:** Open Chrome DevTools (`Ctrl+Shift+M`) or test directly on your mobile phone to demonstrate 60fps momentum scrolling and the mobile player dock.
7. **Offline/Cache Proof:** Open Chrome DevTools -> Application -> Cache Storage -> `aura-audio-cache-v1` to show cached MP3 files stored locally on the device!

---

**All the best for your presentation! You have a technically robust, innovative, and thoroughly verified project.**
