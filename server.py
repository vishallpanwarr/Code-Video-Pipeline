import argparse
import io
import os
from pathlib import Path
import sys
import webbrowser
import zipfile
from datetime import datetime

from aiohttp import web

from pipeline import (
    DEFAULT_CODE,
    DEFAULT_COUNT,
    DEFAULT_DURATION,
    DEFAULT_QUESTION,
    build_video_frame,
    encode_mp4,
    render_pngs_with_generator,
)
import tempfile


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
HTML_GENERATOR_PATH = BASE_DIR / "generator.html"
UI_HTML_PATH = BASE_DIR / "index.html"


async def handle_index(_request: web.Request) -> web.Response:
    if not UI_HTML_PATH.exists():
        return web.Response(status=404, text="index.html not found")
    return web.Response(
        text=UI_HTML_PATH.read_text(encoding="utf-8"),
        content_type="text/html",
    )


async def handle_generate(request: web.Request) -> web.Response:
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON body"}, status=400)

    code_text = str(data.get("code") or DEFAULT_CODE)
    start_digit = int(data.get("start", 1))
    count = int(data.get("count", DEFAULT_COUNT))
    duration = float(data.get("duration", DEFAULT_DURATION))
    question_text = str(data.get("text") or DEFAULT_QUESTION)

    if count < 1 or count > 20:
        return web.json_response({"error": "Count must be between 1 and 20."}, status=400)
    if duration < 1 or duration > 60:
        return web.json_response({"error": "Duration must be between 1 and 60 seconds."}, status=400)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    try:
        saved_pngs = await render_pngs_with_generator(
            html_path=HTML_GENERATOR_PATH,
            code_text=code_text,
            start_digit=start_digit,
            count=count,
            output_dir=OUTPUT_DIR,
            timestamp=timestamp,
        )

        items = []
        import asyncio
        loop = asyncio.get_running_loop()

        with tempfile.TemporaryDirectory(prefix="codingvishal_web_") as tmp_dir:
            tmp_path = Path(tmp_dir)
            for digit, png_path in saved_pngs:
                frame_path = tmp_path / f"frame_{digit}.png"
                mp4_path = OUTPUT_DIR / f"{timestamp}_{digit}.mp4"

                def _make_video(p_png=png_path, p_frame=frame_path, p_mp4=mp4_path):
                    build_video_frame(png_path=p_png, frame_path=p_frame, question_text=question_text)
                    encode_mp4(frame_path=p_frame, mp4_path=p_mp4, duration=duration)

                await loop.run_in_executor(None, _make_video)
                print(f"[SAVED MP4] {mp4_path.resolve()}", flush=True)

                items.append(
                    {
                        "digit": digit,
                        "png_name": png_path.name,
                        "mp4_name": mp4_path.name,
                        "png_url": f"/api/file/{png_path.name}",
                        "mp4_url": f"/api/file/{mp4_path.name}",
                    }
                )

        return web.json_response(
            {
                "timestamp": timestamp,
                "output_dir": str(OUTPUT_DIR.resolve()),
                "items": items,
            }
        )
    except Exception as exc:
        return web.json_response({"error": str(exc)}, status=500)


async def handle_file(request: web.Request) -> web.StreamResponse:
    filename = request.match_info["filename"]
    # Prevent path traversal
    safe_name = Path(filename).name
    file_path = OUTPUT_DIR / safe_name
    if not file_path.exists() or not file_path.is_file():
        return web.Response(status=404, text="File not found")

    preview = request.query.get("preview") == "1"
    headers = {}
    if not preview:
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return web.FileResponse(path=file_path, headers=headers)


async def handle_download_zip(request: web.Request) -> web.Response:
    raw_files = request.query.get("files", "")
    filenames = [Path(name.strip()).name for name in raw_files.split(",") if name.strip()]
    if not filenames:
        return web.Response(status=400, text="No files specified")

    buf = io.BytesIO()
    added = 0
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_STORED) as zf:
        for name in filenames:
            file_path = OUTPUT_DIR / name
            if file_path.exists() and file_path.is_file():
                zf.write(file_path, arcname=name)
                added += 1

    if added == 0:
        return web.Response(status=404, text="No matching files found")

    buf.seek(0)
    zip_name = f"CodingVishal_videos_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip"
    return web.Response(
        body=buf.getvalue(),
        content_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
    )


def open_browser_when_ready(url: str) -> None:
    """Open the studio URL in the default Windows browser once the server is listening."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(url)
        else:
            webbrowser.open(url, new=2)
    except Exception:
        webbrowser.open(url, new=2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Local web server for CodingVishal.py 9:16 video generator.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the browser")
    args = parser.parse_args()

    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_post("/api/generate", handle_generate)
    app.router.add_get("/api/file/{filename}", handle_file)
    app.router.add_get("/api/download-zip", handle_download_zip)

    url = f"http://{args.host}:{args.port}"

    if not args.no_browser:
        import asyncio

        async def _on_startup(_app: web.Application) -> None:
            loop = asyncio.get_running_loop()
            loop.call_later(0.4, open_browser_when_ready, url)

        app.on_startup.append(_on_startup)

    print(f"CodingVishal.py Video Studio running at {url}", flush=True)
    web.run_app(app, host=args.host, port=args.port, print=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
