# VDM — Video Download Manager

A desktop download manager with a browser extension frontend.  
Download videos from YouTube, TikTok, Instagram, Vidio, and 1000+ sites — or grab any direct file (MP4, ZIP, EXE, PDF, and more).

---

## How It Works

```
Browser Extension (browser/)
        │
        │  Native Messaging (chrome.runtime.connectNative)
        ▼
Desktop App (app/)
        ├── yt-dlp          → streaming sites (YouTube, TikTok, etc.)
        └── HTTP engine     → direct files (MP4, ZIP, PDF, etc.)
                │
                ▼
        ~/Downloads  (or your custom folder)
```

The browser extension detects videos on pages and sends their URLs to the desktop app via **native messaging** — a secure OS-level pipe that Chrome/Edge uses to talk to local programs.

---

## Requirements

- Windows 10/11
- Python 3.8+ — [python.org/downloads](https://www.python.org/downloads/)
- Google Chrome, Microsoft Edge, or any Chromium-based browser

---

## Installation

### Step 1 — Run the installer

Double-click **`install.bat`** (or run it in a terminal):

```bat
install.bat
```

This will:
- Install / upgrade `yt-dlp`
- Register the `vdm://` Windows protocol handler
- Pause and wait for you to load the browser extension (Step 2)
- Automatically set up native messaging once you press a key

### Step 2 — Load the browser extension

While `install.bat` is paused:

1. Open Chrome or Edge → go to `chrome://extensions`
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked**
4. Select the **`browser/`** folder inside this project
5. The VDM icon (▼) will appear in your toolbar
6. Come back to the terminal and **press any key** to continue

### Step 3 — Native messaging setup

After you press a key, `install.bat` runs the native messaging setup automatically. It scans your browser profiles to find the extension ID.

- **If auto-detect succeeds** — done, it registers everything.
- **If auto-detect fails** — the script asks you to paste the Extension ID:
  1. Go to `chrome://extensions`
  2. Find **VDM - Video Download Manager**
  3. Copy the ID shown below the extension name (looks like `abcdefghijklmnopqrstuvwxyzabcdef`)
  4. Paste it into the terminal and press Enter

### Step 4 — Restart your browser

Close and reopen Chrome/Edge so it picks up the new native messaging registration.

---

## Running VDM

Double-click **`app\launch.bat`** — or run:

```bat
python app\app.py
```

> **Tip:** Keep VDM running in the background while you browse. When you click Download in the extension, VDM auto-launches if it isn't open.

---

## Using the Desktop App

![VDM Desktop App](https://i.imgur.com/placeholder.png)

1. **Paste a URL** into the input box at the top
2. Select **quality** (Best / 1080p / 720p / 480p / 360p / Audio only)
3. Click **Download**

For streaming sites (YouTube, TikTok, etc.) a resolution picker appears.  
For direct file URLs (.mp4, .zip, .pdf, etc.) the download starts immediately.

### Cookies (for login-gated content)

Some sites (Vidio Premier, Instagram private, etc.) require you to be logged in. Select your browser under **Cookies** before downloading — VDM will borrow your session cookies automatically.

### Subtitles

Enable **Subtitle** and choose a language (Indonesian / English / All) for YouTube videos and other subtitle-capable sites.

---

## Using the Browser Extension

### Toolbar popup

Click the **▼ VDM** icon in your toolbar. The popup:
- Shows all detected video sources on the current page
- Lets you pick quality and click **Download** for each one

### Right-click menu

Right-click any link, video, or audio element → **Download with VDM**  
Right-click the page background → **Download video from this page (VDM)**

### Auto-intercept

VDM automatically intercepts video file downloads (`.mp4`, `.mkv`, `.webm`, etc.) and redirects them to the desktop app instead of saving via the browser.

---

## Native Messaging Setup (manual)

If you need to re-run the native messaging setup at any time (e.g. after reinstalling the extension or moving the project folder):

```bat
python app\setup_vdm.py
```

Choose **option 3 — Install native messaging**.  
Or run directly:

```bat
python app\setup_vdm.py --setup-native
```

To uninstall, choose **option 4**.

---

## Troubleshooting

### "Native host not running" notification

The browser extension can't reach the native messaging host. Fix:

1. Make sure you ran `install.bat` all the way through
2. Re-run native messaging setup: `python app\setup_vdm.py --setup-native`
3. Restart your browser after setup

### VDM doesn't open when I click Download

- The native host is registered but VDM crashes at launch
- Run `python app\app.py` in a terminal to see the error
- Common cause: missing `yt-dlp` — run `pip install yt-dlp`

### Extension not found during setup

- Make sure the extension is **loaded** in the browser before running setup
- Use manual ID entry: copy from `chrome://extensions` and paste when prompted

### Downloads go to the wrong folder

Open VDM → click the folder icon → choose your preferred save location.

---

## Features

| Feature | Details |
|---------|---------|
| Streaming download | YouTube, TikTok, Instagram, Twitter/X, Facebook, Vimeo, Vidio, Twitch, Bilibili, and 1000+ via yt-dlp |
| Direct file download | MP4, MKV, AVI, MP3, FLAC, PDF, DOCX, ZIP, RAR, EXE, APK, and more |
| Quality selector | Best / 1080p / 720p / 480p / 360p / Audio only |
| Progress tracking | Real-time speed, ETA, and progress bar per download |
| Parallel downloads | Multiple downloads simultaneously with individual cancel |
| Cookie import | Chrome, Edge, Firefox, Brave, Opera |
| Subtitles | Indonesian, English, or all available languages |
| Auto-detection | Picks yt-dlp vs. HTTP engine automatically |
| Single-instance | New URLs from the extension route to the existing window |
| Themes | Dark, Midnight, Forest, Amber, Rose |
| Transparency | Adjustable window opacity slider |

---

## Folder Structure

```
VideoDownloadManager/
├── install.bat              ← Run this first
├── browser/                 ← Browser extension (load this folder in Chrome/Edge)
│   ├── manifest.json
│   ├── background.js
│   ├── popup.html / popup.js
│   ├── content.js / content.css
│   └── icons/
└── app/                     ← Desktop app
    ├── app.py               ← Main application
    ├── general_downloader.py
    ├── setup_vdm.py         ← Protocol + native messaging setup
    ├── native_host.py       ← Native messaging bridge (auto-generated)
    ├── launch.bat           ← Shortcut to start VDM
    └── settings.json        ← Saved theme/opacity preferences
```

---

## Supported Sites

**Streaming (via yt-dlp):** YouTube, TikTok, Instagram, Twitter/X, Facebook, Vimeo, Vidio, Dailymotion, Twitch, Bilibili, NicoVideo, WeTV, Viu, Rumble, Odysee, Streamable, and [1000+ more](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).

**Direct files:** Any publicly accessible URL ending in a known file extension.
