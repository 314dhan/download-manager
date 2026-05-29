# Acrylic UI Transparency Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply Windows Acrylic backdrop blur to the VDM desktop app so the blurred desktop is visible through the download list area while all UI chrome stays readable.

**Architecture:** `pywinstyles.apply_style()` hooks into the Windows DWM API after Tkinter creates the window. Changing `COLORS["bg"]` to `"#000001"` (pywinstyles' transparency sentinel) makes every widget that uses that color see-through to the acrylic layer. Header, input area, and download row panels use their own darker colors and stay opaque. A `try/except` guard keeps the app working on non-Windows or if pywinstyles is not installed.

**Tech Stack:** Python, Tkinter, pywinstyles

---

### Task 1: Add pywinstyles dependency

**Files:**
- Modify: `app/requirements.txt`

- [ ] **Step 1: Add pywinstyles to requirements**

Open `app/requirements.txt` and make it:

```
yt-dlp>=2024.1.0
pywinstyles>=1.0
```

- [ ] **Step 2: Install it**

```bash
cd app
pip install pywinstyles
```

Expected: `Successfully installed pywinstyles-x.x.x` (or "already satisfied")

- [ ] **Step 3: Commit**

```bash
git add app/requirements.txt
git commit -m "chore: add pywinstyles for Windows Acrylic UI effect"
```

---

### Task 2: Change bg color to transparency sentinel and apply Acrylic

**Files:**
- Modify: `app/app.py` — `COLORS` dict (line 119) and `App.__init__` (line 653)

**What changes and why:**

`COLORS["bg"]` is used for the root window, the outer scroll frame, the canvas, the list frame, and the placeholder label — all the "empty space" areas. Changing it to `"#000001"` makes those areas transparent to the DWM acrylic layer that `pywinstyles` enables. Everything else (`bg2`, `panel`, `bg3`) keeps its solid dark color so the header, input row, and download cards remain readable.

- [ ] **Step 1: Change `COLORS["bg"]` to the transparency sentinel**

In `app/app.py`, find the `COLORS` dict (around line 119):

```python
COLORS = {
    "bg": "#0d0d0f", "bg2": "#141417", "bg3": "#1c1c21",
    ...
}
```

Change only the `"bg"` value:

```python
COLORS = {
    "bg": "#000001", "bg2": "#141417", "bg3": "#1c1c21",
    "panel": "#1a1a1f", "border": "#2a2a32",
    "accent": "#00c8ff", "accent2": "#0099cc", "accent_dim": "#003d4d",
    "success": "#00e676", "warning": "#ffab40", "error": "#ff5252",
    "text": "#e8e8ef", "text2": "#9090a0", "text3": "#555565", "white": "#ffffff",
    "cat_video": "#00c8ff", "cat_audio": "#a78bfa", "cat_doc": "#ffab40",
    "cat_archive": "#ff8c00", "cat_image": "#00e676", "cat_program": "#ff5252",
}
```

- [ ] **Step 2: Apply Acrylic in `App.__init__`**

In `App.__init__` (around line 653), add the pywinstyles import at the top of the file (after the existing imports) and apply the effect at the end of `__init__`, right after `self._listen_for_ipc()`:

Add to imports section (after `import urllib.parse`):

```python
try:
    import pywinstyles as _pywinstyles
    _PYWINSTYLES_AVAILABLE = True
except ImportError:
    _PYWINSTYLES_AVAILABLE = False
```

Add at the end of `App.__init__`, after the `if start_url:` block:

```python
        if _PYWINSTYLES_AVAILABLE:
            try:
                _pywinstyles.apply_style(self, "acrylic")
            except Exception:
                pass
```

- [ ] **Step 3: Run the app and verify the effect**

```bash
cd app
python app.py
```

Expected: The VDM window opens. The download list area (empty space between cards, and when empty) shows the blurred desktop behind it. The header bar, input row, and status bar remain solid dark. Download cards remain solid dark.

If the window background is solid black instead of blurred, confirm `pywinstyles` installed correctly: `pip show pywinstyles`.

- [ ] **Step 4: Commit**

```bash
git add app/app.py
git commit -m "feat: apply Windows Acrylic backdrop blur to main window"
```
