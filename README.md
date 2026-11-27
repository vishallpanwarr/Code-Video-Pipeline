[README.md](https://github.com/user-attachments/files/35528007/README.md)
# CodingVishal.py — 9:16 Code Quiz Video Studio

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Format: 9:16 Vertical](https://img.shields.io/badge/Video-9%3A16%20Vertical%20MP4-2563eb)
![Resolution: 4K](https://img.shields.io/badge/Export-4K%20PNG%20%26%20MP4-10b981)
![Zero Backend](https://img.shields.io/badge/Mode-100%25%20Browser%20Standalone-f97316)

Turn any Python code snippet into **5 ready-to-post 9:16 vertical quiz videos** (Reels, Shorts, TikTok) and **4K transparent code PNGs** in seconds — directly from your browser or via Python CLI.

---

## Why Use This?

- **1 Input → 5 Variations**: Write your Python code once with `{{NUM}}` and automatically generate 5 sequential variations (`1..5`, `10..14`, etc.).
- **100% Browser Standalone (`index.html`)**: Open `index.html` anywhere or host it on **GitHub Pages** — no backend or installation required.
- **Crisp 9:16 Vertical MP4s**: Outputs `2160×3840` (4K Vertical) or `1080×1920` H.264 MP4 videos (`9+` seconds long) with `"What is the output ?"` and a clean stereo AAC audio stream.
- **4K Transparent Code Cards**: Preserves your `CodingVishal.py` macOS window styling, Python icon, HighlightJS syntax colors, and `3840×2160` transparent PNG export.
- **One-Click ZIP Download**: Preview every video inline and download all 5 MP4s together as a `.zip` or individually.

---

## Quick Start (Browser / GitHub Pages)

1. **Open Locally**: Double-click [`index.html`](index.html) in Chrome or Edge.
   *Or host this repo on **GitHub Pages** (`Settings → Pages → Deploy from branch: main`) to use it from any device.*
2. **Upload or Paste Code**: Drag & drop a `.py` / `.txt` file or edit the snippet using `{{NUM}}`:
   ```python
   A = {{NUM}}
   B = 98
   print(A-B)
   ```
3. **Customize & Generate**:
   - **Starting Digit**: `1` (generates `1, 2, 3, 4, 5`)
   - **Variations**: `5`
   - **Video Length**: `9` seconds
   - **Video Quality**: `4K Vertical (2160×3840)` or `Full HD Vertical (1080×1920)`
4. **Download**: Click **Generate 5 Videos**, preview them, and hit **Download All Videos (ZIP)**.

---

## Local Python CLI & Server (Optional)

If you prefer running locally with Python + FFmpeg (`imageio-ffmpeg`):

```powershell
pip install -r requirements.txt
```

### Interactive CLI
```powershell
python pipeline.py
```
Prompts you for your code (with `{{NUM}}`), starting digit, and variation count, then saves all PNGs and MP4s to `./output`.

### Non-Interactive CLI
```powershell
python pipeline.py --code "A = {{NUM}}`nB = 98`nprint(A-B)" --start 1 --count 5 --duration 9
```

Or from a file:
```powershell
python pipeline.py --file snippet.py --start 10 --count 5
```

### Local Web Server (Windows)
Double-click [`start_studio.bat`](start_studio.bat) or run:
```powershell
python server.py
```

---

## Project Structure

| File | Purpose |
| :--- | :--- |
| [`index.html`](index.html) | Standalone HTML/CSS/JS studio (works offline via `file://` or on GitHub Pages) |
| [`generator.html`](generator.html) | Base 4K transparent code card generator (`CodingVishal.py`) |
| [`pipeline.py`](pipeline.py) | Python CLI automation (headless Chrome/Edge + Pillow + FFmpeg) |
| [`server.py`](server.py) | Optional local `aiohttp` backend server |
| [`start_studio.bat`](start_studio.bat) | Windows one-click launcher for `server.py` |
| [`requirements.txt`](requirements.txt) | Python dependencies |
| [`LICENSE`](LICENSE) | MIT License |

---

## Output File Naming

All generated files use a Windows-safe timestamp (`YYYY-MM-DD_HH-MM-SS`) plus the variation digit so runs never overwrite each other:

- `2026-11-28_00-14-19_1.png` — `3840×2160` RGBA transparent PNG
- `2026-11-28_00-14-19_1.mp4` — `2160×3840` (9:16) H.264 MP4 with AAC stereo audio

---

## License

Released under the [MIT License](LICENSE).
