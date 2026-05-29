import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import os
import subprocess
import sys
import argparse
import socket
import json
from datetime import datetime
from pathlib import Path
import queue
import urllib.parse

try:
    import yt_dlp
    YT_DLP_AVAILABLE = True
except ImportError:
    YT_DLP_AVAILABLE = False

from general_downloader import (
    GeneralDownloadEngine,
    get_file_category,
    CATEGORY_ICONS,
    fmt_bytes as _fmt_bytes_gen,
)

# ══════════════════════════════════════════════════════════════════════════════
#  SETTINGS / THEMES
# ══════════════════════════════════════════════════════════════════════════════
_SETTINGS_FILE = Path(__file__).parent / "settings.json"

THEMES = {
    "Dark":     {"bg": "#0d0d0f", "bg2": "#141417", "bg3": "#1c1c21",
                 "panel": "#1a1a1f", "border": "#2a2a32",
                 "accent": "#00c8ff", "accent2": "#0099cc", "accent_dim": "#003d4d"},
    "Midnight": {"bg": "#090920", "bg2": "#10103a", "bg3": "#181850",
                 "panel": "#14143e", "border": "#2e2e70",
                 "accent": "#a78bfa", "accent2": "#7c3aed", "accent_dim": "#2d1b69"},
    "Forest":   {"bg": "#071209", "bg2": "#0e2010", "bg3": "#162e18",
                 "panel": "#122814", "border": "#2a5030",
                 "accent": "#00e676", "accent2": "#00b354", "accent_dim": "#003d1e"},
    "Amber":    {"bg": "#180e00", "bg2": "#271800", "bg3": "#361f00",
                 "panel": "#2e1a00", "border": "#5a3800",
                 "accent": "#ffab40", "accent2": "#e07b00", "accent_dim": "#4d2e00"},
    "Rose":     {"bg": "#1a0612", "bg2": "#2e0c20", "bg3": "#3e102c",
                 "panel": "#340e26", "border": "#6a1848",
                 "accent": "#ff5192", "accent2": "#cc2060", "accent_dim": "#4d0030"},
}


def load_settings() -> dict:
    try:
        with open(_SETTINGS_FILE) as f:
            d = json.load(f)
            return {"theme": d.get("theme", "Dark"),
                    "opacity": float(d.get("opacity", 0.88))}
    except Exception:
        return {"theme": "Dark", "opacity": 0.88}


def save_settings(theme: str, opacity: float) -> None:
    try:
        with open(_SETTINGS_FILE, "w") as f:
            json.dump({"theme": theme, "opacity": round(opacity, 2)}, f)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  SINGLE INSTANCE LOCK
# ══════════════════════════════════════════════════════════════════════════════
LOCK_PORT = 59871

def _try_become_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # On Windows, SO_REUSEADDR allows multiple processes to bind the same port,
    # breaking the single-instance guarantee. Use SO_EXCLUSIVEADDRUSE instead.
    if sys.platform == "win32":
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(("127.0.0.1", LOCK_PORT))
        s.listen(5)
        return True, s
    except OSError:
        s.close()
        return False, None

def _send_to_existing(url, dl_type="auto"):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect(("127.0.0.1", LOCK_PORT))
        s.sendall(json.dumps({"url": url, "type": dl_type}).encode())
        s.close()
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  URL TYPE DETECTION
# ══════════════════════════════════════════════════════════════════════════════
_VIDEO_PLATFORMS = {
    "youtube.com", "youtu.be", "vimeo.com", "tiktok.com",
    "twitter.com", "x.com", "facebook.com", "instagram.com",
    "vidio.com", "dailymotion.com", "twitch.tv", "clips.twitch.tv",
    "bilibili.com", "nicovideo.jp", "wetv.vip", "viu.com",
    "rumble.com", "odysee.com", "streamable.com",
}

_STREAMING_ONLY_EXTS = {".m3u8", ".mpd", ".f4m"}

_DIRECT_FILE_EXTS = {
    # video
    ".mp4", ".avi", ".mkv", ".webm", ".mov", ".flv", ".wmv", ".m4v",
    ".ogv", ".mpg", ".mpeg", ".3gp", ".ts",
    # audio
    ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".wma", ".opus",
    # document
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".txt", ".csv", ".rtf", ".odt",
    # archive
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
    # image
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico",
    # program
    ".exe", ".msi", ".dmg", ".apk", ".deb", ".rpm", ".pkg", ".iso",
}


def _detect_download_type(url: str) -> str:
    """Returns 'video' (yt-dlp) or 'general' (HTTP chunked downloader)."""
    try:
        parsed = urllib.parse.urlparse(url)
        host   = (parsed.hostname or "").lower().replace("www.", "")
        path   = parsed.path.lower()
        ext    = os.path.splitext(path)[1]

        # Known streaming platforms always use yt-dlp
        for platform in _VIDEO_PLATFORMS:
            if platform in host:
                return "video"

        # Streaming manifest formats need yt-dlp
        if ext in _STREAMING_ONLY_EXTS:
            return "video"

        # Direct file extension → use general downloader
        if ext in _DIRECT_FILE_EXTS:
            return "general"

    except Exception:
        pass

    # Unknown — try yt-dlp first (it handles many sites)
    return "video"



# ══════════════════════════════════════════════════════════════════════════════
#  THEME
# ══════════════════════════════════════════════════════════════════════════════
COLORS = {
    "bg": "#0d0d0f", "bg2": "#141417", "bg3": "#1c1c21",
    "panel": "#1a1a1f", "border": "#2a2a32",
    "accent": "#00c8ff", "accent2": "#0099cc", "accent_dim": "#003d4d",
    "success": "#00e676", "warning": "#ffab40", "error": "#ff5252",
    "text": "#e8e8ef", "text2": "#9090a0", "text3": "#555565", "white": "#ffffff",
    "cat_video": "#00c8ff", "cat_audio": "#a78bfa", "cat_doc": "#ffab40",
    "cat_archive": "#ff8c00", "cat_image": "#00e676", "cat_program": "#ff5252",
}
FONT_MONO  = ("Consolas", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_BASE  = ("Segoe UI", 10)
FONT_MED   = ("Segoe UI", 11)
FONT_BOLD  = ("Segoe UI", 11, "bold")
FONT_BIG   = ("Segoe UI", 18, "bold")


def _fmt_bytes(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


# ══════════════════════════════════════════════════════════════════════════════
#  DOWNLOAD TASK (video via yt-dlp)
# ══════════════════════════════════════════════════════════════════════════════
class DownloadTask:
    download_type = "video"

    def __init__(self, url, save_dir, quality, task_id, subtitle="none", cookie_browser="none"):
        self.url            = url
        self.save_dir       = save_dir
        self.quality        = quality
        self.subtitle       = subtitle
        self.cookie_browser = cookie_browser
        self.task_id        = task_id
        self.status         = "queued"
        self.title          = "Fetching info…"
        self.progress       = 0.0
        self.speed          = ""
        self.eta            = ""
        self.size           = ""
        self.filename       = ""
        self.error_msg      = ""
        self.category       = "video"
        self.started        = datetime.now()
        self._cancel        = threading.Event()

    def cancel(self):
        self._cancel.set()


# ══════════════════════════════════════════════════════════════════════════════
#  GENERAL DOWNLOAD TASK (direct files via HTTP chunked downloader)
# ══════════════════════════════════════════════════════════════════════════════
class GeneralDownloadTask:
    download_type = "general"

    def __init__(self, url, save_dir, task_id):
        self.url       = url
        self.save_dir  = save_dir
        self.task_id   = task_id
        self.status    = "queued"
        self.title     = "Preparing…"
        self.progress  = 0.0
        self.speed     = ""
        self.eta       = ""
        self.size      = ""
        self.filename  = ""
        self.error_msg = ""
        self.category  = "other"
        self.started   = datetime.now()
        self._cancel   = threading.Event()

    def cancel(self):
        self._cancel.set()


# ══════════════════════════════════════════════════════════════════════════════
#  DOWNLOAD MANAGER
# ══════════════════════════════════════════════════════════════════════════════
class DownloadManager:
    def __init__(self, update_cb):
        self.tasks     = {}
        self.update_cb = update_cb
        self._id_ctr   = 0
        self._lock     = threading.Lock()

    def _next_id(self):
        with self._lock:
            self._id_ctr += 1
            return self._id_ctr

    # ── Video download (yt-dlp) ───────────────────────────────────────────────

    def add(self, url, save_dir, quality="best", subtitle="none", cookie_browser="none"):
        tid  = self._next_id()
        task = DownloadTask(url, save_dir, quality, tid, subtitle, cookie_browser)
        self.tasks[tid] = task
        self.update_cb(tid, task)
        threading.Thread(target=self._run, args=(task,), daemon=True).start()
        return tid

    def cancel(self, task_id):
        task = self.tasks.get(task_id)
        if task:
            task.cancel()
            task.status = "cancelled"
            self.update_cb(task_id, task)

    def fetch_formats(self, url, cookie_browser="none"):
        opts = {"quiet": True, "no_warnings": True}
        if cookie_browser and cookie_browser != "none":
            opts["cookiesfrombrowser"] = (cookie_browser,)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info    = ydl.extract_info(url, download=False)
            formats = info.get("formats", [])
            title   = info.get("title", url)
            return title, formats

    def _build_format_string(self, quality):
        q = quality
        if q == "best":
            return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        elif q == "1080p":
            return "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]"
        elif q == "720p":
            return "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]"
        elif q == "480p":
            return "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best[height<=480]"
        elif q == "360p":
            return "bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=360]+bestaudio/best[height<=360]"
        elif q == "audio":
            return "bestaudio[ext=m4a]/bestaudio"
        elif q.isdigit():
            return f"{q}+bestaudio[ext=m4a]/{q}+bestaudio/best"
        else:
            return "bestvideo+bestaudio/best"

    def _unique_outtmpl(self, save_dir):
        return os.path.join(save_dir, "%(title)s.%(ext)s")

    def _run(self, task: DownloadTask):
        task.status = "fetching"
        self.update_cb(task.task_id, task)

        def progress_hook(d):
            if task._cancel.is_set():
                raise yt_dlp.utils.DownloadError("Cancelled by user")
            if d["status"] == "downloading":
                task.status   = "downloading"
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done  = d.get("downloaded_bytes", 0)
                task.progress = (done / total * 100) if total else 0
                task.speed    = d.get("_speed_str", "").strip()
                task.eta      = d.get("_eta_str", "").strip()
                if total:
                    task.size = _fmt_bytes(total)
                task.filename = d.get("filename", "")
            elif d["status"] == "finished":
                task.progress = 100
                task.speed    = ""
                task.eta      = ""
            self.update_cb(task.task_id, task)

        fmt = self._build_format_string(task.quality)

        ydl_opts = {
            "format":              fmt,
            "outtmpl":             self._unique_outtmpl(task.save_dir),
            "progress_hooks":      [progress_hook],
            "quiet":               True,
            "no_warnings":         True,
            "merge_output_format": "mp4",
            "nooverwrites":        True,
            "autonumber_start":    1,
        }

        if task.subtitle != "none":
            ydl_opts["writesubtitles"]    = True
            ydl_opts["writeautomaticsub"] = True
            lang_map = {"id": ["id", "id-ID"], "en": ["en", "en-US", "en-GB"], "all": ["all"]}
            ydl_opts["subtitleslangs"]    = lang_map.get(task.subtitle, ["all"])
            ydl_opts["subtitlesformat"]   = "srt/vtt/best"

        if task.cookie_browser != "none":
            ydl_opts["cookiesfrombrowser"] = (task.cookie_browser,)

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(task.url, download=False)
                task.title = info.get("title", task.url)[:80]
                self.update_cb(task.task_id, task)
                if task._cancel.is_set():
                    task.status = "cancelled"
                    self.update_cb(task.task_id, task)
                    return
                ydl.download([task.url])
            if not task._cancel.is_set():
                task.status   = "done"
                task.progress = 100
        except Exception as e:
            task.status    = "cancelled" if task._cancel.is_set() else "error"
            task.error_msg = str(e)[:120]
        self.update_cb(task.task_id, task)

    # ── General file download (HTTP chunked) ──────────────────────────────────

    def add_general(self, url, save_dir):
        tid  = self._next_id()
        task = GeneralDownloadTask(url, save_dir, tid)
        self.tasks[tid] = task
        self.update_cb(tid, task)
        threading.Thread(target=self._run_general, args=(task,), daemon=True).start()
        return tid

    def _run_general(self, task: GeneralDownloadTask):
        task.status = "fetching"
        self.update_cb(task.task_id, task)

        def on_info(filename, size_str, category):
            icon       = CATEGORY_ICONS.get(category, CATEGORY_ICONS["other"])
            task.title    = f"{icon} {filename}"
            task.size     = size_str
            task.category = category
            task.filename = filename
            task.status   = "downloading"
            self.update_cb(task.task_id, task)

        def on_progress(downloaded, total, speed, eta):
            task.progress = (downloaded / total * 100) if total else 0
            task.speed    = speed
            task.eta      = eta
            self.update_cb(task.task_id, task)

        engine = GeneralDownloadEngine(
            url=task.url,
            save_dir=task.save_dir,
            on_info=on_info,
            on_progress=on_progress,
            cancel_event=task._cancel,
        )
        filepath, err = engine.run()

        if task._cancel.is_set():
            task.status = "cancelled"
        elif err:
            task.status    = "error"
            task.error_msg = err[:120]
        else:
            task.status   = "done"
            task.progress = 100
            if filepath:
                task.filename = os.path.basename(filepath)
        self.update_cb(task.task_id, task)


# ══════════════════════════════════════════════════════════════════════════════
#  UI HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def _btn(parent, text, cmd, accent=False, small=False, danger=False, **kw):
    bg   = COLORS["accent"] if accent else (COLORS["error"] if danger else COLORS["bg3"])
    fg   = COLORS["bg"]     if accent else (COLORS["white"] if danger else COLORS["text"])
    abg  = COLORS["accent2"] if accent else (COLORS["bg3"] if danger else COLORS["bg"])
    font = FONT_SMALL if small else FONT_BASE
    b = tk.Button(parent, text=text, command=cmd,
                  bg=bg, fg=fg, activebackground=abg, activeforeground=fg,
                  relief="flat", cursor="hand2", font=font,
                  padx=12 if not small else 8, pady=6 if not small else 3, **kw)
    b.bind("<Enter>", lambda e: b.config(bg=abg))
    b.bind("<Leave>", lambda e: b.config(bg=bg))
    return b

def _entry(parent, textvariable=None, width=40, **kw):
    return tk.Entry(parent, textvariable=textvariable, width=width,
                    bg=COLORS["bg3"], fg=COLORS["text"],
                    insertbackground=COLORS["accent"], relief="flat",
                    font=FONT_BASE, bd=0, highlightthickness=1,
                    highlightbackground=COLORS["border"],
                    highlightcolor=COLORS["accent"], **kw)


# ══════════════════════════════════════════════════════════════════════════════
#  RESOLUTION PICKER DIALOG  (video-only)
# ══════════════════════════════════════════════════════════════════════════════
class ResolutionDialog(tk.Toplevel):

    def __init__(self, parent, url, manager, save_dir, subtitle, cookie_browser):
        super().__init__(parent)
        self.url            = url
        self.manager        = manager
        self.save_dir       = save_dir
        self.subtitle       = subtitle
        self.cookie_browser = cookie_browser

        self.title("Select Resolution")
        self.configure(bg=COLORS["bg"])
        self.geometry("480x440")
        self.resizable(False, False)
        self.grab_set()
        self._build()
        self._fetch()

    def _build(self):
        hdr = tk.Frame(self, bg=COLORS["bg2"], height=44)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="Select Resolution", bg=COLORS["bg2"],
                 fg=COLORS["accent"], font=FONT_BOLD).pack(side="left", padx=16)

        tk.Label(self, text=self.url[:65] + ("…" if len(self.url) > 65 else ""),
                 bg=COLORS["bg"], fg=COLORS["text3"], font=FONT_SMALL).pack(
                 padx=12, pady=(8, 0), anchor="w")

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x", pady=6)

        self._status_lbl = tk.Label(self, text="⏳ Fetching available formats…",
                                    bg=COLORS["bg"], fg=COLORS["warning"], font=FONT_BASE)
        self._status_lbl.pack(pady=8)

        list_outer = tk.Frame(self, bg=COLORS["bg"])
        list_outer.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        self._canvas = tk.Canvas(list_outer, bg=COLORS["bg"], highlightthickness=0)
        sb = tk.Scrollbar(list_outer, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._fmt_frame = tk.Frame(self._canvas, bg=COLORS["bg"])
        self._fmt_win   = self._canvas.create_window((0, 0), window=self._fmt_frame, anchor="nw")
        self._fmt_frame.bind("<Configure>", lambda e: self._canvas.configure(
            scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfig(
            self._fmt_win, width=e.width))

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")
        btn_row = tk.Frame(self, bg=COLORS["bg2"])
        btn_row.pack(fill="x", padx=12, pady=8)
        _btn(btn_row, "Cancel", self.destroy, small=True).pack(side="right")
        _btn(btn_row, "↓ Download Best", self._download_best,
             accent=True, small=True).pack(side="right", padx=(0, 8))

    def _fetch(self):
        def run():
            try:
                title, formats = self.manager.fetch_formats(self.url, self.cookie_browser)
                self.after(0, lambda: self._populate(title, formats))
            except Exception as e:
                self.after(0, lambda: self._status_lbl.config(
                    text=f"❌ {str(e)[:80]}", fg=COLORS["error"]))
        threading.Thread(target=run, daemon=True).start()

    def _populate(self, title, formats):
        self._status_lbl.config(text=f"🎬 {title[:58]}", fg=COLORS["text2"])

        seen = {}
        audio_only = []
        for f in formats:
            vcodec = f.get("vcodec", "none")
            acodec = f.get("acodec", "none")
            h      = f.get("height")
            tbr    = f.get("tbr") or 0
            if vcodec == "none":
                if acodec != "none":
                    audio_only.append(f)
                continue
            if not h:
                continue
            if h not in seen or tbr > (seen[h].get("tbr") or 0):
                seen[h] = f

        for w in self._fmt_frame.winfo_children():
            w.destroy()

        rows = sorted(seen.items(), reverse=True)
        if not rows:
            tk.Label(self._fmt_frame, text="No video formats found.",
                     bg=COLORS["bg"], fg=COLORS["text3"], font=FONT_BASE).pack(pady=20)
            return

        hdr = tk.Frame(self._fmt_frame, bg=COLORS["bg3"])
        hdr.pack(fill="x", pady=(0, 4))
        for txt, w in [("Resolution", 12), ("Ext", 6), ("Est. Size", 12), ("", 1)]:
            tk.Label(hdr, text=txt, bg=COLORS["bg3"], fg=COLORS["text3"],
                     font=FONT_SMALL, width=w, anchor="w").pack(side="left", padx=6, pady=4)

        for height, fmt in rows:
            ext   = fmt.get("ext", "mp4")
            fsize = fmt.get("filesize") or fmt.get("filesize_approx") or 0
            tbr   = fmt.get("tbr") or 0
            size_str = _fmt_bytes(fsize) if fsize else (f"~{int(tbr*300/8/1024/1024)} MB" if tbr else "—")
            quality_key = f"{height}p"

            row = tk.Frame(self._fmt_frame, bg=COLORS["panel"],
                           highlightthickness=1, highlightbackground=COLORS["border"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text=f"{height}p", bg=COLORS["panel"], fg=COLORS["text"],
                     font=FONT_BOLD, width=12, anchor="w").pack(side="left", padx=8, pady=7)
            tk.Label(row, text=ext.upper(), bg=COLORS["panel"], fg=COLORS["text2"],
                     font=FONT_SMALL, width=6, anchor="w").pack(side="left")
            tk.Label(row, text=size_str, bg=COLORS["panel"], fg=COLORS["text2"],
                     font=FONT_SMALL, width=12, anchor="w").pack(side="left")
            _btn(row, "↓ Download",
                 lambda qk=quality_key: self._download(qk),
                 accent=True, small=True).pack(side="right", padx=8)

        if audio_only:
            row = tk.Frame(self._fmt_frame, bg=COLORS["panel"],
                           highlightthickness=1, highlightbackground=COLORS["border"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text="Audio only", bg=COLORS["panel"], fg=COLORS["text"],
                     font=FONT_BOLD, width=12, anchor="w").pack(side="left", padx=8, pady=7)
            tk.Label(row, text="M4A", bg=COLORS["panel"], fg=COLORS["text2"],
                     font=FONT_SMALL, width=6, anchor="w").pack(side="left")
            tk.Label(row, text="—", bg=COLORS["panel"], fg=COLORS["text2"],
                     font=FONT_SMALL, width=12, anchor="w").pack(side="left")
            _btn(row, "↓ Download", lambda: self._download("audio"),
                 accent=True, small=True).pack(side="right", padx=8)

    def _download(self, quality):
        self.manager.add(self.url, self.save_dir, quality, self.subtitle, self.cookie_browser)
        self.destroy()

    def _download_best(self):
        self._download("best")


# ══════════════════════════════════════════════════════════════════════════════
#  DOWNLOAD ROW
# ══════════════════════════════════════════════════════════════════════════════
class DownloadRow(tk.Frame):
    STATUS_COLORS = {
        "queued":      COLORS["text3"],
        "fetching":    COLORS["warning"],
        "downloading": COLORS["accent"],
        "done":        COLORS["success"],
        "error":       COLORS["error"],
        "cancelled":   COLORS["text3"],
    }
    STATUS_ICONS = {
        "queued": "○", "fetching": "◌", "downloading": "↓",
        "done": "✓", "error": "✕", "cancelled": "⊘",
    }

    def __init__(self, parent, task, cancel_cb, **kw):
        super().__init__(parent, bg=COLORS["panel"], **kw)
        self.task      = task
        self.cancel_cb = cancel_cb
        self._build()

    def _build(self):
        self.config(highlightthickness=1, highlightbackground=COLORS["border"], pady=2)
        top = tk.Frame(self, bg=COLORS["panel"])
        top.pack(fill="x", padx=12, pady=(8, 2))
        self._icon  = tk.Label(top, text="○", fg=COLORS["text3"],
                               bg=COLORS["panel"], font=("Segoe UI", 13))
        self._icon.pack(side="left")
        self._title = tk.Label(top, text=self.task.title, fg=COLORS["text"],
                               bg=COLORS["panel"], font=FONT_BOLD, anchor="w")
        self._title.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self._cancel_btn = _btn(top, "✕", self._on_cancel, small=True, danger=True)
        self._cancel_btn.pack(side="right")

        pb = tk.Frame(self, bg=COLORS["panel"])
        pb.pack(fill="x", padx=12, pady=2)
        self._pb_bg   = tk.Frame(pb, bg=COLORS["bg3"], height=4)
        self._pb_bg.pack(fill="x")
        self._pb_fill = tk.Frame(self._pb_bg, bg=COLORS["accent"], height=4)
        self._pb_fill.place(x=0, y=0, relheight=1.0, relwidth=0.0)

        bot = tk.Frame(self, bg=COLORS["panel"])
        bot.pack(fill="x", padx=12, pady=(0, 8))
        self._status_lbl = tk.Label(bot, text="Queued", fg=COLORS["text3"],
                                    bg=COLORS["panel"], font=FONT_SMALL)
        self._status_lbl.pack(side="left")
        self._type_lbl   = tk.Label(bot, text="", fg=COLORS["text3"],
                                    bg=COLORS["panel"], font=FONT_SMALL)
        self._type_lbl.pack(side="left", padx=(6, 0))
        self._speed_lbl  = tk.Label(bot, text="", fg=COLORS["accent"],
                                    bg=COLORS["panel"], font=FONT_MONO)
        self._speed_lbl.pack(side="left", padx=(10, 0))
        self._eta_lbl    = tk.Label(bot, text="", fg=COLORS["text2"],
                                    bg=COLORS["panel"], font=FONT_SMALL)
        self._eta_lbl.pack(side="left", padx=(6, 0))
        self._size_lbl   = tk.Label(bot, text="", fg=COLORS["text2"],
                                    bg=COLORS["panel"], font=FONT_SMALL)
        self._size_lbl.pack(side="right")
        self._pct_lbl    = tk.Label(bot, text="", fg=COLORS["text"],
                                    bg=COLORS["panel"], font=FONT_MONO)
        self._pct_lbl.pack(side="right", padx=(0, 8))

    def update(self, task):
        self.task  = task
        status     = task.status
        color      = self.STATUS_COLORS.get(status, COLORS["text2"])
        pct        = task.progress
        self._icon.config(text=self.STATUS_ICONS.get(status, "?"), fg=color)
        self._title.config(text=task.title)
        self._pb_fill.config(bg=color)
        self._pb_fill.place(relwidth=pct / 100)

        lbl = ("Complete" if status == "done" else
               f"Error: {task.error_msg[:50]}" if status == "error" else
               status.capitalize())
        self._status_lbl.config(text=lbl, fg=color)

        # Show download type badge
        if task.download_type == "general" and hasattr(task, "category"):
            cat  = task.category
            icon = CATEGORY_ICONS.get(cat, CATEGORY_ICONS["other"])
            self._type_lbl.config(text=icon, fg=COLORS["text3"])
        else:
            self._type_lbl.config(text="")

        self._speed_lbl.config(text=task.speed if status == "downloading" else "")
        self._eta_lbl.config(
            text=f"ETA {task.eta}" if task.eta and status == "downloading" else "")
        self._size_lbl.config(text=task.size)
        self._pct_lbl.config(
            text=f"{pct:.0f}%" if status in ("downloading", "done") else "", fg=color)
        if status in ("done", "error", "cancelled"):
            self._cancel_btn.pack_forget()

    def _on_cancel(self):
        self.cancel_cb(self.task.task_id)


# ══════════════════════════════════════════════════════════════════════════════
#  SETTINGS DIALOG
# ══════════════════════════════════════════════════════════════════════════════
class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: "App"):
        super().__init__(parent)
        self.app = parent
        self.title("Settings")
        self.configure(bg=COLORS["bg"])
        self.geometry("400x260")
        self.resizable(False, False)
        self.grab_set()
        self.wm_attributes("-alpha", parent._current_opacity)
        self._opacity_var = tk.DoubleVar(value=parent._current_opacity)
        self._build()

    def _build(self):
        hdr = tk.Frame(self, bg=COLORS["bg2"], height=44)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="Settings", bg=COLORS["bg2"],
                 fg=COLORS["accent"], font=FONT_BOLD).pack(side="left", padx=16)

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        # ── Theme buttons ──────────────────────────────────────────────────
        sec1 = tk.Frame(self, bg=COLORS["bg"], pady=14)
        sec1.pack(fill="x", padx=16)
        tk.Label(sec1, text="THEME", fg=COLORS["text3"], bg=COLORS["bg"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 8))

        btn_row = tk.Frame(sec1, bg=COLORS["bg"])
        btn_row.pack(fill="x")
        self._theme_btns = {}
        for name in THEMES:
            active = (name == self.app._current_theme)
            b = tk.Button(
                btn_row, text=name,
                bg=COLORS["accent"] if active else COLORS["bg3"],
                fg=COLORS["bg"]     if active else COLORS["text"],
                activebackground=COLORS["accent2"], activeforeground=COLORS["bg"],
                relief="flat", cursor="hand2", font=FONT_SMALL,
                padx=10, pady=5,
                command=lambda n=name: self._pick_theme(n),
            )
            b.pack(side="left", padx=(0, 6))
            self._theme_btns[name] = b

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        # ── Opacity slider ─────────────────────────────────────────────────
        sec2 = tk.Frame(self, bg=COLORS["bg"], pady=14)
        sec2.pack(fill="x", padx=16)
        top = tk.Frame(sec2, bg=COLORS["bg"])
        top.pack(fill="x")
        tk.Label(top, text="OPACITY", fg=COLORS["text3"], bg=COLORS["bg"],
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self._pct_lbl = tk.Label(top, fg=COLORS["accent"], bg=COLORS["bg"],
                                 font=FONT_SMALL,
                                 text=f"{int(self._opacity_var.get() * 100)}%")
        self._pct_lbl.pack(side="right")

        style = ttk.Style()
        style.configure("Settings.Horizontal.TScale",
                         background=COLORS["bg"], troughcolor=COLORS["bg3"],
                         sliderlength=14, sliderrelief="flat")
        ttk.Scale(sec2, from_=0.4, to=1.0, orient="horizontal",
                  variable=self._opacity_var, style="Settings.Horizontal.TScale",
                  command=self._on_opacity).pack(fill="x", pady=(6, 0))

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")
        foot = tk.Frame(self, bg=COLORS["bg2"], pady=8)
        foot.pack(fill="x", padx=12)
        _btn(foot, "Close", self.destroy, small=True).pack(side="right")

    def _pick_theme(self, name: str) -> None:
        for n, b in self._theme_btns.items():
            active = (n == name)
            b.configure(
                bg=COLORS["accent"] if active else COLORS["bg3"],
                fg=COLORS["bg"]     if active else COLORS["text"],
            )
        self.app._apply_theme(name, self._opacity_var.get())
        self.configure(bg=COLORS["bg"])

    def _on_opacity(self, val) -> None:
        v = float(val)
        self._pct_lbl.config(text=f"{int(v * 100)}%")
        self.wm_attributes("-alpha", v)
        self.app._apply_theme(self.app._current_theme, v)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ══════════════════════════════════════════════════════════════════════════════
class App(tk.Tk):
    def __init__(self, start_url="", start_type="auto", lock_server=None):
        super().__init__()
        self.title("VDM — Internet Download Manager")
        self.geometry("780x640")
        self.minsize(640, 480)
        self._lock_server = lock_server

        # Apply saved theme before building any widgets
        _cfg = load_settings()
        self._current_theme   = _cfg["theme"]
        self._current_opacity = _cfg["opacity"]
        for k, v in THEMES.get(self._current_theme, THEMES["Dark"]).items():
            COLORS[k] = v

        self.configure(bg=COLORS["bg"])

        self._rows           = {}
        self._tw             = []   # (widget, color_key) for live retheming
        self._queue          = queue.Queue()
        self._save_dir       = tk.StringVar(value=str(Path.home() / "Downloads"))
        self._subtitle       = tk.StringVar(value="none")
        self._cookie_browser = tk.StringVar(value="none")

        self.manager = DownloadManager(self._on_task_update)
        self._build_ui()
        self._poll()
        self._listen_for_ipc()

        self.wm_attributes("-alpha", self._current_opacity)

        if not YT_DLP_AVAILABLE:
            messagebox.showerror("Missing dependency",
                                 "yt-dlp not installed.\nRun: pip install yt-dlp")

        if start_url:
            if start_type == "general":
                self.after(300, lambda: self._start_general(start_url))
            else:
                self._url_var.set(start_url)
                self.after(600, self._on_download_btn)

    # ── IPC listener ─────────────────────────────────────────────────────────

    def _listen_for_ipc(self):
        if not self._lock_server:
            return
        def _accept():
            while True:
                try:
                    conn, _ = self._lock_server.accept()
                    data = conn.recv(4096).decode()
                    conn.close()
                    msg = json.loads(data)
                    url = msg.get("url", "")
                    typ = msg.get("type", "auto")
                    if url:
                        self._queue.put(("ipc_url", url, typ))
                except Exception:
                    break
        threading.Thread(target=_accept, daemon=True).start()

    def _on_task_update(self, task_id, task):
        self._queue.put((task_id, task))

    def _poll(self):
        try:
            while True:
                item = self._queue.get_nowait()
                if isinstance(item, tuple) and item[0] == "ipc_url":
                    _, url, typ = item
                    self.deiconify()
                    self.lift()
                    self.focus_force()
                    if typ == "general":
                        self._start_general(url)
                    else:
                        self._url_var.set(url)
                        self._on_download_btn()
                else:
                    task_id, task = item
                    self._apply_update(task_id, task)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _apply_update(self, task_id, task):
        if task_id in self._rows:
            self._rows[task_id].update(task)
        else:
            row = DownloadRow(self._list_frame, task, cancel_cb=self.manager.cancel)
            row.pack(fill="x", pady=(0, 6))
            self._rows[task_id] = row
        self._update_stats()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        hdr = tk.Frame(self, bg=COLORS["bg2"], height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        _lbl_vdm = tk.Label(hdr, text="▼  VDM", bg=COLORS["bg2"], fg=COLORS["accent"],
                 font=FONT_BIG)
        _lbl_vdm.pack(side="left", padx=20)
        _lbl_sub = tk.Label(hdr, text="Internet Download Manager", bg=COLORS["bg2"],
                 fg=COLORS["text3"], font=FONT_SMALL)
        _lbl_sub.pack(side="left")
        self._stats_lbl = tk.Label(hdr, text="", bg=COLORS["bg2"],
                                   fg=COLORS["text2"], font=FONT_SMALL)
        self._stats_lbl.pack(side="right", padx=20)
        self._tw += [(hdr, "bg2"), (_lbl_vdm, "bg2"), (_lbl_sub, "bg2"),
                     (self._stats_lbl, "bg2")]

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        inner = tk.Frame(self, bg=COLORS["bg2"])
        inner.pack(fill="x", padx=16, pady=12)
        self._tw.append((inner, "bg2"))

        # Row 1: URL
        r1 = tk.Frame(inner, bg=COLORS["bg2"])
        r1.pack(fill="x", pady=(0, 8))
        self._tw.append((r1, "bg2"))
        _lbl_url = tk.Label(r1, text="URL", fg=COLORS["text2"], bg=COLORS["bg2"],
                 font=FONT_SMALL, width=7, anchor="w")
        _lbl_url.pack(side="left")
        self._tw.append((_lbl_url, "bg2"))
        self._url_var = tk.StringVar()
        url_e = _entry(r1, textvariable=self._url_var)
        url_e.pack(side="left", fill="x", expand=True, padx=(0, 8))
        url_e.bind("<Return>", lambda e: self._on_download_btn())
        _btn(r1, "Paste", self._paste_url, small=True).pack(side="left")

        # Row 2: options
        r2 = tk.Frame(inner, bg=COLORS["bg2"])
        r2.pack(fill="x", pady=(0, 8))
        self._tw.append((r2, "bg2"))
        _lbl_save = tk.Label(r2, text="Save to", fg=COLORS["text2"], bg=COLORS["bg2"],
                 font=FONT_SMALL, width=7, anchor="w")
        _lbl_save.pack(side="left")
        self._tw.append((_lbl_save, "bg2"))
        _entry(r2, textvariable=self._save_dir).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        _btn(r2, "Browse", self._browse_dir, small=True).pack(side="left", padx=(0, 12))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox",
            fieldbackground=COLORS["bg3"], background=COLORS["bg3"],
            foreground=COLORS["text"], selectbackground=COLORS["accent_dim"],
            selectforeground=COLORS["text"], bordercolor=COLORS["border"],
            darkcolor=COLORS["bg3"], lightcolor=COLORS["bg3"], arrowcolor=COLORS["text2"])

        _lbl_sub2 = tk.Label(r2, text="Subtitles", fg=COLORS["text2"], bg=COLORS["bg2"],
                 font=FONT_SMALL)
        _lbl_sub2.pack(side="left", padx=(0, 6))
        self._tw.append((_lbl_sub2, "bg2"))
        ttk.Combobox(r2, textvariable=self._subtitle, width=9,
                     values=["none", "Indonesian", "English", "All"],
                     state="readonly", font=FONT_SMALL).pack(side="left", padx=(0, 12))

        _lbl_ck = tk.Label(r2, text="Cookies", fg=COLORS["text2"], bg=COLORS["bg2"],
                 font=FONT_SMALL)
        _lbl_ck.pack(side="left", padx=(0, 6))
        self._tw.append((_lbl_ck, "bg2"))
        ttk.Combobox(r2, textvariable=self._cookie_browser, width=9,
                     values=["none", "chrome", "firefox", "edge", "brave", "opera"],
                     state="readonly", font=FONT_SMALL).pack(side="left", padx=(0, 12))

        _btn(r2, "↓  Download", self._on_download_btn, accent=True).pack(side="left")

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        toolbar = tk.Frame(self, bg=COLORS["bg"], pady=6)
        toolbar.pack(fill="x", padx=16)
        _lbl_dl = tk.Label(toolbar, text="Downloads", fg=COLORS["text"], bg=COLORS["bg"],
                 font=FONT_BOLD)
        _lbl_dl.pack(side="left")
        self._tw += [(toolbar, "bg"), (_lbl_dl, "bg")]
        _btn(toolbar, "Clear Finished", self._clear_finished, small=True).pack(side="right")
        _btn(toolbar, "Open Folder", self._open_folder, small=True).pack(
            side="right", padx=(0, 6))
        _btn(toolbar, "⚙ Settings", lambda: SettingsDialog(self), small=True).pack(
            side="right", padx=(0, 6))

        outer = tk.Frame(self, bg=COLORS["bg"])
        outer.pack(fill="both", expand=True)
        self._tw.append((outer, "bg"))
        canvas = tk.Canvas(outer, bg=COLORS["bg"], highlightthickness=0)
        self._scroll_canvas = canvas
        self._tw.append((canvas, "bg"))
        sb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self._list_frame = tk.Frame(canvas, bg=COLORS["bg"])
        self._tw.append((self._list_frame, "bg"))
        win_id = canvas.create_window((0, 0), window=self._list_frame, anchor="nw")
        self._list_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
            lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.bind_all("<MouseWheel>",
            lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        self._placeholder = tk.Label(self._list_frame,
            text="No downloads yet.\nPaste a URL and press Download.\n\n"
                 "Supports: video streaming sites (YouTube, TikTok, Vimeo…)\n"
                 "and direct files (MP4, ZIP, EXE, PDF, and more)",
            fg=COLORS["text3"], bg=COLORS["bg"], font=FONT_MED, justify="center")
        self._placeholder.pack(expand=True, pady=60)
        self._tw.append((self._placeholder, "bg"))

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")
        sb2 = tk.Frame(self, bg=COLORS["bg2"], height=24)
        sb2.pack(fill="x")
        sb2.pack_propagate(False)
        self._status_bar_lbl = tk.Label(sb2,
            text="Ready  •  Videos: yt-dlp  •  Files: multi-threaded HTTP",
            bg=COLORS["bg2"], fg=COLORS["text3"], font=FONT_SMALL)
        self._status_bar_lbl.pack(side="left", padx=12)
        self._tw += [(sb2, "bg2"), (self._status_bar_lbl, "bg2")]

    # ── Download initiation ───────────────────────────────────────────────────

    def _on_download_btn(self):
        url = self._url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please enter a URL first.")
            return
        if not url.startswith("http"):
            messagebox.showwarning("Invalid URL", "URL must start with http:// or https://")
            return

        save_dir = self._save_dir.get().strip() or str(Path.home() / "Downloads")
        os.makedirs(save_dir, exist_ok=True)
        self._url_var.set("")
        self._placeholder.pack_forget()

        dl_type = _detect_download_type(url)

        if dl_type == "general":
            self.manager.add_general(url, save_dir)
        else:
            sub_map  = {"none": "none", "Indonesian": "id", "English": "en", "All": "all"}
            subtitle = sub_map.get(self._subtitle.get(), "none")
            ResolutionDialog(self, url, self.manager, save_dir, subtitle,
                             self._cookie_browser.get())

    def _start_general(self, url):
        save_dir = self._save_dir.get().strip() or str(Path.home() / "Downloads")
        os.makedirs(save_dir, exist_ok=True)
        self.manager.add_general(url, save_dir)
        self._placeholder.pack_forget()

    # ── Toolbar actions ───────────────────────────────────────────────────────

    def _paste_url(self):
        try:
            self._url_var.set(self.clipboard_get().strip())
        except Exception:
            pass

    def _browse_dir(self):
        d = filedialog.askdirectory(initialdir=self._save_dir.get())
        if d:
            self._save_dir.set(d)

    def _open_folder(self):
        path = self._save_dir.get()
        if os.path.isdir(path):
            if sys.platform == "win32":
                os.startfile(path)
            else:
                subprocess.Popen(
                    ["open" if sys.platform == "darwin" else "xdg-open", path])

    def _clear_finished(self):
        for tid in [tid for tid, r in self._rows.items()
                    if r.task.status in ("done", "error", "cancelled")]:
            self._rows[tid].destroy()
            del self._rows[tid]
            self.manager.tasks.pop(tid, None)
        if not self._rows:
            self._placeholder.pack(expand=True, pady=60)
        self._update_stats()

    def _apply_theme(self, theme_name: str, opacity: float) -> None:
        self._current_theme   = theme_name
        self._current_opacity = opacity
        for k, v in THEMES[theme_name].items():
            COLORS[k] = v
        self.configure(bg=COLORS["bg"])
        self.wm_attributes("-alpha", opacity)
        for w, key in self._tw:
            try:
                w.configure(bg=COLORS[key])
            except Exception:
                pass
        # Re-style ttk widgets
        style = ttk.Style()
        style.configure("TCombobox",
            fieldbackground=COLORS["bg3"], background=COLORS["bg3"],
            foreground=COLORS["text"], selectbackground=COLORS["accent_dim"],
            selectforeground=COLORS["text"], bordercolor=COLORS["border"],
            darkcolor=COLORS["bg3"], lightcolor=COLORS["bg3"],
            arrowcolor=COLORS["text2"])
        # Rebuild download rows so they pick up new accent/panel colors
        for tid, row in list(self._rows.items()):
            task = row.task
            row.destroy()
            new_row = DownloadRow(self._list_frame, task, cancel_cb=self.manager.cancel)
            new_row.pack(fill="x", pady=(0, 6))
            self._rows[tid] = new_row
            new_row.update(task)
        if not self._rows:
            self._placeholder.pack(expand=True, pady=60)
        save_settings(theme_name, opacity)

    def _update_stats(self):
        tasks  = list(self.manager.tasks.values())
        active = sum(1 for t in tasks if t.status == "downloading")
        done   = sum(1 for t in tasks if t.status == "done")
        errors = sum(1 for t in tasks if t.status == "error")
        parts  = []
        if active: parts.append(f"{active} downloading")
        if done:   parts.append(f"{done} done")
        if errors: parts.append(f"{errors} failed")
        if tasks:  parts.append(f"{len(tasks)} total")
        self._stats_lbl.config(text="  ·  ".join(parts))


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url",     default="")
    parser.add_argument("--quality", default="best")
    parser.add_argument("--type",    default="auto",
                        choices=["auto", "video", "general"])
    args, _ = parser.parse_known_args()

    start_url  = args.url
    start_type = args.type

    if start_url.startswith("vdm://"):
        qs         = urllib.parse.parse_qs(urllib.parse.urlparse(start_url).query)
        start_url  = qs.get("url", [""])[0]
        start_type = qs.get("type", [start_type])[0]

    # Auto-detect type if not specified
    if start_type == "auto" and start_url:
        start_type = _detect_download_type(start_url)

    is_primary, lock_server = _try_become_server()

    if not is_primary:
        if start_url:
            _send_to_existing(start_url, start_type)
        else:
            _send_to_existing("", "auto")
        sys.exit(0)

    app = App(start_url=start_url, start_type=start_type, lock_server=lock_server)
    app.mainloop()
