// VDM Popup script

const list       = document.getElementById("video-list");
const statusEl   = document.getElementById("status");
const urlInput   = document.getElementById("manual-url");
const manualBtn  = document.getElementById("manual-dl-btn");
const refreshBtn = document.getElementById("refresh-btn");

// ── Scan page on open ────────────────────────────────────────────────────────
function scanPage() {
  list.innerHTML = '<div class="empty">Scanning…</div>';
  chrome.runtime.sendMessage({ action: "get_videos" }, (res) => {
    const videos = res?.videos || [];
    if (!videos.length) {
      list.innerHTML = '<div class="empty">No videos detected on this page.</div>';
      return;
    }
    list.innerHTML = "";
    videos.forEach(v => {
      const item = document.createElement("div");
      item.className = "video-item";
      item.innerHTML = `
        <div style="flex:1;overflow:hidden;">
          <div class="video-item-title">${v.title || "Video"}</div>
          <div class="video-item-url">${v.url}</div>
        </div>
        <button class="video-dl-btn">↓ Download</button>
      `;
      item.querySelector(".video-dl-btn").addEventListener("click", () => {
        sendDownload(v.url);
      });
      list.appendChild(item);
    });
  });
}

// ── Manual URL ───────────────────────────────────────────────────────────────
manualBtn.addEventListener("click", () => {
  const url = urlInput.value.trim();
  if (!url) return;
  if (!url.startsWith("http")) {
    setStatus("Invalid URL", "err");
    return;
  }
  sendDownload(url);
  urlInput.value = "";
});

urlInput.addEventListener("keydown", e => { if (e.key === "Enter") manualBtn.click(); });
refreshBtn.addEventListener("click", scanPage);

// ── Send to VDM (opens app with resolution picker) ───────────────────────────
function sendDownload(url) {
  chrome.runtime.sendMessage({ action: "download", url, quality: "best" }, () => {
    setStatus("✓ Sent to VDM — pick resolution in the app!", "ok");
    setTimeout(() => setStatus("Ready"), 3000);
  });
}

function setStatus(msg, type = "") {
  statusEl.textContent = msg;
  statusEl.className = "status " + type;
}

scanPage();
