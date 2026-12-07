/* AURA // glass audio client v3 (YouTube IFrame engine) */
"use strict";

// ───────── Config & data ─────────
const API = window.AURA_API || (/^https?:$/.test(location.protocol) ? location.origin : "http://127.0.0.1:5000");
const U = (id, w = 500) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`;
const PLAYLISTS = [
  { title: "Cyberpunk Neon Drift", q: "Cyberpunk Synthwave Electronic Hits", desc: "Analog arpeggios and driving bass.", by: "Aura Editorial", cover: U("photo-1508700115892-45ecd05ae2ad") },
  { title: "Midnight Lo-Fi Echoes", q: "Lo-Fi Hip Hop Chill Beats", desc: "Vinyl crackle and rain-soaked chords.", by: "Chill Beats Collective", cover: U("photo-1514525253161-7a46d19cd819") },
  { title: "Deep Synthetics 432Hz", q: "Ambient Electronic Flow State Focus", desc: "Flow-state audio for deep work.", by: "NeuroSound Labs", cover: U("photo-1618005182384-a83a8bd57fbe") },
  { title: "Ethereal Ambient Dreams", q: "Ethereal Ambient Space Soundscape", desc: "Holographic pads, crystal acoustics.", by: "Sound Sanctum", cover: U("photo-1501386761578-eac5c94b800a") },
  { title: "Retro Glass Odyssey", q: "Nu Disco Funk Dance Hits", desc: "Funk basslines and glittering grooves.", by: "Club Velvet", cover: U("photo-1492684223066-81342ee5ff30") }
];
const ARTISTS = [
  { id: "a1", name: "The Weeknd", genre: "R&B / Synthwave", fans: "105M monthly listeners", img: U("photo-1534528741775-53994a69daeb", 300), on: true },
  { id: "a2", name: "Daft Punk", genre: "Electronic / French House", fans: "24M monthly listeners", img: U("photo-1507003211169-0a1dd7228f2d", 300), on: false },
  { id: "a3", name: "Coldplay", genre: "Alt Rock / Pop", fans: "78M monthly listeners", img: U("photo-1517841905240-472988babdf9", 300), on: true },
  { id: "a4", name: "Hans Zimmer", genre: "Cinematic / Score", fans: "18M monthly listeners", img: U("photo-1524504388940-b1c1722653e1", 300), on: false }
];
const GENRES = [
  { name: "Cyberpunk", stat: "128 stations", cls: "g-cyber", q: "Cyberpunk music" },
  { name: "Lo-Fi Chill", stat: "245 stations", cls: "g-lofi", q: "Lo-Fi hip hop beats" },
  { name: "Deep Ambient", stat: "94 stations", cls: "g-deep", q: "Deep ambient music" },
  { name: "Analog Waves", stat: "68 stations", cls: "g-ambient", q: "Synthwave retrowave" },
  { name: "Spatial 3D", stat: "152 stations", cls: "g-spatial", q: "8d audio spatial" },
  { name: "Minimal Tech", stat: "110 stations", cls: "g-techno", q: "Minimal techno" },
  { name: "Cinematic Score", stat: "82 stations", cls: "g-cyber", q: "Cinematic soundtrack" },
  { name: "Vaporwave", stat: "140 stations", cls: "g-lofi", q: "Vaporwave electronic" },
  { name: "Progressive Trance", stat: "95 stations", cls: "g-deep", q: "Progressive trance" }
];
const STATIONS = [
  { title: "Deep Ambient Chill", q: "Deep ambient electronic chill", img: U("photo-1518709268805-4e9042af9f23", 300) },
  { title: "Synthwave Highway", q: "Synthwave 80s retrowave neon", img: U("photo-1618005182384-a83a8bd57fbe", 300) },
  { title: "Binaural Focus Alpha", q: "Binaural focus 432hz study", img: U("photo-1508700115892-45ecd05ae2ad", 300) }
];

// ───────── Helpers ─────────
const el = new Proxy({}, { get: (c, k) => (c[k] ??= document.getElementById(k)) });
const $ = s => document.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = s => String(s ?? "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
const fmt = s => { if (!isFinite(s) || s < 0) return "0:00"; s = Math.floor(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, "0"); return h ? `${h}:${String(m).padStart(2, "0")}:${x}` : `${m}:${x}`; };
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem("aura:" + k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem("aura:" + k, JSON.stringify(v)); } catch { /* storage full or blocked */ } } };
let iconFrame; const icons = () => { cancelAnimationFrame(iconFrame); iconFrame = requestAnimationFrame(() => window.lucide?.createIcons()); };
async function api(path, signal) { const r = await fetch(API + path, { signal }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }
const cover = t => {
  if (!t) return "";
  if (t.thumbnailUrl) return t.thumbnailUrl.startsWith("http") ? t.thumbnailUrl : (API + t.thumbnailUrl);
  if (t.cover && !t.cover.includes("hqdefault.jpg")) return t.cover.startsWith("http") ? t.cover : (API + t.cover);
  return `${API}/api/thumbnail/${t.videoId}.jpg`;
};
const img = (t, cls) => `<img class="${cls}" src="${esc(cover(t))}" data-vid="${t.videoId}" alt="" loading="lazy" decoding="async">`;
const debounce = (fn, ms) => { let id; return (...a) => { clearTimeout(id); id = setTimeout(() => fn(...a), ms); }; };

// Cover fallback chain (error events don't bubble, so capture)
document.addEventListener("error", e => {
  const i = e.target; if (!(i instanceof HTMLImageElement) || !i.dataset.vid) return;
  const n = +(i.dataset.n || 0); i.dataset.n = n + 1;
  if (n === 0) i.src = `${API}/api/thumbnail/${i.dataset.vid}.jpg`;
  else if (n === 1) i.src = `https://i.ytimg.com/vi/${i.dataset.vid}/hqdefault.jpg`;
}, true);

// ───────── State ─────────
const state = {
  user: null, recommendations: null,
  tracks: [], results: [], dropSongs: [], suggestions: [], queue: store.get("queue", []), past: [],
  current: store.get("current", null), liked: store.get("liked", []), history: store.get("history", []),
  following: store.get("following", ARTISTS.filter(a => a.on).map(a => a.id)),
  shuffle: false, repeat: "off", volume: store.get("volume", 0.75), muted: false,
  tab: "home", sub: "all", vis: "waves", fx: "ambient", dropIndex: -1, dragging: false, errors: 0,
  lyrics: { id: null, synced: false, lines: [], active: -1 }
};
const isLiked = id => state.liked.some(t => t.videoId === id);
const findTrack = id => [
  state.results,
  state.tracks,
  state.recommendations?.jump || [],
  state.recommendations?.trending || [],
  state.queue,
  state.liked,
  state.history,
  state.dropSongs
].flat().find(t => t?.videoId === id);

const listFor = n => ({
  tracks: state.tracks,
  trending: (state.recommendations?.trending && state.recommendations.trending.length) ? state.recommendations.trending : state.tracks,
  charts: state.tracks,
  recommendations: state.recommendations?.jump || [],
  search: state.results,
  liked: state.liked,
  history: state.history,
  queue: state.queue,
  drop: state.dropSongs
}[n] || state.tracks);

// ───────── Firebase Auth & Cloud Firestore ─────────
const firebaseConfig = {
  apiKey: "AIzaSyDgSKo2p6J-YwQKPS9wpd24Y9z_eLwONms",
  authDomain: "aura-music-a2e6b.firebaseapp.com",
  projectId: "aura-music-a2e6b",
  storageBucket: "aura-music-a2e6b.firebasestorage.app",
  messagingSenderId: "174993280164",
  appId: "1:174993280164:web:830d2253d1b954d3742a31",
  measurementId: "G-YJH2KKNL6Z"
};

let fbApp, fbAuth, fbDb;
try {
  if (window.firebase) {
    fbApp = firebase.initializeApp(firebaseConfig);
    fbAuth = firebase.auth();
    fbDb = firebase.firestore();
  }
} catch (e) {
  console.warn("Firebase initialization warning:", e);
}

async function syncFromCloud(u) {
  if (!fbDb || !u) return;
  try {
    const likedSnap = await fbDb.collection("users").doc(u.uid).collection("liked_songs").limit(100).get();
    const cloudLiked = likedSnap.docs.map(d => d.data());
    const map = new Map();
    cloudLiked.forEach(t => map.set(t.videoId, t));
    state.liked.forEach(t => {
      if (!map.has(t.videoId)) {
        map.set(t.videoId, t);
        fbDb.collection("users").doc(u.uid).collection("liked_songs").doc(t.videoId).set(t).catch(() => {});
      }
    });
    state.liked = [...map.values()];
    store.set("liked", state.liked);
    renderLiked();
    syncLikes();

    const histSnap = await fbDb.collection("users").doc(u.uid).collection("history").limit(50).get();
    const cloudHist = histSnap.docs.map(d => d.data());
    if (cloudHist.length) {
      const histMap = new Map();
      cloudHist.forEach(t => histMap.set(t.videoId, t));
      state.history.forEach(t => {
        if (!histMap.has(t.videoId)) {
          histMap.set(t.videoId, t);
          fbDb.collection("users").doc(u.uid).collection("history").doc(t.videoId).set(t).catch(() => {});
        }
      });
      state.history = [...histMap.values()].slice(0, 50);
      store.set("history", state.history);
      renderHistory();
    }
  } catch (err) {
    console.warn("Cloud sync warning:", err);
  }
}

function initAuth() {
  if (!fbAuth) return;
  fbAuth.onAuthStateChanged(async u => {
    state.user = u;
    if (u) {
      el.googleLoginBtn?.classList.add("hide");
      el.userProfileGlass?.classList.remove("hide");
      if (el.userAvatar) el.userAvatar.src = u.photoURL || "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=120&h=120&q=80";
      if (el.userName) el.userName.textContent = u.displayName || u.email?.split("@")[0] || "User";
      if (el.userTier) el.userTier.textContent = "Synced to Cloud";
      icons();
      toast(`Signed in as ${u.displayName || "User"}`, "user-check");
      await syncFromCloud(u);
      loadRecommendations();
    } else {
      el.googleLoginBtn?.classList.remove("hide");
      el.userProfileGlass?.classList.add("hide");
      icons();
      loadRecommendations();
    }
  });

  if (el.googleLoginBtn) {
    el.googleLoginBtn.onclick = async () => {
      try {
        const provider = new firebase.auth.GoogleAuthProvider();
        await fbAuth.signInWithPopup(provider);
      } catch (err) {
        console.error("Google sign-in error:", err);
        if (err.code !== "auth/popup-closed-by-user") {
          toast(err.message || "Sign in failed", "alert-circle");
        }
      }
    };
  }

  if (el.signOutBtn) {
    el.signOutBtn.onclick = async e => {
      e.stopPropagation();
      try {
        await fbAuth.signOut();
        toast("Signed out", "log-out");
      } catch (err) {
        console.error("Sign-out error:", err);
      }
    };
  }
}

// ───────── Toasts ─────────
function toast(msg, icon = "check") {
  const box = el.toastContainer;
  if ($$(".toast", box).some(t => t.dataset.m === msg)) return;
  while (box.children.length >= 3) box.firstChild.remove();
  const t = document.createElement("div"); t.className = "toast"; t.dataset.m = msg;
  t.innerHTML = `<i data-lucide="${icon}"></i><span>${esc(msg)}</span>`; box.append(t); icons();
  setTimeout(() => { t.style.cssText += "transition:opacity .3s,transform .3s;opacity:0;transform:translateX(40px)"; setTimeout(() => t.remove(), 300); }, 2400);
}

// ───────── Renderers ─────────
const row = (t, i, o = {}) => `
  <tr class="track-row${state.current?.videoId === t.videoId ? " is-playing" : ""}" data-act="play" data-id="${t.videoId}" data-list="${o.list || "tracks"}" tabindex="0">
    <td class="td-rank-num"><span class="track-index-num">${i + 1}</span><span class="track-hover-play"><i data-lucide="play" class="fill-current"></i></span></td>
    <td><div class="track-cell-flex">${img(t, "table-track-thumb")}<div class="track-meta-wrap"><span class="track-title-text">${esc(t.title)}</span><span class="track-artist-text">${esc(t.artist)}</span></div></div></td>
    <td class="td-album-text${o.hm ? " hide-mobile" : ""}">${esc(t.album)}</td>
    ${o.mid ? `<td class="td-plays-text${o.hm ? " hide-mobile" : ""}">${o.mid}</td>` : ""}
    <td class="td-time-text">${fmt(t.duration)}</td>
    <td><div class="track-action-cell"><button class="track-action-btn${isLiked(t.videoId) ? " liked" : ""}" data-act="like" data-id="${t.videoId}" aria-label="Like"><i data-lucide="heart"></i></button><button class="track-action-btn" data-act="download" data-id="${t.videoId}" aria-label="Download MP3" title="Download MP3"><i data-lucide="download"></i></button>${o.q ? `<button class="track-action-btn" data-act="queue" data-id="${t.videoId}" aria-label="Add to queue"><i data-lucide="plus"></i></button>` : ""}</div></td>
  </tr>`;
const item = (t, list, right = "") => `
  <div class="queue-item" data-act="play" data-id="${t.videoId}" data-list="${list}" tabindex="0">
    <div class="queue-item-meta">${img(t, "queue-thumb")}<div class="queue-texts"><h4>${esc(t.title)}</h4><p>${esc(t.artist)}</p></div></div>
    <span style="font-size:.75rem;color:var(--text-tertiary)">${right || fmt(t.duration)}</span>
  </div>`;
const empty = (msg, cols = 6) => `<tr><td colspan="${cols}" style="text-align:center;padding:36px;color:var(--text-tertiary)">${msg}</td></tr>`;

async function loadRecommendations() {
  try {
    const uid = state.user?.uid || "";
    const clientArtists = [...new Set([
      ...state.history.map(t => t.artist).filter(Boolean),
      ...state.liked.map(t => t.artist).filter(Boolean),
      ...state.following.map(id => ARTISTS.find(a => a.id === id)?.name).filter(Boolean)
    ])].slice(0, 5);

    const q = new URLSearchParams();
    if (uid) q.set("userId", uid);
    if (clientArtists.length) q.set("recentArtists", clientArtists.join(","));

    const data = await api(`/api/recommendations?${q.toString()}`);
    if (data && data.ok) {
      state.recommendations = data;
      if (!state.tracks.length && Array.isArray(data.trending) && data.trending.length) {
        state.tracks = data.trending;
        if (!state.queue.length) state.queue = [...state.tracks];
        if (!state.current && state.tracks[0]) updateHero(state.tracks[0], false);
      }
      renderJump();
      renderTracks();
    }
  } catch (err) {
    console.warn("Could not load recommendations:", err);
  }
}

function renderJump() {
  if (state.results.length) {
    el.quickJumpGrid.innerHTML = state.results.map(t => `
      <div class="quick-jump-card" data-act="play" data-id="${t.videoId}" data-list="search" tabindex="0">
        ${img(t, "quick-card-art")}<div class="quick-card-info"><h4 class="quick-card-title">${esc(t.title)}</h4><p class="quick-card-sub">${esc(t.artist)}</p></div>
        <button class="quick-card-play-btn" aria-label="Play ${esc(t.title)}"><i data-lucide="play" class="fill-current"></i></button>
      </div>`).join("");
    el.jumpTitle.textContent = "Search results";
  } else {
    const jumpList = state.recommendations?.jump || [];
    if (jumpList.length) {
      el.quickJumpGrid.innerHTML = jumpList.map(t => `
        <div class="quick-jump-card" data-act="play" data-id="${t.videoId}" data-list="recommendations" tabindex="0">
          ${img(t, "quick-card-art")}<div class="quick-card-info"><h4 class="quick-card-title">${esc(t.title)}</h4><p class="quick-card-sub">${esc(t.artist)}</p></div>
          <button class="quick-card-play-btn" aria-label="Play ${esc(t.title)}"><i data-lucide="play" class="fill-current"></i></button>
        </div>`).join("");
      const isPersonalized = state.recommendations?.type === "personalized";
      const uName = state.user?.displayName ? state.user.displayName.split(" ")[0] : "";
      el.jumpTitle.textContent = isPersonalized ? (uName ? `Jump back in, ${uName}` : "Jump back in") : "Community Favorites";
    } else {
      el.quickJumpGrid.innerHTML = "";
      el.jumpTitle.textContent = "Jump back in";
    }
  }
  icons();
}

function renderTracks() {
  const ts = state.tracks;
  const trendingList = (state.recommendations?.trending && state.recommendations.trending.length)
    ? state.recommendations.trending
    : ts;

  el.trendingTracklist.innerHTML = trendingList.slice(0, 15).map((t, i) => row(t, i, { list: "trending", mid: "🔥 Hot" })).join("") || empty("No trending data");
  el.chartsFullTracklist.innerHTML = ts.map((t, i) => row(t, i, { list: "charts", mid: "▲ Chart" })).join("") || empty("No chart data");
  icons();
}
function renderLiked() {
  const n = state.liked.length;
  el.favTrackCountDisplay.textContent = `${n} song${n === 1 ? "" : "s"}`;
  el.likedCountBadge.textContent = n; el.libTrackCount.textContent = n;
  el.likedSongsTracklist.innerHTML = n ? state.liked.map((t, i) => row(t, i, { list: "liked" })).join("") : empty("No liked songs yet. Tap a heart on any track.", 5);
  renderLibrary(); icons();
}
function renderHistory() {
  el.libHistoryCount.textContent = state.history.length;
  el.historyListContainer.innerHTML = state.history.length ? state.history.map(t => item(t, "history")).join("") : `<p style="padding:24px;text-align:center;color:var(--text-tertiary)">Nothing played yet.</p>`;
  renderLibrary(); icons();
}
function renderLibrary() {
  const box = el.libraryContentArea, none = m => `<p style="padding:24px;text-align:center;color:var(--text-tertiary)">${m}</p>`;
  if (state.sub === "all") box.innerHTML = `<div class="quick-jump-grid">${PLAYLISTS.map(p => `
    <div class="quick-jump-card" data-act="query" data-q="${esc(p.q)}" tabindex="0"><img class="quick-card-art" src="${p.cover}" alt="" loading="lazy"><div class="quick-card-info"><h4 class="quick-card-title">${p.title}</h4><p class="quick-card-sub">${p.by}</p></div><button class="quick-card-play-btn" aria-label="Play ${p.title}"><i data-lucide="play" class="fill-current"></i></button></div>`).join("")}</div>`;
  else { const l = state.sub === "liked" ? state.liked : state.history; box.innerHTML = l.length ? `<div class="glass-panel">${l.map(t => item(t, state.sub === "liked" ? "liked" : "history")).join("")}</div>` : none("Nothing here yet."); }
  icons();
}
function renderQueue() {
  const cur = state.current, q = state.queue, i = q.findIndex(t => t.videoId === cur?.videoId);
  el.queueCurrentItem.innerHTML = cur ? `${img(cur, "queue-thumb")}<div class="queue-texts"><h4>${esc(cur.title)}</h4><p>${esc(cur.artist)}</p></div>` : `<div class="queue-texts"><p>Nothing playing</p></div>`;
  const next = i >= 0 ? q.slice(i + 1) : q;
  el.queueListItems.innerHTML = next.slice(0, 50).map(t => item(t, "queue")).join("") || `<p style="padding:16px;color:var(--text-tertiary)">Queue is empty.</p>`;
  el.queueCount.textContent = `${next.length} track${next.length === 1 ? "" : "s"}`; el.dockQueueBadge.textContent = next.length;
  icons();
}
function renderStatic() {
  const follow = a => `<button class="mini-artist-btn${state.following.includes(a.id) ? " following" : ""}" data-act="follow" data-id="${a.id}">${state.following.includes(a.id) ? "Following" : "Follow"}</button>`;
  if (el.miniArtistsList) el.miniArtistsList.innerHTML = ARTISTS.map(a => `<div class="mini-artist-row" data-act="query" data-q="${a.name}" tabindex="0"><div class="mini-artist-info"><img class="mini-artist-avatar" src="${a.img}" alt="" loading="lazy"><div><div class="mini-artist-name">${a.name}</div><div class="mini-artist-genre">${a.genre}</div></div></div>${follow(a)}</div>`).join("");
  if (el.artistsFullGrid) el.artistsFullGrid.innerHTML = ARTISTS.map(a => `<div class="artist-page-card glass-panel" data-act="query" data-q="${a.name}" tabindex="0"><img class="artist-avatar-lg" src="${a.img}" alt="" loading="lazy"><h3 style="font-size:1.1rem;font-weight:700">${a.name}</h3><p style="font-size:.78rem;color:var(--text-tertiary);margin:4px 0 12px">${a.fans}</p>${follow(a)}</div>`).join("");
}
function renderOnce() {
  if (el.genreGrid) el.genreGrid.innerHTML = GENRES.slice(0, 6).map(g => `<div class="genre-tile ${g.cls}" data-act="query" data-q="${esc(g.q)}" tabindex="0"><div class="genre-bg-glow"></div><span class="genre-name">${g.name}</span><span class="genre-stat">${g.stat}</span></div>`).join("");
  if (el.fullMoodCategoryGrid) el.fullMoodCategoryGrid.innerHTML = GENRES.map(g => `<div class="mood-card-full ${g.cls}" data-act="query" data-q="${esc(g.q)}" tabindex="0"><div class="genre-name">${g.name}</div><div class="genre-stat">${g.stat}</div></div>`).join("");
  if (el.radioStationsGrid) el.radioStationsGrid.innerHTML = STATIONS.map(s => `<div class="radio-station-card glass-panel"><div class="radio-station-top"><img class="radio-station-thumb" src="${s.img}" alt="" loading="lazy"><div><h4>${s.title}</h4><span style="font-size:.75rem;color:#10b981">● Live mix</span></div></div><button class="glass-btn btn-primary-gradient" data-act="query" data-q="${esc(s.q)}"><i data-lucide="radio"></i> Tune in</button></div>`).join("");
}
function syncNowPlaying() {
  const id = state.current?.videoId;
  $$(".track-row[data-id]").forEach(r => r.classList.toggle("is-playing", r.dataset.id === id));
}
function syncLikes() {
  $$("[data-act=like]").forEach(b => b.classList.toggle("liked", isLiked(b.dataset.id)));
  const on = !!state.current && isLiked(state.current.videoId);
  el.playerLikeBtn.classList.toggle("liked", on); el.playerLikeBtn.setAttribute("aria-pressed", on);
  const target = state.current || state.tracks[0];
  const heroLiked = target && isLiked(target.videoId);
  el.heroSaveBtn?.classList.toggle("liked", !!heroLiked);
  el.heroSaveBtn?.classList.toggle("active", !!heroLiked);
}

// ───────── Client-Side Audio Cache & Prefetch Engine (LRU 50 Limit) ─────────
const AUDIO_CACHE_NAME = "aura-audio-cache-v1";
const MAX_BROWSER_CACHE = 50;

const BrowserCache = {
  async getCache() {
    if (!("caches" in window)) return null;
    try { return await caches.open(AUDIO_CACHE_NAME); } catch (e) { return null; }
  },

  getLRUList() {
    return store.get("cache_lru", []);
  },

  saveLRUList(list) {
    store.set("cache_lru", list);
  },

  async getAudioBlobUrl(videoId) {
    const cache = await this.getCache();
    if (!cache) return null;
    try {
      const req = new Request(`${API}/api/audio/${videoId}.mp3`);
      const match = await cache.match(req);
      if (match) {
        const blob = await match.blob();
        if (blob && blob.size > 80000) {
          let lru = this.getLRUList().filter(x => x.videoId !== videoId);
          lru.unshift({ videoId, timestamp: Date.now() });
          this.saveLRUList(lru);
          return URL.createObjectURL(blob);
        }
      }
    } catch (err) {
      console.warn("BrowserCache match error:", err);
    }
    return null;
  },

  async putAudio(videoId, trackInfo) {
    const cache = await this.getCache();
    if (!cache) return;
    try {
      const url = `${API}/api/audio/${videoId}.mp3`;
      const req = new Request(url);
      const match = await cache.match(req);
      if (match) return;

      const res = await fetch(url);
      if (!res.ok) return;
      await cache.put(req, res.clone());

      let lru = this.getLRUList().filter(x => x.videoId !== videoId);
      lru.unshift({
        videoId,
        timestamp: Date.now(),
        title: trackInfo?.title || "",
        artist: trackInfo?.artist || ""
      });

      // Strict LRU 50 limit!
      while (lru.length > MAX_BROWSER_CACHE) {
        const oldest = lru.pop();
        if (oldest?.videoId) {
          try {
            await cache.delete(new Request(`${API}/api/audio/${oldest.videoId}.mp3`));
          } catch (_) {}
        }
      }
      this.saveLRUList(lru);
      console.log(`[BrowserCache] Stored track ${videoId} (Total in cache: ${lru.length}/${MAX_BROWSER_CACHE})`);
    } catch (err) {
      console.warn("BrowserCache put error:", err);
    }
  },

  prefetch(track) {
    if (!track?.videoId) return;
    clearTimeout(this._prefetchTimer);
    // Delay prefetch until current track has been playing stably for 25 seconds
    this._prefetchTimer = setTimeout(async () => {
      if (!playerIsPlaying) return;
      try {
        const cache = await this.getCache();
        if (!cache) return;
        const req = new Request(`${API}/api/audio/${track.videoId}.mp3`);
        const hit = await cache.match(req);
        if (!hit) {
          console.log("[BrowserCache] Prefetching next track into browser cache:", track.title);
          await api(`/api/cache/trigger/${track.videoId}`).catch(() => {});
          setTimeout(() => {
            this.putAudio(track.videoId, track);
          }, 8000);
        }
      } catch (_) {}
    }, 25000);
  }
};

function logTrackPlayTelemetry(track, extra = {}) {
  if (!track?.videoId) return;
  const payload = {
    videoId: track.videoId,
    title: track.title,
    artist: track.artist,
    album: track.album || "Single",
    duration: track.duration || 0,
    source: currentSource,
    userId: state.user?.uid || "guest",
    userName: state.user?.displayName || "Guest",
    liked: isLiked(track.videoId),
    ...extra
  };
  fetch(`${API}/api/metadata/log`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).catch(() => {});
}

function downloadTrackFile(track) {
  const t = track || state.current;
  if (!t?.videoId) {
    toast("Select a song to download", "alert-circle");
    return;
  }
  toast(`Downloading “${t.title}”…`, "download");
  const url = `${API}/api/download/${t.videoId}.mp3?title=${encodeURIComponent(t.title)}&artist=${encodeURIComponent(t.artist)}`;
  const a = document.createElement("a");
  a.href = url;
  a.download = `${t.title} - ${t.artist}.mp3`;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => a.remove(), 1000);
  logTrackPlayTelemetry(t, { action: "download" });
}

// ───────── YouTube IFrame Audio Engine ─────────
let ytPlayer = null;
let ytReady = false;
let ytTicker = null;
let pendingTrack = null;
let loadedId = null; // videoId currently loaded in the iframe
let lastPlayTime = 0;
let playerIsPlaying = false;
let pauseRecovering = false;

// ───────── Hybrid Native Audio Engine (for cached MP3s) ─────────
const nativeAudio = new Audio();
let currentSource = "yt"; // "yt" | "cached"

nativeAudio.addEventListener("play", () => {
  playerIsPlaying = true;
  updatePlayIcons(true);
  startYtTicker();
});
nativeAudio.addEventListener("playing", () => {
  playerIsPlaying = true;
  updatePlayIcons(true);
  startYtTicker();
});
nativeAudio.addEventListener("pause", () => {
  if (currentSource === "cached") {
    playerIsPlaying = false;
    updatePlayIcons(false);
  }
});
nativeAudio.addEventListener("ended", () => {
  if (currentSource === "cached") {
    playerIsPlaying = false;
    updatePlayIcons(false);
    step(1, true);
  }
});
nativeAudio.addEventListener("timeupdate", () => {
  if (currentSource === "cached" && !state.dragging) {
    const c = nativeAudio.currentTime || 0;
    const d = currentDuration();
    if (d > 0) {
      setFill((c / d) * 100);
      el.playerCurrentTime.textContent = fmt(c);
      highlightLyric(c);
      el.playerTotalTime.textContent = fmt(d);
    }
  }
});
nativeAudio.addEventListener("error", e => {
  console.warn("nativeAudio error, falling back to YouTube:", e);
  if (currentSource === "cached" && state.current) {
    currentSource = "yt";
    playInPlayer(state.current);
  }
});

function playInPlayer(t) {
  if (!t?.videoId) return;

  // If this track is already playing smoothly, do not reload it (prevents 1-2s freeze and replay)
  if (loadedId === t.videoId && ytReady && ytPlayer && typeof ytPlayer.getPlayerState === "function") {
    try {
      const s = ytPlayer.getPlayerState();
      if (s === 1) return; // already playing smoothly
      if (s === 2 || s === -1 || s === 5) {
        ytPlayer.playVideo();
        return;
      }
    } catch (_) {}
  }

  // Prevent duplicate load calls firing within 800ms
  const now = Date.now();
  if (loadedId === t.videoId && now - lastPlayTime < 800) return;
  lastPlayTime = now;
  loadedId = t.videoId;

  if (ytPlayer && ytReady && typeof ytPlayer.loadVideoById === "function") {
    try {
      pauseRecovering = false;
      playerIsPlaying = true;
      updatePlayIcons(true);
      // loadVideoById automatically starts playback. Calling playVideo() simultaneously causes duplicate play race conditions.
      ytPlayer.loadVideoById({
        videoId: t.videoId,
        startSeconds: 0
      });
      ytPlayer.setVolume(state.muted ? 0 : Math.round(state.volume * 100));
      startYtTicker();
    } catch (e) {
      console.warn("loadVideoById error:", e);
      playerIsPlaying = false;
      updatePlayIcons(false);
    }
  } else {
    pendingTrack = t;
    if (!ytPlayer) createYTPlayer();
  }
}

function createYTPlayer() {
  if (ytPlayer || !window.YT || !window.YT.Player) return;
  const target = document.getElementById("ytAudioPlayer");
  if (!target) return;
  try {
    const playerVars = {
      autoplay: 1,
      controls: 0,
      disablekb: 1,
      enablejsapi: 1,
      fs: 0,
      playsinline: 1,
      rel: 0,
      iv_load_policy: 3,
      modestbranding: 1
    };
    if (/^https?:$/.test(location.protocol)) {
      playerVars.origin = location.origin;
    }
    ytPlayer = new YT.Player("ytAudioPlayer", {
      width: "100%",
      height: "100%",
      host: "https://www.youtube.com",
      playerVars,
      events: {
        onReady: () => {
          console.log("YouTube Player is ready");
          ytReady = true;
          try {
            const ifr = ytPlayer.getIframe?.();
            if (ifr) {
              ifr.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture");
              ifr.setAttribute("loading", "eager");
            }
          } catch (_) {}
          try { ytPlayer.setVolume(state.muted ? 0 : Math.round(state.volume * 100)); } catch (_) {}
          if (pendingTrack) {
            const pt = pendingTrack;
            pendingTrack = null;
            playInPlayer(pt);
          }
        },
        onStateChange: e => {
          console.log("YouTube State:", e.data);
          if (e.data === 1) {            // PLAYING
            pauseRecovering = false;
            playerIsPlaying = true;
            state.errors = 0;
            updatePlayIcons(true);
            startYtTicker();
          } else if (e.data === 2) {     // PAUSED
            // Involuntary mobile auto-pause recovery (retry once; avoid getting stuck on Pause icon if blocked)
            if (playerIsPlaying && !pauseRecovering) {
              pauseRecovering = true;
              setTimeout(() => {
                if (playerIsPlaying && ytPlayer && typeof ytPlayer.playVideo === "function") {
                  try { ytPlayer.playVideo(); } catch (_) {}
                }
              }, 180);
              return;
            }
            pauseRecovering = false;
            playerIsPlaying = false;
            updatePlayIcons(false);
          } else if (e.data === 5) {     // CUED
            if (playerIsPlaying) {
              try { ytPlayer.playVideo(); } catch (_) {}
            }
          } else if (e.data === 0) {     // ENDED
            pauseRecovering = false;
            playerIsPlaying = false;
            updatePlayIcons(false);
            step(1, true);
          } else if (e.data === 3) {     // BUFFERING
            // maintain smooth state without flashing pause icons
          }
        },
        onError: async err => {
          console.warn("YouTube player error:", err.data);
          playerIsPlaying = false;
          const cur = state.current;
          updatePlayIcons(false);
          // Embedding disabled (101/150): try audio version once
          if ((err.data === 150 || err.data === 101) && cur && !cur._retried) {
            cur._retried = true;
            toast(`Finding alternative audio for “${cur.title}”…`, "disc");
            try {
              const res = await api(`/api/search?q=${encodeURIComponent(cur.title + " audio")}&limit=5`);
              const alt = (res.tracks || []).find(x => x.videoId !== cur.videoId);
              if (alt) {
                state.current = { ...alt, _retried: true };
                updatePlayerUI();
                playInPlayer(state.current);
                return;
              }
            } catch (_) {}
          }
          toast(`Could not stream “${cur?.title || "track"}”. Please pick another song.`, "alert-circle");
        }
      }
    });
  } catch (err) {
    console.warn("YouTube player init error:", err);
  }
}

// Auto-load YouTube IFrame API if not already present
if (!document.querySelector('script[src*="youtube.com/iframe_api"]')) {
  const ytScript = document.createElement("script");
  ytScript.src = "https://www.youtube.com/iframe_api";
  document.head.appendChild(ytScript);
}

if (window.YT && window.YT.Player) {
  createYTPlayer();
} else {
  const prevReady = window.onYouTubeIframeAPIReady;
  window.onYouTubeIframeAPIReady = () => {
    prevReady?.();
    createYTPlayer();
  };
}

function startYtTicker() {
  clearInterval(ytTicker);
  ytTicker = setInterval(() => {
    if (!playerIsPlaying) return;
    if (currentSource === "cached") {
      if (!state.dragging) {
        const c = nativeAudio.currentTime || 0;
        const d = currentDuration();
        if (d > 0) {
          setFill((c / d) * 100);
          el.playerCurrentTime.textContent = fmt(c);
          highlightLyric(c);
          el.playerTotalTime.textContent = fmt(d);
        }
      }
    } else if (ytReady && ytPlayer && typeof ytPlayer.getCurrentTime === "function") {
      try {
        const c = ytPlayer.getCurrentTime() || 0;
        const d = ytPlayer.getDuration() || state.current?.duration || 0;
        if (!state.dragging) {
          setFill(d ? (c / d) * 100 : 0);
          el.playerCurrentTime.textContent = fmt(c);
          highlightLyric(c);
        }
        if (d) el.playerTotalTime.textContent = fmt(d);
      } catch (_) {}
    }
  }, 250);
}

function isAudioPlaying() {
  if (currentSource === "cached") {
    return nativeAudio && !nativeAudio.paused && !nativeAudio.ended;
  }
  if (ytReady && ytPlayer && typeof ytPlayer.getPlayerState === "function") {
    try {
      const s = ytPlayer.getPlayerState();
      return s === 1 || s === 3;
    } catch (_) {}
  }
  return playerIsPlaying;
}

// ───────── Hero UI ─────────
function updateHeroPlayBtn() {
  if (!el.heroPlayBtn) return;
  if (!state.current) {
    el.heroPlayBtn.innerHTML = `<i data-lucide="play" class="fill-current"></i><span>Play spotlight</span>`;
    icons();
    return;
  }
  const on = isAudioPlaying();
  el.heroPlayBtn.innerHTML = on
    ? `<i data-lucide="pause" class="fill-current"></i><span>Pause</span>`
    : `<i data-lucide="play" class="fill-current"></i><span>Resume</span>`;
  icons();
}

function updateHero(t, isNowPlaying = false) {
  if (!t) return;
  if (isNowPlaying) {
    if (el.heroTag) el.heroTag.innerHTML = `<i data-lucide="disc-3" class="spin"></i> Now playing`;
    el.heroTitle.textContent = t.title;
    el.heroSubtitle.innerHTML = `By <strong>${esc(t.artist)}</strong> · ${t.durationText || fmt(t.duration) || ""}`;
    el.heroBgArt.style.backgroundImage = `url("${cover(t)}")`;
    if (el.heroDescription) el.heroDescription.textContent = "";
  } else {
    if (el.heroTag) el.heroTag.innerHTML = `<i data-lucide="flame"></i> Featured spotlight`;
    el.heroTitle.textContent = t.title;
    el.heroSubtitle.innerHTML = `By <strong>${esc(t.artist)}</strong> · ${t.durationText || fmt(t.duration) || ""}`;
    el.heroBgArt.style.backgroundImage = `url("${cover(t)}")`;
    if (el.heroDescription) el.heroDescription.textContent = "";
  }
  if (el.heroTrackArt) {
    el.heroTrackArt.src = cover(t);
    el.heroTrackArt.alt = t.title || "Album Art";
  }
  updateHeroPlayBtn();
  syncLikes();
  icons();
}

const currentDuration = () => {
  if (currentSource === "cached" && nativeAudio.duration && isFinite(nativeAudio.duration) && nativeAudio.duration > 0) {
    return nativeAudio.duration;
  }
  const ytDur = (ytReady && ytPlayer && typeof ytPlayer.getDuration === "function" ? ytPlayer.getDuration() : 0);
  if (ytDur && isFinite(ytDur) && ytDur > 0) return ytDur;
  return state.current?.duration || 0;
};
const currentTime = () => {
  if (currentSource === "cached") return (nativeAudio && isFinite(nativeAudio.currentTime)) ? nativeAudio.currentTime : 0;
  return (ytReady && ytPlayer && typeof ytPlayer.getCurrentTime === "function" ? ytPlayer.getCurrentTime() : 0) || 0;
};

// ───────── Player UI ─────────
function updatePlayerUI() {
  const t = state.current; if (!t) return;
  el.playerTrackName.textContent = t.title; el.playerTrackArtist.textContent = t.artist;
  el.playerTrackThumb.dataset.vid = t.videoId; el.playerTrackThumb.dataset.n = 0; el.playerTrackThumb.src = cover(t);
  el.playerTotalTime.textContent = fmt(currentDuration());
  el.lyricsTrackTitle.textContent = t.title; el.lyricsTrackArtist.textContent = t.artist;
  document.title = `${t.title} · ${t.artist}`;
  updateHero(t, isAudioPlaying());
  syncLikes();
}
function updatePlayIcons(forceState) {
  const on = typeof forceState === "boolean" ? forceState : isAudioPlaying();
  if (el.playerDock) el.playerDock.classList.toggle("is-playing", on);
  if (el.playerMasterPlayBtn) {
    el.playerMasterPlayBtn.innerHTML = on
      ? `<i data-lucide="pause" class="pause-icon fill-current"></i>`
      : `<i data-lucide="play" class="play-icon fill-current"></i>`;
    icons();
  }
  if ("mediaSession" in navigator) {
    try { navigator.mediaSession.playbackState = on ? "playing" : "paused"; } catch (_) {}
  }
  updateHeroPlayBtn();
}
function setFill(p) {
  el.progressBarFill.style.width = p + "%"; el.playerDock.style.setProperty("--seek", p + "%");
  el.progressBarContainer.setAttribute("aria-valuenow", Math.round(p));
}
function setVolume(v, save = true) {
  state.volume = clamp(v, 0, 1); state.muted = state.volume === 0;
  const vol = state.muted ? 0 : state.volume;
  nativeAudio.volume = vol;
  if (ytReady && ytPlayer && typeof ytPlayer.setVolume === "function") {
    try { ytPlayer.setVolume(Math.round(vol * 100)); } catch (_) {}
  }
  el.volumeSliderFill.style.width = (state.muted ? 0 : state.volume * 100) + "%";
  el.volumeSliderBar.setAttribute("aria-valuenow", Math.round(state.volume * 100));
  el.playerVolumeBtn.innerHTML = `<i data-lucide="${state.muted ? "volume-x" : state.volume < .4 ? "volume-1" : "volume-2"}"></i>`; icons();
  if (save) store.set("volume", state.volume);
}
function toggleMute() {
  if (!state.muted && !state.volume) state.volume = .5;
  state.muted = !state.muted;
  const vol = state.muted ? 0 : (state.volume || .5);
  nativeAudio.volume = vol;
  if (ytReady && ytPlayer && typeof ytPlayer.setVolume === "function") {
    try { ytPlayer.setVolume(Math.round(vol * 100)); } catch (_) {}
  }
  el.volumeSliderFill.style.width = (state.muted ? 0 : state.volume * 100) + "%";
  el.playerVolumeBtn.innerHTML = `<i data-lucide="${state.muted ? "volume-x" : "volume-2"}"></i>`; icons();
}
function seekTo(frac) {
  const d = currentDuration();
  const f = clamp(frac, 0, 1);
  const targetSec = d ? f * d : 0;
  setFill(f * 100);
  el.playerCurrentTime.textContent = fmt(targetSec);
  if (currentSource === "cached") {
    try {
      if (isFinite(targetSec)) nativeAudio.currentTime = targetSec;
    } catch (e) {
      console.warn("nativeAudio seek error:", e);
    }
  } else if (ytReady && ytPlayer && typeof ytPlayer.seekTo === "function") {
    try {
      ytPlayer.seekTo(targetSec, true);
    } catch (e) {
      console.warn("ytPlayer seek error:", e);
    }
  }
}

// ───────── Playback ─────────
function finishTrackSetup(t) {
  const curIdx = state.queue.findIndex(x => x.videoId === t.videoId);
  if (curIdx >= 0 && curIdx + 1 < state.queue.length) {
    const nextSong = state.queue[curIdx + 1];
    BrowserCache.prefetch(nextSong);
  }

  logTrackPlayTelemetry(t, { action: "play" });

  state.history = [t, ...state.history.filter(x => x.videoId !== t.videoId)].slice(0, 50);
  store.set("history", state.history);
  store.set("current", t);
  store.set("queue", state.queue.slice(0, 100));
  if (fbDb && state.user) {
    fbDb.collection("users").doc(state.user.uid).collection("history").doc(t.videoId).set({
      videoId: t.videoId, title: t.title || "", artist: t.artist || "", album: t.album || "", cover: cover(t), duration: t.duration || 0, durationText: t.durationText || ""
    }).catch(e => console.warn("Cloud history error:", e));
  }
  updatePlayerUI(); renderQueue(); renderHistory(); syncNowPlaying(); onTrackChange(t);
}

async function playTrack(t, list, back = false) {
  if (!t?.videoId) return;
  if (list) state.queue = [...list]; else if (!state.queue.some(x => x.videoId === t.videoId)) state.queue.push(t);
  if (!back && state.current && state.current.videoId !== t.videoId) state.past = [...state.past.slice(-49), state.current];
  state.current = t;

  // Stop any previous native audio
  try {
    nativeAudio.pause();
    nativeAudio.removeAttribute("src");
    nativeAudio.load();
  } catch (_) {}

  // 1. Check synchronously via LRU list before awaiting CacheStorage so user gesture stays intact for YouTube
  let cachedBlobUrl = null;
  if (BrowserCache.getLRUList().some(x => x.videoId === t.videoId)) {
    try {
      cachedBlobUrl = await BrowserCache.getAudioBlobUrl(t.videoId);
    } catch (_) {}
  }

  if (cachedBlobUrl) {
    currentSource = "cached";
    if (ytPlayer && ytReady) {
      try { ytPlayer.pauseVideo(); } catch (_) {}
    }
    nativeAudio.src = cachedBlobUrl;
    nativeAudio.volume = state.muted ? 0 : state.volume;
    nativeAudio.play().then(() => {
      playerIsPlaying = true;
      updatePlayIcons(true);
      startYtTicker();
    }).catch(e => {
      console.warn("Browser cache play error, fallback to YouTube:", e);
      currentSource = "yt";
      playInPlayer(t);
    });
    toast(`Playing from device cache: ${t.title}`, "zap");
    finishTrackSetup(t);
    return;
  }

  // 2. Online streaming: Play INSTANTLY via YouTube player within active user touch gesture!
  currentSource = "yt";
  toast(`Playing “${t.title}”…`, "disc");
  playInPlayer(t);
  finishTrackSetup(t);

  // 3. Background caching: trigger server to prepare MP3 for future 0ms cache & download
  setTimeout(() => {
    api(`/api/cache/trigger/${t.videoId}`).catch(() => {});
    setTimeout(() => {
      BrowserCache.putAudio(t.videoId, t);
    }, 6000);
  }, 1000);
}

function togglePlay() {
  if (!state.current) {
    if (state.tracks && state.tracks[0]) return playTrack(state.tracks[0], state.tracks);
    return;
  }
  if (currentSource === "cached") {
    if (nativeAudio.paused) {
      playerIsPlaying = true;
      updatePlayIcons(true);
      nativeAudio.play().then(() => {
        startYtTicker();
      }).catch(err => {
        console.warn("Native audio play failed:", err);
        currentSource = "yt";
        playInPlayer(state.current);
      });
    } else {
      playerIsPlaying = false;
      nativeAudio.pause();
      updatePlayIcons(false);
    }
    return;
  }
  // YouTube source (only resume via playVideo() if this exact videoId is already loaded)
  if (ytReady && ytPlayer && loadedId === state.current.videoId) {
    try {
      const s = typeof ytPlayer.getPlayerState === "function" ? ytPlayer.getPlayerState() : -1;
      if (s === 1) { // Currently playing -> pause
        pauseRecovering = false;
        playerIsPlaying = false;
        ytPlayer.pauseVideo();
        updatePlayIcons(false);
      } else if (s === 2 || s === 5 || s === 0) { // Paused, cued, or ended -> resume
        pauseRecovering = false;
        playerIsPlaying = true;
        ytPlayer.playVideo();
        updatePlayIcons(true);
        startYtTicker();
      } else {
        playTrack(state.current);
      }
      return;
    } catch (_) {
      playTrack(state.current);
      return;
    }
  }
  playTrack(state.current);
}
function step(dir, auto = false) {
  const q = state.queue; if (!q.length) return;
  if (auto && state.repeat === "one") {
    if (currentSource === "cached") {
      try { nativeAudio.currentTime = 0; nativeAudio.play().catch(() => {}); } catch (_) {}
      return;
    }
    if (ytReady && ytPlayer && typeof ytPlayer.seekTo === "function") {
      ytPlayer.seekTo(0, true);
      ytPlayer.playVideo();
      return;
    }
  }
  let i = q.findIndex(t => t.videoId === state.current?.videoId);
  if (dir < 0) {
    if (currentTime() > 3) {
      seekTo(0);
      return;
    }
    const p = state.past.pop(); if (p) return playTrack(p, null, true);
    i = (i - 1 + q.length) % q.length;
  } else if (state.shuffle && q.length > 1) {
    let n; do n = Math.floor(Math.random() * q.length); while (n === i); i = n;
  } else {
    i++; if (i >= q.length) { if (auto && state.repeat === "off") return; i = 0; }
  }
  playTrack(q[i], null, dir < 0);
}
function toggleLike(t) {
  if (!t) return;
  const had = isLiked(t.videoId);
  state.liked = had ? state.liked.filter(x => x.videoId !== t.videoId) : [t, ...state.liked];
  store.set("liked", state.liked); renderLiked(); syncLikes(); toast(had ? "Removed from liked songs" : "Added to liked songs", "heart");
  if (fbDb && state.user) {
    const ref = fbDb.collection("users").doc(state.user.uid).collection("liked_songs").doc(t.videoId);
    if (had) {
      ref.delete().catch(e => console.warn("Cloud unlike error:", e));
    } else {
      ref.set({
        videoId: t.videoId, title: t.title || "", artist: t.artist || "", album: t.album || "", cover: cover(t), duration: t.duration || 0, durationText: t.durationText || ""
      }).catch(e => console.warn("Cloud like error:", e));
    }
  }
}
function addToQueue(t) {
  if (!t) return;
  if (state.queue.some(x => x.videoId === t.videoId)) return toast("Already in queue", "list-music");
  state.queue.push(t); store.set("queue", state.queue.slice(0, 100)); renderQueue(); toast(`Queued: ${t.title}`, "plus");
}
function onTrackChange(t) {
  mediaSession(t); tint(t);
  if (el.lyricsModal.classList.contains("active")) loadLyrics(t);
}
function mediaSession(t) {
  if (!("mediaSession" in navigator)) return;
  navigator.mediaSession.metadata = new MediaMetadata({ title: t.title, artist: t.artist, album: t.album, artwork: [{ src: cover(t), sizes: "400x400" }] });
}
function initMediaKeys() {
  if (!("mediaSession" in navigator)) return;
  const set = (a, f) => { try { navigator.mediaSession.setActionHandler(a, f); } catch { /* unsupported */ } };
  set("play", togglePlay);
  set("pause", togglePlay);
  set("previoustrack", () => step(-1));
  set("nexttrack", () => step(1));
  set("seekbackward", () => {
    const c = currentTime();
    const d = currentDuration();
    if (d > 0) seekTo(Math.max(0, c - 10) / d);
  });
  set("seekforward", () => {
    const c = currentTime();
    const d = currentDuration();
    if (d > 0) seekTo(Math.min(d, c + 10) / d);
  });
  set("seekto", d => {
    const dur = currentDuration();
    if (dur > 0 && d.seekTime !== undefined) seekTo(d.seekTime / dur);
  });
}

// ───────── Dynamic colour from artwork ─────────
const sampler = document.createElement("canvas").getContext("2d", { willReadFrequently: true }); sampler.canvas.width = sampler.canvas.height = 8;
function tint(t) {
  const im = new Image(); im.crossOrigin = "anonymous";
  im.onload = () => {
    try {
      sampler.drawImage(im, 0, 0, 8, 8); const d = sampler.getImageData(0, 0, 8, 8).data; let r = 0, g = 0, b = 0;
      for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
      const n = d.length / 4; r /= n * 255; g /= n * 255; b /= n * 255;
      const mx = Math.max(r, g, b), mn = Math.min(r, g, b), c = mx - mn; if (c < .06) return;
      const h = (((mx === r ? ((g - b) / c) % 6 : mx === g ? (b - r) / c + 2 : (r - g) / c + 4) * 60) + 360) % 360;
      [["orb1", 0], ["orb2", 140], ["orb3", 260]].forEach(([id, o]) => { el[id].style.background = `radial-gradient(circle, hsl(${(h + o) % 360} 85% 60% / .55) 0%, transparent 70%)`; });
    } catch { /* tainted canvas: keep default orbs */ }
  };
  im.src = `${API}/api/thumbnail/${t.videoId}`;
}

// ───────── Lyrics ─────────
async function loadLyrics(t) {
  const box = el.lyricsLinesContainer; state.lyrics = { id: t.videoId, synced: false, lines: [], active: -1 };
  box.innerHTML = `<div class="lyric-line active">Loading lyrics…</div>`;
  try {
    const d = await api(`/api/lyrics/${t.videoId}`); if (state.lyrics.id !== t.videoId) return;
    state.lyrics = { ...state.lyrics, ...d };
    const flat = d.synced ? "" : ` style="filter:none;color:var(--text-secondary);cursor:default"`;
    box.innerHTML = d.lines.length ? d.lines.map((l, i) => `<div class="lyric-line"${flat} ${d.synced ? `data-act="lyric" data-t="${l.t}"` : ""} data-i="${i}">${esc(l.text)}</div>`).join("")
      : `<div class="lyric-line active">No lyrics for this track</div>`;
  } catch { if (state.lyrics.id === t.videoId) box.innerHTML = `<div class="lyric-line active">Lyrics unavailable right now</div>`; }
}
function highlightLyric(c) {
  const L = state.lyrics; if (!L.synced || !L.lines.length) return;
  let lo = 0, hi = L.lines.length - 1, idx = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (L.lines[m].t <= c + .25) { idx = m; lo = m + 1; } else hi = m - 1; }
  if (idx === L.active) return; L.active = idx;
  const nodes = el.lyricsLinesContainer.children;
  [...nodes].forEach((n, i) => n.classList.toggle("active", i === idx));
  if (idx >= 0 && el.lyricsModal.classList.contains("active") && !el.lyricsBodyContent.classList.contains("hide")) nodes[idx]?.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
}
let lastFocus;
function openModal(view = "lyrics") {
  lastFocus = document.activeElement; el.lyricsModal.classList.add("active"); setView(view);
  if (state.current && state.lyrics.id !== state.current.videoId) loadLyrics(state.current);
  else if (!state.current) el.lyricsLinesContainer.innerHTML = `<div class="lyric-line active">Play a song to see lyrics</div>`;
  el.closeLyricsBtn.focus();
}
function closeModal() { if (!el.lyricsModal.classList.contains("active")) return; el.lyricsModal.classList.remove("active"); lastFocus?.focus?.(); }
function setView(v) {
  const lyr = v === "lyrics";
  el.tabLyricsMode.classList.toggle("active", lyr); el.tabVisualizerFullMode.classList.toggle("active", !lyr);
  el.lyricsBodyContent.classList.toggle("hide", !lyr); el.visualizerFullBody.classList.toggle("hide", lyr);
}

// ───────── Search ─────────
let suggCtl, searchCtl;
const hideDrop = () => { el.searchDropdownPanel.classList.add("hide"); el.globalSearchInput.setAttribute("aria-expanded", "false"); state.dropIndex = -1; };
async function fetchSuggestions(q) {
  suggCtl?.abort(); suggCtl = new AbortController();
  try {
    const d = await api(`/api/suggestions?q=${encodeURIComponent(q)}`, suggCtl.signal);
    state.suggestions = d.suggestions || []; state.dropSongs = d.songs || []; state.dropIndex = -1;
    if (!state.suggestions.length && !state.dropSongs.length) return hideDrop();
    const hl = s => s.toLowerCase().startsWith(q.toLowerCase()) ? `<strong>${esc(s.slice(0, q.length))}</strong>${esc(s.slice(q.length))}` : `<strong>${esc(s)}</strong>`;
    el.searchSuggestionsList.innerHTML = state.suggestions.map(s => `<div class="search-suggestion-item" role="option" data-act="query" data-q="${esc(s)}"><svg class="sugg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg><span>${hl(s)}</span></div>`).join("");
    el.searchSongsList.innerHTML = state.dropSongs.map(s => `<div class="search-song-item" role="option" data-act="play" data-id="${s.videoId}" data-list="drop">${img(s, "search-song-thumb")}<div class="search-song-info"><div class="search-song-title">${esc(s.title)}</div><div class="search-song-sub">Song · ${esc(s.artist)}</div></div><button class="search-song-action" aria-label="Play"><i data-lucide="play" class="fill-current"></i></button></div>`).join("");
    el.searchDropdownPanel.classList.remove("hide"); el.globalSearchInput.setAttribute("aria-expanded", "true"); icons();
  } catch (e) { if (e.name !== "AbortError") hideDrop(); }
}
async function runSearch(q) {
  q = q.trim(); if (q.length < 2) return;
  hideDrop(); el.globalSearchInput.value = q; el.clearSearchBtn.classList.remove("hide");
  searchCtl?.abort(); searchCtl = new AbortController();
  el.quickJumpGrid.innerHTML = `<p style="grid-column:1/-1;padding:28px;text-align:center;color:var(--accent-cyan)"><i data-lucide="loader" class="spin"></i> Searching for “${esc(q)}”…</p>`; icons();
  try {
    const d = await api(`/api/search?q=${encodeURIComponent(q)}&limit=24`, searchCtl.signal);
    state.results = d.tracks || []; renderJump();
    if (!state.results.length) el.quickJumpGrid.innerHTML = `<p style="grid-column:1/-1;padding:24px;text-align:center;color:var(--text-tertiary)">No results for “${esc(q)}”.</p>`;
  } catch (e) { if (e.name !== "AbortError") { toast("Search failed. Check the server.", "alert-circle"); state.results = []; renderJump(); } }
}
function runQuery(q) { setTab("home"); runSearch(q); el.mainContent.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" }); }
function clearSearch() { el.globalSearchInput.value = ""; el.clearSearchBtn.classList.add("hide"); hideDrop(); state.results = []; renderJump(); }

// ───────── Routing ─────────
const TABS = ["home", "charts", "library", "favorites", "history"];
function setTab(id) {
  if (!TABS.includes(id)) id = "home"; state.tab = id;
  $$(".nav-item").forEach(n => n.classList.toggle("active", n.dataset.tab === id));
  $$(".tab-pane").forEach(p => p.classList.toggle("active", p.id === "tab-" + id));
  el.sidebar.classList.remove("open"); el.sidebarBackdrop?.classList.remove("active"); el.mainContent.scrollTo({ top: 0 });
  if (location.hash.slice(1) !== id) history.replaceState(null, "", "#" + id);
}

// ───────── Pointer scrubbing ─────────
function drag(node, onMove) {
  if (!node) return;
  node.addEventListener("pointerdown", e => {
    if (e.button) return;
    try { node.setPointerCapture(e.pointerId); } catch (_) {}
    let last = 0;
    state.dragging = (node === el.progressBarContainer);
    state.lastScrubTime = Date.now();
    const at = ev => {
      const r = node.getBoundingClientRect();
      if (r.width > 0) {
        last = clamp((ev.clientX - r.left) / r.width, 0, 1);
        onMove(last, false);
      }
    };
    const up = ev => {
      try { node.releasePointerCapture(ev.pointerId); } catch (_) {}
      window.removeEventListener("pointermove", at);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      const r = node.getBoundingClientRect();
      if (r.width > 0 && ev) {
        last = clamp((ev.clientX - r.left) / r.width, 0, 1);
      }
      state.lastScrubTime = Date.now();
      onMove(last, true);
      setTimeout(() => { state.dragging = false; }, 150);
    };
    at(e);
    window.addEventListener("pointermove", at);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  });
}

// ───────── Visualizers (state-based: lightweight and throttled for silky smooth 60fps scrolling) ─────────
function startVisualizers() {
  const hero = el.heroVisualizerCanvas, hc = hero?.getContext("2d");
  const big = el.largeVisualizerCanvas, bc = big?.getContext("2d");
  if (!hc) return;
  const data = new Uint8Array(48);
  let lastNow = 0;
  const isMobile = window.innerWidth < 768;
  const frameGap = isMobile ? 32 : 16; // 30 FPS on mobile (super lightweight), 60 FPS on desktop

  const lg = hc.createLinearGradient(0, hero.height, 0, 0);
  lg.addColorStop(0, "rgba(0,240,255,.2)");
  lg.addColorStop(.5, "rgba(139,92,246,.7)");
  lg.addColorStop(1, "rgba(236,72,153,.95)");

  (function loop(now) {
    requestAnimationFrame(loop);
    if (document.hidden) return;
    if (now - lastNow < frameGap) return;
    lastNow = now;

    if (isAudioPlaying()) {
      const t = now * 0.005;
      for (let i = 0; i < 48; i++) {
        const bass = i < 14 ? Math.sin(t * 3.2 + i * 0.3) * 65 + 90 : 0;
        const mid = i >= 10 && i < 32 ? Math.sin(t * 5.1 + i * 0.4) * 45 + 60 : 0;
        const treb = i >= 28 ? Math.sin(t * 7.4 + i * 0.5) * 30 + 35 : 0;
        data[i] = Math.max(12, Math.min(255, bass + mid + treb + Math.sin(now * 0.02 + i) * 12));
      }
    } else {
      // Gentle calm baseline when paused
      for (let i = 0; i < 48; i++) data[i] = 10;
    }

    hc.clearRect(0, 0, hero.width, hero.height);
    const bw = hero.width / 48;
    for (let i = 0; i < 48; i++) {
      const v = data[i] / 255;
      const h = v * (hero.height - 40) + 4;
      hc.fillStyle = lg;
      hc.fillRect(i * bw + 1, hero.height - h - 28, bw - 2, h);
    }

    if (el.lyricsModal.classList.contains("active") && !el.visualizerFullBody.classList.contains("hide") && bc) {
      const dpr = Math.min(devicePixelRatio || 1, 2), w = big.clientWidth * dpr, h = big.clientHeight * dpr;
      if (big.width !== w || big.height !== h) { big.width = w; big.height = h; }
      bc.clearRect(0, 0, w, h); const cx = w / 2, cy = h / 2, R = Math.min(w, h) * .2;
      for (let i = 0; i < 48; i++) {
        const a = i / 48 * Math.PI * 2 - Math.PI / 2, v = data[i] / 255, col = `hsl(${(i * 6 + now * .05) % 360} 90% 65%)`;
        if (state.fx === "spectrum") { bc.fillStyle = col; const bh = v * h * .8 + 4, bw2 = w / 48; bc.fillRect(i * bw2 + 1, h - bh, bw2 - 2, bh); }
        else if (state.fx === "particles") { const r = R + v * R * 1.6; bc.fillStyle = col; bc.beginPath(); bc.arc(cx + Math.cos(a) * r, cy + Math.sin(a) * r, 2 * dpr + v * 3 * dpr, 0, 7); bc.fill(); }
        else { bc.strokeStyle = col; bc.lineWidth = 2.5 * dpr; bc.lineCap = "round"; bc.beginPath(); bc.moveTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R); bc.lineTo(cx + Math.cos(a) * (R + v * R * 1.4 + 6), cy + Math.sin(a) * (R + v * R * 1.4 + 6)); bc.stroke(); }
      }
    }
  })(performance.now());
}

// ───────── Events ─────────
const actions = {
  play(t) { const l = listFor(t.dataset.list); const tr = l.find(x => x.videoId === t.dataset.id) || findTrack(t.dataset.id); hideDrop(); playTrack(tr, l.length ? l : null); },
  like(t) { toggleLike(findTrack(t.dataset.id)); },
  queue(t) { addToQueue(findTrack(t.dataset.id)); },
  query(t) { runQuery(t.dataset.q); },
  lyric(t) {
    const sec = +t.dataset.t;
    if (currentSource === "cached") {
      try { nativeAudio.currentTime = sec; } catch (_) {}
    } else if (ytReady && ytPlayer && typeof ytPlayer.seekTo === "function") {
      ytPlayer.seekTo(sec, true);
    }
  },
  follow(t) {
    const id = t.dataset.id, a = ARTISTS.find(x => x.id === id);
    state.following = state.following.includes(id) ? state.following.filter(x => x !== id) : [...state.following, id];
    store.set("following", state.following); renderStatic(); toast(state.following.includes(id) ? `Following ${a.name}` : `Unfollowed ${a.name}`, "user-check");
  },
  download(t) { downloadTrackFile(findTrack(t.dataset.id)); },
  retry() { loadTrending(); }
};
function bind() {
  document.addEventListener("click", e => {
    const t = e.target.closest("[data-act]");
    if (!t) { if (!e.target.closest("#searchWrapper")) hideDrop(); return; }
    e.stopPropagation(); actions[t.dataset.act]?.(t, e);
  });
  document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches?.("[data-act][tabindex]")) { e.preventDefault(); actions[e.target.dataset.act]?.(e.target, e); } });

  document.querySelector(".nav-section").parentElement.addEventListener("click", e => {
    const li = e.target.closest(".nav-item"); if (!li) return; e.preventDefault(); setTab(li.dataset.tab);
  });
  addEventListener("hashchange", () => setTab(location.hash.slice(1)));
  const closeNav = () => { el.sidebar.classList.remove("open"); el.sidebarBackdrop?.classList.remove("active"); };
  const openNav = () => { el.sidebar.classList.add("open"); el.sidebarBackdrop?.classList.add("active"); };
  el.openSidebarBtn.onclick = openNav; el.closeSidebarBtn.onclick = closeNav;
  if (el.sidebarBackdrop) el.sidebarBackdrop.onclick = closeNav;
  $$(".lib-tab").forEach(b => b.onclick = () => { state.sub = b.dataset.subtab; $$(".lib-tab").forEach(x => x.classList.toggle("active", x === b)); renderLibrary(); });

  // transport
  el.playerMasterPlayBtn.onclick = togglePlay; el.playerNextBtn.onclick = () => step(1); el.playerPrevBtn.onclick = () => step(-1);
  el.playerShuffleBtn.onclick = () => { state.shuffle = !state.shuffle; el.playerShuffleBtn.classList.toggle("active", state.shuffle); el.playerShuffleBtn.setAttribute("aria-pressed", state.shuffle); toast(state.shuffle ? "Shuffle on" : "Shuffle off", "shuffle"); };
  el.playerRepeatBtn.onclick = () => {
    state.repeat = { off: "all", all: "one", one: "off" }[state.repeat]; el.playerRepeatBtn.classList.toggle("active", state.repeat !== "off");
    el.playerRepeatBtn.innerHTML = `<i data-lucide="${state.repeat === "one" ? "repeat-1" : "repeat"}"></i>`; icons(); toast({ off: "Repeat off", all: "Repeat queue", one: "Repeat track" }[state.repeat], "repeat");
  };
  el.playerLikeBtn.onclick = () => toggleLike(state.current);
  if (el.playerDownloadBtn) el.playerDownloadBtn.onclick = () => downloadTrackFile(state.current);
  el.playerCoverWrapper.onclick = () => openModal("lyrics");

  // scrubber + volume
  drag(el.progressBarContainer, (f, done) => {
    setFill(f * 100);
    const d = currentDuration();
    el.playerCurrentTime.textContent = fmt(f * d);
    if (done) seekTo(f);
  });
  el.progressBarContainer?.addEventListener("click", e => {
    if (Date.now() - (state.lastScrubTime || 0) < 300) return;
    const r = el.progressBarContainer.getBoundingClientRect();
    if (r.width > 0) {
      const f = clamp((e.clientX - r.left) / r.width, 0, 1);
      seekTo(f);
    }
  });
  const scrubberRow = document.querySelector(".player-scrubber-row");
  if (scrubberRow) {
    scrubberRow.addEventListener("click", e => {
      if (e.target === el.progressBarContainer || el.progressBarContainer.contains(e.target)) return;
      if (Date.now() - (state.lastScrubTime || 0) < 300) return;
      const r = el.progressBarContainer.getBoundingClientRect();
      if (r.width > 0) {
        const f = clamp((e.clientX - r.left) / r.width, 0, 1);
        seekTo(f);
      }
    });
  }
  el.progressBarContainer?.addEventListener("pointermove", e => {
    const r = el.progressBarContainer.getBoundingClientRect();
    if (r.width > 0) {
      const f = clamp((e.clientX - r.left) / r.width, 0, 1);
      el.seekPreview.style.left = (f * 100) + "%";
      el.seekPreview.textContent = fmt(f * currentDuration());
    }
  });
  drag(el.volumeSliderBar, f => setVolume(f)); el.playerVolumeBtn.onclick = toggleMute;

  // hero player overlay: prevents accidental video pauses on clicks without breaking mobile touch scrolling
  if (el.heroPlayerOverlay) {
    ["click", "dblclick"].forEach(ev =>
      el.heroPlayerOverlay.addEventListener(ev, e => {
        e.preventDefault();
        e.stopPropagation();
      }));
  }

  // hero
  el.heroPlayBtn.onclick = () => {
    if (state.current) togglePlay();
    else if (state.tracks[0]) playTrack(state.tracks[0], state.tracks);
  };
  el.heroSaveBtn.onclick = () => {
    const t = state.current || state.tracks[0];
    if (t) toggleLike(t);
  };
  el.heroShareBtn.onclick = () => {
    const t = state.current || state.tracks[0];
    if (t) navigator.clipboard?.writeText(`https://music.youtube.com/watch?v=${t.videoId}`).then(() => toast("Link copied", "share-2"), () => toast("Couldn't copy the link", "alert-circle"));
  };
  if (el.heroDownloadBtn) {
    el.heroDownloadBtn.onclick = () => downloadTrackFile(state.current || state.tracks[0]);
  }
  if (el.toggleVisualizerMode) {
    el.toggleVisualizerMode.onclick = () => { state.vis = state.vis === "waves" ? "bars" : "waves"; if (el.visModeLabel) el.visModeLabel.textContent = state.vis === "waves" ? "Waves" : "Bars"; };
  }
  el.playLikedSongsBtn.onclick = () => state.liked[0] ? playTrack(state.liked[0], state.liked) : toast("Like a song first", "heart");
  el.shuffleLikedBtn.onclick = () => { if (!state.liked.length) return toast("Like a song first", "heart"); const l = [...state.liked].sort(() => Math.random() - .5); playTrack(l[0], l); };
  el.clearHistoryBtn.onclick = () => { state.history = []; store.set("history", []); renderHistory(); };

  // queue + lyrics
  el.toggleQueueBtn.onclick = () => el.queueDrawer.classList.toggle("open"); el.closeQueueBtn.onclick = () => el.queueDrawer.classList.remove("open");
  el.clearQueueBtn.onclick = () => { state.queue = state.current ? [state.current] : []; renderQueue(); toast("Queue cleared", "trash-2"); };
  el.shuffleQueueBtn.onclick = () => {
    const cur = state.current, rest = state.queue.filter(t => t.videoId !== cur?.videoId);
    for (let i = rest.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
    state.queue = cur ? [cur, ...rest] : rest; renderQueue(); toast("Queue shuffled", "shuffle");
  };
  el.toggleLyricsBtn.onclick = () => el.lyricsModal.classList.contains("active") ? closeModal() : openModal("lyrics");
  el.closeLyricsBtn.onclick = closeModal; el.lyricsBackdrop.onclick = closeModal;
  el.tabLyricsMode.onclick = () => setView("lyrics"); el.tabVisualizerFullMode.onclick = () => setView("visualizer");
  $$(".fx-btn").forEach(b => b.onclick = () => { state.fx = b.dataset.fx; $$(".fx-btn").forEach(x => x.classList.toggle("active", x === b)); });
  if (el.playlistScrollLeft && el.playlistsSlider) el.playlistScrollLeft.onclick = () => el.playlistsSlider.scrollBy({ left: -260, behavior: "smooth" });
  if (el.playlistScrollRight && el.playlistsSlider) el.playlistScrollRight.onclick = () => el.playlistsSlider.scrollBy({ left: 260, behavior: "smooth" });

  // search
  const lookup = debounce(q => fetchSuggestions(q), 200);
  el.globalSearchInput.addEventListener("input", e => {
    const q = e.target.value; el.clearSearchBtn.classList.toggle("hide", !q);
    if (q.trim().length >= 2) lookup(q.trim()); else { hideDrop(); if (!q) { state.results = []; renderJump(); } }
  });
  el.globalSearchInput.addEventListener("focus", () => { if (state.suggestions.length || state.dropSongs.length) { el.searchDropdownPanel.classList.remove("hide"); el.globalSearchInput.setAttribute("aria-expanded", "true"); } });
  el.globalSearchInput.addEventListener("keydown", e => {
    const items = $$(".search-suggestion-item, .search-song-item", el.searchDropdownPanel), n = items.length;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); if (!n) return; state.dropIndex = (state.dropIndex + (e.key === "ArrowDown" ? 1 : -1) + n) % n;
      items.forEach((it, i) => it.classList.toggle("selected", i === state.dropIndex)); items[state.dropIndex].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault(); const sel = items[state.dropIndex];
      if (sel) actions[sel.dataset.act](sel); else runSearch(el.globalSearchInput.value);
    } else if (e.key === "Escape") hideDrop();
  });
  el.clearSearchBtn.onclick = () => { clearSearch(); el.globalSearchInput.focus(); };

  // global shortcuts
  addEventListener("keydown", e => {
    const typing = e.target.matches?.("input,textarea,select"), mod = e.ctrlKey || e.metaKey || e.altKey;
    if (e.key === "Escape") { if (!typing) { closeModal(); el.queueDrawer.classList.remove("open"); closeNav(); } return; }
    if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (e.key === "/" && !typing)) { e.preventDefault(); el.globalSearchInput.focus(); return; }
    if (typing || mod) return;
    const onBtn = e.target.closest?.("button,a,[role=slider]");
    switch (e.code) {
      case "Space": if (onBtn) return; e.preventDefault(); togglePlay(); break;
      case "ArrowRight": {
        if (e.shiftKey) { step(1); }
        else if (ytReady && ytPlayer && typeof ytPlayer.getCurrentTime === "function") { ytPlayer.seekTo(ytPlayer.getCurrentTime() + 5, true); }
        break;
      }
      case "ArrowLeft": {
        if (e.shiftKey) { step(-1); }
        else if (ytReady && ytPlayer && typeof ytPlayer.getCurrentTime === "function") { ytPlayer.seekTo(Math.max(0, ytPlayer.getCurrentTime() - 5), true); }
        break;
      }
      case "ArrowUp": e.preventDefault(); setVolume(state.volume + .05); break;
      case "ArrowDown": e.preventDefault(); setVolume(state.volume - .05); break;
      case "KeyM": toggleMute(); break; case "KeyS": el.playerShuffleBtn.click(); break; case "KeyR": el.playerRepeatBtn.click(); break;
      case "KeyL": el.toggleLyricsBtn.click(); break; case "KeyQ": el.toggleQueueBtn.click(); break;
    }
  });
}

// ───────── Data & boot ─────────
async function loadTrending() {
  try {
    const d = await api("/api/trending"); state.tracks = d.tracks || [];
    if (!state.queue.length) state.queue = [...state.tracks];
    if (state.current) {
      updateHero(state.current, isAudioPlaying());
    } else if (state.tracks[0]) {
      updateHero(state.tracks[0], false);
    }
    renderJump(); renderTracks(); renderQueue(); syncLikes();
    loadRecommendations();
  } catch (e) {
    console.error(e); el.quickJumpGrid.innerHTML = `<div style="grid-column:1/-1;padding:24px;text-align:center;color:var(--text-tertiary)">Can’t reach the AURA server.<br><button class="glass-btn btn-secondary-glass" style="margin-top:12px" data-act="retry">Retry</button></div>`;
    el.heroTitle.textContent = "Server offline"; el.heroSubtitle.textContent = "Start it with: python server.py"; toast(`Can’t reach ${API}`, "wifi-off"); console.error("API base:", API);
  }
}
function init() {
  renderOnce(); renderStatic(); renderLiked(); renderHistory(); renderQueue(); setVolume(state.volume, false);
  initMediaKeys(); bind(); initAuth(); startVisualizers(); setTab(location.hash.slice(1) || "home");
  if (state.current) { updatePlayerUI(); mediaSession(state.current); } // restored, paused until you press play
  loadTrending(); icons();
}
init();