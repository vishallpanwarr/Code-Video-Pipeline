# CodingVishal.py 4K Image & Video Automation Pipeline

Local Windows automation pipeline built around `generator.html` to generate 4K transparent PNGs (`3840x2160`) and convert each into a 4K H.264 MP4 video with `"What is the output ?"` and a clean silent stereo AAC audio stream.

## Files

- `generator.html` — Your base 4K code photo generator (transparent background, no line numbers, Python syntax highlighting, macOS dots, Python icon, static `CodingVishal.py` tab title, `{{NUM}}` replacement).
- `pipeline.py` — Automated CLI pipeline that drives `generator.html` in headless Chrome/Edge and encodes MP4 videos via FFmpeg (`imageio-ffmpeg`).
- `requirements.txt` — Python dependencies (`imageio-ffmpeg`, `pillow`, `websockets`).

## Prerequisites (Windows)

- Python 3.10+
- Google Chrome or Microsoft Edge (used headlessly to render `generator.html` and run `html2canvas`)
- Active internet connection when running `generator.html` (for HighlightJS, html2canvas, and Fira Code CDN assets)

Install dependencies if needed:

```powershell
pip install -r requirements.txt
```

## Standalone HTML Mode (GitHub Pages / Open Anywhere — No Python Needed)

Just open [`index.html`](index.html) directly in Chrome or Edge (or host this repo on **GitHub Pages**):

1. Paste or upload your `.py` / `.txt` code (with `{{NUM}}`).
2. Set your starting digit (default `1`), variations (default `5`), and duration (default `9` seconds).
3. Click **Generate 5 Videos** — it renders 4K transparent PNGs and 9:16 H.264 MP4s directly in your browser, with **Download All Videos (ZIP)** and individual MP4/PNG buttons.

## Local Python CLI Mode (Optional)

Open PowerShell in this folder and run:

```powershell
python pipeline.py
```

You will be prompted for:
1. **Python code text** (with `{{NUM}}`; type `END` on a new line when done, or press `Enter` immediately to use the default snippet).
2. **Starting digit** (defaults to `1`).
3. **Number of sequential variations** (defaults to `5`).

## Non-Interactive CLI Mode

```powershell
python pipeline.py --code "A = {{NUM}}`nB = 98`nprint(A-B)" --start 1 --count 5
```

Or from a `.py` template file:

```powershell
python pipeline.py --file snippet.py --start 10 --count 5
```

## Output Naming & Location

All files are saved automatically into `./output` (created if missing) using a Windows-safe timestamp (`YYYY-MM-DD_HH-MM-SS`) plus the digit:

- `output/2026-11-27_22-07-00_1.png` (3840x2160 RGBA transparent PNG)
- `output/2026-11-27_22-07-00_1.mp4` (2160x3840 9:16 H.264 `yuv420p` MP4 with AAC stereo audio and `"What is the output ?"`)
