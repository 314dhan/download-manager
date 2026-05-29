"""
VDM General Downloader — multi-threaded chunked HTTP download engine.
Used for direct file URLs (not streaming platforms — those use yt-dlp).
"""
import os
import threading
import time
import urllib.request
import urllib.parse
import re


NUM_THREADS = 8
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

CATEGORY_EXTS = {
    "video":    {".mp4", ".avi", ".mkv", ".webm", ".mov", ".flv",
                 ".wmv", ".m4v", ".ts", ".mpg", ".mpeg", ".3gp", ".ogv"},
    "audio":    {".mp3", ".m4a", ".aac", ".flac", ".wav",
                 ".ogg", ".wma", ".opus"},
    "document": {".pdf", ".doc", ".docx", ".xls", ".xlsx",
                 ".ppt", ".pptx", ".txt", ".csv", ".rtf", ".odt"},
    "archive":  {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "image":    {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico"},
    "program":  {".exe", ".msi", ".dmg", ".apk", ".deb", ".rpm", ".pkg"},
}

CATEGORY_ICONS = {
    "video":    "[VID]",
    "audio":    "[AUD]",
    "document": "[DOC]",
    "archive":  "[ZIP]",
    "image":    "[IMG]",
    "program":  "[EXE]",
    "other":    "[FILE]",
}


def get_file_category(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    for cat, exts in CATEGORY_EXTS.items():
        if ext in exts:
            return cat
    return "other"


def fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_speed(bps: float) -> str:
    return fmt_bytes(bps) + "/s"


def _extract_filename(headers, url: str) -> str:
    cd = str(headers.get("Content-Disposition", "") if hasattr(headers, "get") else "")
    m = re.search(r'filename[^;=\n]*=(["\']?)([^\'";\n]+)\1', cd)
    if m:
        return urllib.parse.unquote(m.group(2).strip())
    path = urllib.parse.urlparse(url).path
    name = urllib.parse.unquote(os.path.basename(path))
    return name if (name and "." in name) else "download"


def _unique_path(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


class GeneralDownloadEngine:
    """
    Downloads a file from a direct URL using multi-threaded chunked HTTP with resume.

    Callbacks (all optional, called from worker threads):
        on_info(filename, size_str, category)          — once, after HEAD request
        on_progress(downloaded, total, speed, eta)     — ~4x per second
    """

    def __init__(self, url: str, save_dir: str, filename: str = None,
                 num_threads: int = NUM_THREADS,
                 on_info=None, on_progress=None, cancel_event=None):
        self.url         = url
        self.save_dir    = save_dir
        self.filename    = filename
        self.num_threads = num_threads
        self.on_info     = on_info
        self.on_progress = on_progress
        self.cancel      = cancel_event or threading.Event()
        self._lock       = threading.Lock()
        self._downloaded = 0
        self._total      = 0
        self._last_t     = 0.0
        self._last_b     = 0

    def run(self):
        """Blocking. Returns (filepath, error_str | None)."""
        try:
            head_req = urllib.request.Request(
                self.url, method="HEAD",
                headers={"User-Agent": USER_AGENT}
            )
            content_length = 0
            accept_ranges  = False
            try:
                with urllib.request.urlopen(head_req, timeout=15) as r:
                    hdrs           = r.headers
                    content_length = int(hdrs.get("Content-Length") or 0)
                    accept_ranges  = hdrs.get("Accept-Ranges", "none").lower() == "bytes"
                    if not self.filename:
                        self.filename = _extract_filename(hdrs, self.url)
            except Exception:
                if not self.filename:
                    self.filename = _extract_filename({}, self.url)

            filepath      = _unique_path(os.path.join(self.save_dir, self.filename))
            self.filename = os.path.basename(filepath)
            self._total   = content_length

            if self.on_info:
                cat = get_file_category(self.filename)
                size_str = fmt_bytes(content_length) if content_length else "?"
                self.on_info(self.filename, size_str, cat)

            use_chunked = (
                content_length > 1 * 1024 * 1024
                and accept_ranges
                and self.num_threads > 1
            )
            if use_chunked:
                return self._chunked(filepath, content_length)
            return self._streaming(filepath)

        except Exception as e:
            return None, str(e)

    # ── Chunked parallel download ─────────────────────────────────────────────

    def _chunked(self, filepath: str, total: int):
        chunk_sz = total // self.num_threads
        ranges = [
            (i * chunk_sz,
             (i + 1) * chunk_sz - 1 if i < self.num_threads - 1 else total - 1)
            for i in range(self.num_threads)
        ]
        parts    = [f"{filepath}.part{i}" for i in range(self.num_threads)]
        existing = [os.path.getsize(p) if os.path.exists(p) else 0 for p in parts]

        self._downloaded = sum(existing)
        self._last_t     = time.monotonic()
        self._last_b     = self._downloaded

        errors  = [None] * self.num_threads
        threads = [
            threading.Thread(
                target=self._dl_range,
                args=(i, ranges[i][0], ranges[i][1], parts[i], existing[i], errors),
                daemon=True,
            )
            for i in range(self.num_threads)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        if self.cancel.is_set():
            return None, "Cancelled"

        err = next((e for e in errors if e), None)
        if err:
            for p in parts:
                try:
                    os.remove(p)
                except OSError:
                    pass
            return None, err

        with open(filepath, "wb") as out:
            for p in parts:
                with open(p, "rb") as f:
                    out.write(f.read())
                os.remove(p)
        return filepath, None

    def _dl_range(self, idx: int, start: int, end: int,
                  part_file: str, existing: int, errors: list):
        actual_start = start + existing
        if actual_start > end:
            return
        try:
            headers = {
                "Range": f"bytes={actual_start}-{end}",
                "User-Agent": USER_AGENT,
            }
            req = urllib.request.Request(self.url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                mode = "ab" if existing else "wb"
                with open(part_file, mode) as f:
                    while True:
                        if self.cancel.is_set():
                            return
                        data = resp.read(65536)
                        if not data:
                            break
                        f.write(data)
                        with self._lock:
                            self._downloaded += len(data)
                        self._tick()
        except Exception as e:
            errors[idx] = str(e)

    # ── Streaming (single thread, with resume) ────────────────────────────────

    def _streaming(self, filepath: str):
        tmp      = filepath + ".part"
        existing = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        self._downloaded = existing
        self._last_t     = time.monotonic()
        self._last_b     = existing

        headers = {"User-Agent": USER_AGENT}
        if existing:
            headers["Range"] = f"bytes={existing}-"

        try:
            req = urllib.request.Request(self.url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                if getattr(resp, "status", 200) == 416:
                    existing         = 0
                    self._downloaded = 0
                    req2 = urllib.request.Request(
                        self.url, headers={"User-Agent": USER_AGENT}
                    )
                    resp = urllib.request.urlopen(req2, timeout=30)

                mode = "ab" if existing else "wb"
                with open(tmp, mode) as f:
                    while True:
                        if self.cancel.is_set():
                            return None, "Cancelled"
                        data = resp.read(65536)
                        if not data:
                            break
                        f.write(data)
                        self._downloaded += len(data)
                        self._tick()
        except Exception as e:
            return None, str(e)

        os.rename(tmp, filepath)
        return filepath, None

    # ── Progress tick ─────────────────────────────────────────────────────────

    def _tick(self):
        now = time.monotonic()
        if now - self._last_t < 0.25:
            return
        elapsed      = now - self._last_t
        bps          = (self._downloaded - self._last_b) / elapsed
        self._last_t = now
        self._last_b = self._downloaded

        eta = ""
        if bps > 0 and self._total > 0:
            secs = max(0, (self._total - self._downloaded) / bps)
            if secs < 60:
                eta = f"{int(secs)}s"
            elif secs < 3600:
                eta = f"{int(secs // 60)}m {int(secs % 60)}s"
            else:
                eta = f"{int(secs // 3600)}h {int((secs % 3600) // 60)}m"

        if self.on_progress:
            self.on_progress(self._downloaded, self._total, fmt_speed(bps), eta)
