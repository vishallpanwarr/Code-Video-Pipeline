import argparse
import asyncio
import base64
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
import websockets


DEFAULT_CODE = "A = {{NUM}}\nB = 98\nprint(A-B)"
DEFAULT_COUNT = 5
DEFAULT_DURATION = 9.0
DEFAULT_QUESTION = "What is the output ?"
VIDEO_WIDTH = 2160
VIDEO_HEIGHT = 3840
BG_COLOR = (11, 15, 25, 255)  # #0b0f19 matching generator.html


def find_browser_executable() -> str:
    """Locate Chrome or Edge on Windows for headless html2canvas rendering."""
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    for name in ("chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError(
        "Could not find Google Chrome or Microsoft Edge. "
        "Please install Chrome or Edge to render generator.html."
    )


def find_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp sans-serif bold font on Windows for the video header."""
    font_candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
    ]
    for path in font_candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def prompt_user_inputs() -> tuple[str, int, int]:
    """Interactively prompt the user for code text, starting digit, and count."""
    print("=== CodingVishal.py 4K Image & Video Pipeline ===\n")
    print("Enter your Python code (use {{NUM}} where the digit should go).")
    print("Type END on a new line when finished, or press Enter on the first line for the default snippet:")
    print("  Default:")
    for line in DEFAULT_CODE.splitlines():
        print(f"    {line}")
    print()

    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if not lines and line.strip() == "":
            code_text = DEFAULT_CODE
            break
        if line.strip() == "END":
            code_text = "\n".join(lines) if lines else DEFAULT_CODE
            break
        lines.append(line)
    else:
        code_text = DEFAULT_CODE

    if "{{NUM}}" not in code_text:
        print("Warning: '{{NUM}}' was not found in your code; all variations will look identical.")

    raw_start = input("\nStarting digit [default: 1]: ").strip()
    start_digit = int(raw_start) if raw_start else 1

    raw_count = input(f"Number of sequential variations [default: {DEFAULT_COUNT}]: ").strip()
    count = int(raw_count) if raw_count else DEFAULT_COUNT
    if count < 1:
        raise ValueError("Variation count must be at least 1.")

    return code_text, start_digit, count


class CDPClient:
    """Minimal Chrome DevTools Protocol client over WebSocket."""

    def __init__(self, ws_url: str) -> None:
        self._ws_url = ws_url
        self._ws = None
        self._msg_id = 0

    async def __aenter__(self) -> "CDPClient":
        self._ws = await websockets.connect(self._ws_url, max_size=64 * 1024 * 1024)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._ws is not None:
            await self._ws.close()

    async def call(self, method: str, params: dict | None = None) -> dict:
        self._msg_id += 1
        req_id = self._msg_id
        payload = {"id": req_id, "method": method, "params": params or {}}
        await self._ws.send(json.dumps(payload))
        while True:
            raw = await self._ws.recv()
            data = json.loads(raw)
            if data.get("id") == req_id:
                if "error" in data:
                    raise RuntimeError(f"CDP error in {method}: {data['error']}")
                return data.get("result", {})

    async def eval_js(self, expression: str):
        res = await self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS error: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")


async def render_pngs_with_generator(
    html_path: Path,
    code_text: str,
    start_digit: int,
    count: int,
    output_dir: Path,
    timestamp: str,
) -> list[tuple[int, Path]]:
    """Open generator.html in headless Chrome/Edge and export 4K transparent PNGs."""
    browser_exe = find_browser_executable()
    user_data_dir = tempfile.mkdtemp(prefix="codingvishal_cdp_")
    proc = subprocess.Popen(
        [
            browser_exe,
            "--headless=new",
            "--remote-debugging-port=0",
            f"--user-data-dir={user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu-sandbox",
            "--window-size=1280,1000",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )

    ws_url = None
    try:
        # Read DevToolsActivePort file created by Chrome/Edge in user_data_dir
        port_file = Path(user_data_dir) / "DevToolsActivePort"
        deadline = time.time() + 15.0
        while time.time() < deadline:
            if port_file.exists():
                content = port_file.read_text(encoding="utf-8").splitlines()
                if content and content[0].isdigit():
                    port = int(content[0])
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3) as resp:
                        targets = json.loads(resp.read().decode("utf-8"))
                    for target in targets:
                        if target.get("type") == "page" and "webSocketDebuggerUrl" in target:
                            ws_url = target["webSocketDebuggerUrl"]
                            break
                    if ws_url:
                        break
            await asyncio.sleep(0.2)

        if not ws_url:
            raise RuntimeError("Timed out waiting for headless browser DevTools WebSocket.")

        saved_pngs: list[tuple[int, Path]] = []
        async with CDPClient(ws_url) as cdp:
            await cdp.call("Page.enable")
            await cdp.call("Runtime.enable")
            await cdp.call("Page.navigate", {"url": html_path.resolve().as_uri()})

            # Wait for document ready + fonts + external scripts (if online)
            await cdp.eval_js(
                """
                new Promise((resolve) => {
                  const check = async () => {
                    if (document.readyState === 'complete') {
                      if (document.fonts && document.fonts.ready) {
                        try { await document.fonts.ready; } catch (_) {}
                      }
                      resolve(true);
                    } else {
                      setTimeout(check, 50);
                    }
                  };
                  check();
                })
                """
            )

            has_html2canvas = await cdp.eval_js("typeof html2canvas === 'function'")
            if not has_html2canvas:
                raise RuntimeError(
                    "html2canvas failed to load in generator.html. "
                    "Ensure an active internet connection is available for CDN scripts."
                )

            code_json = json.dumps(code_text)
            for i in range(count):
                digit = start_digit + i
                data_url = await cdp.eval_js(
                    f"""
                    (async () => {{
                      const codeInput = document.getElementById('codeInput');
                      const startNum = document.getElementById('startNum');
                      const captureArea = document.getElementById('captureArea');
                      codeInput.value = {code_json};
                      startNum.value = {digit};
                      updatePreview({digit});
                      await new Promise(r => setTimeout(r, 120));
                      const canvas = await html2canvas(captureArea, {{
                        scale: 4,
                        backgroundColor: null,
                        useCORS: true,
                        logging: false
                      }});
                      return canvas.toDataURL('image/png', 1.0);
                    }})()
                    """
                )
                header, b64_data = data_url.split(",", 1)
                if not header.startswith("data:image/png;base64"):
                    raise RuntimeError(f"Unexpected canvas output format: {header}")

                png_path = output_dir / f"{timestamp}_{digit}.png"
                png_path.write_bytes(base64.b64decode(b64_data))
                print(f"[SAVED PNG] {png_path.resolve()}")
                saved_pngs.append((digit, png_path))

        return saved_pngs
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(user_data_dir, ignore_errors=True)


def compact_code_card(code_img: Image.Image) -> Image.Image:
    """Trim excess empty space inside the 4K code card while preserving rounded corners and header."""
    bbox = code_img.getbbox()
    if not bbox:
        return code_img
    card = code_img.crop(bbox)
    w, h = card.size

    # Find where actual syntax-highlighted code pixels end inside the card body
    # Card body background is #0f1319 (15, 19, 25); header bar ends around y=360.
    px = card.load()
    max_x = 0
    max_y = 0
    body_top = min(400, h // 3)
    body_bottom = max(body_top + 1, h - 180)
    body_right = max(200, w - 180)

    # Sample every 4px for speed
    for y in range(body_top, body_bottom, 4):
        for x in range(180, body_right, 4):
            r, g, b, a = px[x, y]
            if a > 200 and (abs(r - 15) > 12 or abs(g - 19) > 12 or abs(b - 25) > 12):
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y

    # Keep enough width for the macOS dots + CodingVishal.py tab + '+' button (~1750px)
    keep_left = min(w - 200, max(1750, max_x + 260))
    keep_top = min(h - 200, max(950, max_y + 220))
    edge_r = 180
    edge_b = 180

    new_w = keep_left + edge_r if keep_left + edge_r < w else w
    new_h = keep_top + edge_b if keep_top + edge_b < h else h
    if new_w == w and new_h == h:
        return card

    # Stitch 4 corner-preserving regions so rounded borders & shadows stay intact
    compacted = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
    compacted.paste(card.crop((0, 0, keep_left, keep_top)), (0, 0))
    if new_w < w:
        compacted.paste(card.crop((w - edge_r, 0, w, keep_top)), (keep_left, 0))
    if new_h < h:
        compacted.paste(card.crop((0, h - edge_b, keep_left, h)), (0, keep_top))
    if new_w < w and new_h < h:
        compacted.paste(card.crop((w - edge_r, h - edge_b, w, h)), (keep_left, keep_top))
    return compacted


def build_video_frame(
    png_path: Path,
    frame_path: Path,
    question_text: str,
) -> None:
    """Composite the 4K transparent code PNG onto a 9:16 (2160x3840) dark frame with prominent text."""
    canvas = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    with Image.open(png_path).convert("RGBA") as raw_img:
        code_img = compact_code_card(raw_img)
        target_w = int(VIDEO_WIDTH * 0.95)
        target_h = int(round(target_w * (code_img.height / code_img.width)))
        resized = code_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

        font = find_bold_font(size=160)
        bbox = draw.textbbox((0, 0), question_text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        underline_gap = 56
        underline_h = 12
        card_gap = 140
        total_group_h = text_h + underline_gap + underline_h + card_gap + target_h

        text_x = (VIDEO_WIDTH - text_w) // 2
        text_y = max(220, (VIDEO_HEIGHT - total_group_h) // 2 - 40)

        # Soft shadow + crisp white single-line header
        draw.text((text_x + 4, text_y + 6), question_text, font=font, fill=(0, 0, 0, 160))
        draw.text((text_x, text_y), question_text, font=font, fill=(248, 250, 252, 255))

        # Accent underline with clearance for descenders
        underline_w = min(text_w, 820)
        underline_x0 = (VIDEO_WIDTH - underline_w) // 2
        underline_y = text_y + text_h + underline_gap
        draw.rounded_rectangle(
            [underline_x0, underline_y, underline_x0 + underline_w, underline_y + underline_h],
            radius=7,
            fill=(37, 99, 235, 255),
        )

        paste_x = (VIDEO_WIDTH - target_w) // 2
        paste_y = underline_y + underline_h + card_gap
        canvas.alpha_composite(resized, dest=(paste_x, paste_y))

    canvas.convert("RGB").save(frame_path, format="PNG")


def encode_mp4(
    frame_path: Path,
    mp4_path: Path,
    duration: float,
) -> None:
    """Encode a 4K H.264 MP4 with a clean silent AAC stereo audio stream."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loop", "1",
        "-i", str(frame_path),
        "-f", "lavfi",
        "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "18",
        "-r", "30",
        "-t", str(duration),
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        str(mp4_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed for {mp4_path.name}:\n{result.stderr}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate 4K transparent code PNGs from generator.html and convert them to 4K MP4 videos."
    )
    parser.add_argument("--code", type=str, help="Python code template containing {{NUM}}.")
    parser.add_argument("--file", type=Path, help="Path to a .py template file containing {{NUM}}.")
    parser.add_argument("--start", type=int, help="Starting digit (default: interactive prompt or 1).")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="Number of sequential variations (default: 5).")
    parser.add_argument("--duration", type=float, default=DEFAULT_DURATION, help="Video duration in seconds (default: 9.0).")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Output directory (default: ./output).")
    parser.add_argument("--text", type=str, default=DEFAULT_QUESTION, help='Overlay text (default: "What is the output ?").')
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent
    html_path = script_dir / "generator.html"
    if not html_path.exists():
        raise FileNotFoundError(f"Base generator not found at: {html_path}")

    if args.file is not None:
        code_text = args.file.read_text(encoding="utf-8")
        start_digit = args.start if args.start is not None else 1
        count = args.count
    elif args.code is not None:
        code_text = args.code
        start_digit = args.start if args.start is not None else 1
        count = args.count
    else:
        code_text, start_digit, count = prompt_user_inputs()

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    print(f"\nOutput folder: {output_dir.resolve()}")
    print(f"Generating {count} variation(s) starting at {start_digit}...\n")

    saved_pngs = asyncio.run(
        render_pngs_with_generator(
            html_path=html_path,
            code_text=code_text,
            start_digit=start_digit,
            count=count,
            output_dir=output_dir,
            timestamp=timestamp,
        )
    )

    with tempfile.TemporaryDirectory(prefix="codingvishal_frames_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        for digit, png_path in saved_pngs:
            frame_path = tmp_path / f"frame_{digit}.png"
            mp4_path = output_dir / f"{timestamp}_{digit}.mp4"
            build_video_frame(png_path=png_path, frame_path=frame_path, question_text=args.text)
            encode_mp4(frame_path=frame_path, mp4_path=mp4_path, duration=args.duration)
            print(f"[SAVED MP4] {mp4_path.resolve()}")

    print("\nDone! All 4K PNGs and MP4 videos have been created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
