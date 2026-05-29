# VDM — Video Download Manager

A desktop download manager with a browser extension frontend.  
Download videos from YouTube, TikTok, Instagram, Vidio, and 1000+ sites — or grab any direct file (MP4, ZIP, EXE, PDF, and more).

---

## Architecture

```
Browser Extension (browser/)
        │
        │  Native Messaging / vdm:// protocol
        ▼
Desktop App (app/)
        ├── yt-dlp          → streaming sites (YouTube, TikTok, etc.)
        └── HTTP engine     → direct file URLs (MP4, ZIP, PDF, etc.)
                │
                ▼
        ~/Downloads (or custom folder)
```

---

## Components

| Folder | Description |
|--------|-------------|
| `app/` | Python desktop app — Tkinter GUI, yt-dlp, multi-threaded HTTP downloader |
| `browser/` | Chrome/Edge/Brave extension — detects videos on pages, sends URLs to the app |

---

## Requirements

- Python 3.8+
- Google Chrome, Microsoft Edge, or Brave

---

## Installation

### 1. Install dependencies

```bat
install.bat
```

This will:
- Install / upgrade `yt-dlp`
- Register the `vdm://` Windows protocol handler

### 2. Load the browser extension

1. Open Chrome / Edge and go to `chrome://extensions`
2. Enable **Developer mode** (top-right toggle)
3. Click **Load unpacked** and select the `browser/` folder
4. The VDM icon will appear in your toolbar

---

## Usage

### Desktop app

Double-click `app\launch.bat` or run:

```
python app\app.py
```

Paste any URL and click **Download**. For streaming sites a resolution picker opens; for direct files the download starts immediately.

### Browser extension

- Click the **VDM toolbar icon** to see detected videos on the current page and download them with one click
- Right-click any link or video element → **Download with VDM**
- Use the floating **▼ VDM** bar that appears on video pages

The extension sends URLs directly to the running desktop app.

---

## Features

- Quality selector: Best / 1080p / 720p / 480p / 360p / Audio only
- Real-time progress bar, speed, and ETA
- Multiple simultaneous downloads with cancel support
- Auto-detects download type (streaming vs. direct file)
- File type categorization: video, audio, document, archive, image, program
- Multi-threaded chunked HTTP download with resume
- Cookie import from Chrome, Firefox, Edge, Brave, Opera (for login-gated content)
- Subtitle download (Indonesian, English, or all)
- Single-instance app — new URLs from the extension are routed to the existing window

---

## Supported Sites

**Streaming (via yt-dlp):** YouTube, TikTok, Instagram, Twitter/X, Facebook, Vimeo, Vidio, Dailymotion, Twitch, Bilibili, NicoVideo, WeTV, Viu, Rumble, Odysee, Streamable, and 1000+ more.

**Direct files:** MP4, MKV, AVI, MP3, FLAC, PDF, DOCX, ZIP, RAR, EXE, APK, and more.

---

## Notes

Some Vidio.com videos require a free account. If a download fails, log in to Vidio in your browser first, then select **Cookies: Chrome** (or your browser) in the app before downloading.
