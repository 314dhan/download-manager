---
name: vdm-unified-project
description: Merge downloader/ and extension/ into one unified VDM project with renamed folders and root-level docs
metadata:
  type: project
---

# VDM — Unified Project Design

**Date:** 2026-05-29

## Overview

VDM (Video Download Manager) currently lives as two independent sub-folders:

- `downloader/` — Python desktop app with Tkinter GUI, yt-dlp for streaming sites, multi-threaded HTTP engine for direct files
- `extension/` — Chrome MV3 browser extension that detects videos on pages and sends URLs to the desktop app via native messaging

They are tightly coupled (the extension is the browser front-end for the desktop app) and should be presented as one unified project.

## Goal

Reorganize the repository so it reads as a single cohesive project with two clearly named components, add a unified installer, and write a root README.

## Target Structure

```
VDM/
├── app/                ← renamed from downloader/
│   ├── app.py
│   ├── general_downloader.py
│   ├── setup_vdm.py
│   ├── launch.bat
│   └── requirements.txt
├── browser/            ← renamed from extension/
│   ├── manifest.json
│   ├── background.js
│   ├── content.js
│   ├── content.css
│   ├── popup.html
│   ├── popup.js
│   └── icons/
├── docs/               ← this spec lives here
├── README.md           ← new
└── install.bat         ← new unified installer
```

No files inside `app/` or `browser/` require code changes. The rename is purely at the folder level.

## New Files

### README.md (root)

Sections:
1. **Project overview** — what VDM is, one-paragraph summary
2. **Architecture** — text diagram showing: Browser Extension → Native Messaging → Desktop App → yt-dlp / HTTP engine → Downloads folder
3. **Components** — brief description of `app/` and `browser/`
4. **Requirements** — Python 3.8+, yt-dlp, Chrome/Edge/Brave
5. **Installation** — step-by-step: clone, run `install.bat`, load extension in browser
6. **Usage** — how to use both the popup and the desktop app directly
7. **Supported sites** — list of video platforms (YouTube, TikTok, Vimeo, etc.) and direct file types

### install.bat (root)

Steps:
1. Check Python is installed (exit with message if not)
2. Install/upgrade yt-dlp via pip
3. Run `app\setup_vdm.py` to register the `vdm://` Windows protocol handler (auto-selects install option)
4. Print instructions for loading the browser extension manually in Chrome/Edge

## Implementation Steps

1. Rename `downloader/` → `app/` (PowerShell `Rename-Item`)
2. Rename `extension/` → `browser/` (PowerShell `Rename-Item`)
3. Create `install.bat` at project root
4. Create `README.md` at project root

## Out of Scope

- Changing any Python or JavaScript code inside the components
- Native messaging host manifest (separate setup concern)
- Packaging or distribution
