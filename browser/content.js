// VDM Content Script — detects videos and injects download buttons

const VDM_BTN_CLASS = "vdm-download-btn";
const VDM_BAR_CLASS = "vdm-bar";
const OBSERVED      = new WeakSet();

// ── Video URL patterns ───────────────────────────────────────────────────────
const VIDEO_EXTS = /\.(mp4|mkv|webm|m3u8|ts|avi|mov|flv|m4v)(\?.*)?$/i;
const STREAM_HOSTS = [
  "vidio.com", "youtube.com", "youtu.be",
  "tiktok.com", "instagram.com", "twitter.com", "x.com",
  "facebook.com", "dailymotion.com", "vimeo.com",
  "bilibili.com", "nicovideo.jp", "wetv.vip", "viu.com"
];

// ── Guard: skip internal browser pages entirely ──────────────────────────────
const SKIP_PROTOCOLS = ["chrome:", "chrome-extension:", "about:", "edge:", "brave:"];
if (SKIP_PROTOCOLS.some(p => location.href.startsWith(p))) {
  throw new Error("VDM: skipping internal page");
}
if (!document.body) {
  throw new Error("VDM: no body");
}

// ── Helpers ──────────────────────────────────────────────────────────────────
function isVideoPage() {
  const url = location.href;
  if (!url.startsWith("http")) return false;
  if (VIDEO_EXTS.test(url)) return true;
  try {
    const host = new URL(url).hostname.replace("www.", "");
    return STREAM_HOSTS.some(h => host.includes(h));
  } catch { return false; }
}

function isVideoUrl(url) {
  if (!url || !url.startsWith("http")) return false;
  if (VIDEO_EXTS.test(url)) return true;
  try {
    const host = new URL(url).hostname.replace("www.", "");
    return STREAM_HOSTS.some(h => host.includes(h));
  } catch { return false; }
}

function truncate(str, n) {
  return str.length > n ? str.slice(0, n) + "…" : str;
}

function sendDownload(url) {
  chrome.runtime.sendMessage({ action: "download", url });
}

function flash(btn, text) {
  const orig = btn.textContent;
  btn.textContent = text;
  btn.style.background = "#00e676";
  btn.style.color = "#000";
  setTimeout(() => {
    btn.textContent = orig;
    btn.style.background = "";
    btn.style.color = "";
  }, 2500);
}

// ── Make an element draggable ─────────────────────────────────────────────────
function makeDraggable(el) {
  let startX, startY, startRight, startBottom;
  let dragging = false;

  el.addEventListener("mousedown", (e) => {
    // Don't drag when clicking buttons
    if (e.target.tagName === "BUTTON") return;
    dragging = true;
    startX = e.clientX;
    startY = e.clientY;
    const rect = el.getBoundingClientRect();
    startRight  = window.innerWidth  - rect.right;
    startBottom = window.innerHeight - rect.bottom;
    el.style.cursor = "grabbing";
    e.preventDefault();
  });

  document.addEventListener("mousemove", (e) => {
    if (!dragging) return;
    const dx = startX - e.clientX;
    const dy = startY - e.clientY;
    el.style.right  = Math.max(0, startRight  + dx) + "px";
    el.style.bottom = Math.max(0, startBottom + dy) + "px";
    el.style.left   = "auto";
    el.style.top    = "auto";
  });

  document.addEventListener("mouseup", () => {
    dragging = false;
    el.style.cursor = "grab";
  });

  el.style.cursor = "grab";
}

// ── Inject floating bottom-right button on video pages ───────────────────────
function injectBar() {
  if (!isVideoPage()) return;
  if (document.querySelector("." + VDM_BAR_CLASS)) return;

  const bar = document.createElement("div");
  bar.className = VDM_BAR_CLASS;
  bar.innerHTML = `
    <span class="vdm-logo">▼ VDM</span>
    <button class="vdm-dl-btn" data-url="${location.href}">↓ Download</button>
    <button class="vdm-close-btn" title="Close">✕</button>
  `;
  document.body.appendChild(bar);

  bar.querySelector(".vdm-dl-btn").addEventListener("click", (e) => {
    sendDownload(e.target.dataset.url);
    flash(e.target, "✓ Sent!");
  });

  bar.querySelector(".vdm-close-btn").addEventListener("click", () => bar.remove());

  makeDraggable(bar);
}

// ── Inject buttons over <video> elements ─────────────────────────────────────
function injectVideoButtons() {
  document.querySelectorAll("video").forEach(video => {
    if (OBSERVED.has(video)) return;
    OBSERVED.add(video);

    const src = video.src || video.currentSrc
      || video.querySelector?.("source")?.src;
    if (!src || !src.startsWith("http")) return;

    const wrap = video.parentElement;
    if (!wrap || wrap.querySelector("." + VDM_BTN_CLASS)) return;

    const btn = document.createElement("button");
    btn.className = VDM_BTN_CLASS;
    btn.textContent = "↓ VDM";
    btn.dataset.url = src;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      e.preventDefault();
      sendDownload(btn.dataset.url);
      flash(btn, "✓ Sent!");
    });
    wrap.style.position = wrap.style.position || "relative";
    wrap.appendChild(btn);
  });
}

// ── Collect video URLs for popup ─────────────────────────────────────────────
function collectVideoUrls() {
  const found = [];
  const seen  = new Set();

  function add(url, title) {
    if (!url || seen.has(url) || !url.startsWith("http")) return;
    seen.add(url);
    found.push({ url, title: title || document.title });
  }

  if (isVideoPage()) add(location.href, document.title);

  document.querySelectorAll("video").forEach(v => {
    const s = v.src || v.currentSrc || v.querySelector?.("source")?.src;
    add(s, document.title);
  });

  document.querySelectorAll("a[href]").forEach(a => {
    if (VIDEO_EXTS.test(a.href)) add(a.href, a.textContent.trim() || a.href);
  });

  return found;
}

// ── Message listener ─────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "scan_videos") {
    sendResponse({ videos: collectVideoUrls() });
  }
});

// ── MutationObserver for dynamic videos ──────────────────────────────────────
const observer = new MutationObserver(() => injectVideoButtons());
observer.observe(document.body, { childList: true, subtree: true });

// ── Init ─────────────────────────────────────────────────────────────────────
setTimeout(() => {
  injectBar();
  injectVideoButtons();
}, 1500);
