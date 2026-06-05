// VDM Background Service Worker

const NATIVE_HOST = "com.vdm.downloader";

// ── Video file extensions to intercept ───────────────────────────────────────
const VIDEO_FILE_EXTS = new Set([
  ".mp4", ".avi", ".mkv", ".webm", ".mov", ".flv",
  ".wmv", ".m4v", ".ogv", ".mpg", ".mpeg", ".3gp"
]);

// ── Detect if a download is a direct video file ───────────────────────────────
function isVideoDownload(downloadItem) {
  const { url, filename, mime } = downloadItem;

  // Skip blob: and data: URLs — browser-generated, not real downloads
  if (!url || url.startsWith("blob:") || url.startsWith("data:")) return false;

  // Check MIME type
  if (mime && mime.startsWith("video/")) return true;

  // Check filename extension
  if (filename) {
    const ext = filename.substring(filename.lastIndexOf(".")).toLowerCase();
    if (VIDEO_FILE_EXTS.has(ext)) return true;
  }

  // Check URL path extension
  try {
    const pathname = new URL(url).pathname.toLowerCase();
    const dot = pathname.lastIndexOf(".");
    if (dot !== -1) {
      const ext = pathname.substring(dot);
      if (VIDEO_FILE_EXTS.has(ext)) return true;
    }
  } catch (_) {}

  return false;
}

// ── Intercept video file downloads and redirect to VDM ───────────────────────
chrome.downloads.onCreated.addListener((downloadItem) => {
  if (!isVideoDownload(downloadItem)) return;

  chrome.downloads.cancel(downloadItem.id, () => {
    chrome.downloads.erase({ id: downloadItem.id });
    sendToVDM(downloadItem.url, "best", "general");
  });
});

// ── Context menus ─────────────────────────────────────────────────────────────
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "vdm-download-link",
    title: "Download with VDM",
    contexts: ["link", "video", "audio"]
  });
  chrome.contextMenus.create({
    id: "vdm-download-page",
    title: "Download video from this page (VDM)",
    contexts: ["page"]
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  const url = info.linkUrl || info.srcUrl || info.pageUrl;
  if (url) sendToVDM(url, "best", "auto");
});

// ── Messages from content / popup ────────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "download") {
    sendToVDM(msg.url, msg.quality || "best", msg.dlType || "auto");
    sendResponse({ ok: true });
  }
  if (msg.action === "get_videos") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, { action: "scan_videos" }, (res) => {
          sendResponse(res || { videos: [] });
        });
      }
    });
    return true;
  }
});

// ── Send to VDM via native messaging ─────────────────────────────────────────
let _notifSuppressedUntil = 0;
const _pendingUrls = new Set();

function sendToVDM(url, quality, dlType = "auto") {
  if (_pendingUrls.has(url)) return;
  _pendingUrls.add(url);
  setTimeout(() => _pendingUrls.delete(url), 5000);

  try {
    const port = chrome.runtime.connectNative(NATIVE_HOST);
    port.postMessage({ url, quality, type: dlType });
    port.onMessage.addListener(() => port.disconnect());
    port.onDisconnect.addListener(() => {
      _pendingUrls.delete(url);
      if (chrome.runtime.lastError) {
        console.warn("Native host not connected:", chrome.runtime.lastError.message);
        const now = Date.now();
        if (now > _notifSuppressedUntil) {
          _notifSuppressedUntil = now + 30_000;
          chrome.notifications.create({
            type: "basic",
            iconUrl: "icons/icon48.png",
            title: "VDM - Native host not running",
            message: "Please launch VDM first, then try downloading again."
          });
        }
      }
    });
  } catch (e) {
    _pendingUrls.delete(url);
    console.error("Native messaging error:", e);
  }
}
