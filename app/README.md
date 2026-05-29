# VDM — Video Download Manager

A Python desktop download manager powered by yt-dlp.
Supports Vidio.com, YouTube, TikTok, Twitter/X, Facebook, Instagram, and 1000+ sites.

## Quick Start (Windows)

1. Install Python 3.8+ from https://www.python.org/downloads/
2. Install yt-dlp:
   ```
   pip install yt-dlp
   ```
3. Double-click `launch.bat`  — or run:
   ```
   python app.py
   ```

## Features

- Paste any video URL and download
- Quality selector: Best / 1080p / 720p / 480p / Audio only
- Real-time progress bar, speed, ETA
- Multiple simultaneous downloads
- Cancel individual downloads
- Choose save folder
- Clear finished downloads
- Works with Vidio.com, YouTube, and 1000+ sites

## Notes for Vidio.com

Some videos on Vidio.com require a free account.
If a download fails, try logging in to Vidio in your browser first,
then export your cookies and use:

```
yt-dlp --cookies-from-browser chrome "URL"
```

For premium content (Premier), a paid subscription is required.
