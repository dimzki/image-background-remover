import sys
import time
import socket
import threading
import argparse
import webbrowser
from pathlib import Path
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import CONFIG, WEB_DIR
from app.api.routes_bg import router as bg_router
from app.api.routes_system import router as system_router
from app.engine.model_manager import model_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm up default model in background thread
    default_model = CONFIG["ai"]["default_model"]
    print(f"[App] Starting AI Background Remover v{__version__}...")
    print(f"[App] Hardware Acceleration: {model_manager.device_name}")
    print(f"[App] Default Model: {default_model}")

    def warmup():
        try:
            if not model_manager.is_model_downloaded(default_model):
                print(f"[App] Downloading {default_model} on first run...")
                model_manager.download_model(default_model)
            model_manager.get_session(default_model)
            print(f"[App] Engine ready.")
        except Exception as e:
            print(f"[App] Warning during model initialization: {e}")

    threading.Thread(target=warmup, daemon=True).start()
    yield


app = FastAPI(
    title="AI Background Remover Pro & Server",
    description="GPU-Accelerated Background Removal REST API & Desktop Studio",
    version=__version__,
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=CONFIG["server"].get("cors_origins", ["*"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(bg_router)
app.include_router(system_router)

# Mount Static Files
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(WEB_DIR / "index.html")


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0


def run_server(host: str, port: int):
    uvicorn_config = uvicorn.Config(
        app=app,
        host=host,
        port=port,
        log_level="info",
        access_log=False
    )
    server = uvicorn.Server(uvicorn_config)
    server.run()


def wait_for_server(url: str, timeout: float = 10.0):
    import requests
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{url}/health", timeout=1.0)
            if r.status_code == 200:
                return True
        except Exception:
            time.sleep(0.2)
    return False


class DesktopApi:
    """Native Python bridge exposed to JavaScript in pywebview."""
    def save_image_dialog(self, image_base64: str, default_filename: str = "removed_image.png") -> dict:
        import webview
        import base64
        window = webview.windows[0] if webview.windows else None
        if not window:
            return {"success": False, "error": "No active window"}

        res = window.create_file_dialog(
            webview.SAVE_DIALOG,
            directory=str(Path.home() / "Downloads"),
            save_filename=default_filename,
            file_types=('PNG Images (*.png)', 'All files (*.*)')
        )

        if not res:
            return {"success": False, "cancelled": True}

        save_path = res if isinstance(res, str) else res[0]
        if not save_path.lower().endswith(".png"):
            save_path += ".png"

        try:
            b64_clean = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
            img_bytes = base64.b64decode(b64_clean)
            with open(save_path, "wb") as f:
                f.write(img_bytes)
            print(f"[DesktopApp] Saved image to: {save_path}")
            return {"success": True, "path": str(save_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def save_zip_dialog(self, zip_base64: str, default_filename: str = "removed_backgrounds_batch.zip") -> dict:
        import webview
        import base64
        window = webview.windows[0] if webview.windows else None
        if not window:
            return {"success": False, "error": "No active window"}

        res = window.create_file_dialog(
            webview.SAVE_DIALOG,
            directory=str(Path.home() / "Downloads"),
            save_filename=default_filename,
            file_types=('ZIP Archives (*.zip)', 'All files (*.*)')
        )

        if not res:
            return {"success": False, "cancelled": True}

        save_path = res if isinstance(res, str) else res[0]
        if not save_path.lower().endswith(".zip"):
            save_path += ".zip"

        try:
            b64_clean = zip_base64.split(",", 1)[1] if "," in zip_base64 else zip_base64
            zip_bytes = base64.b64decode(b64_clean)
            with open(save_path, "wb") as f:
                f.write(zip_bytes)
            print(f"[DesktopApp] Saved ZIP batch to: {save_path}")
            return {"success": True, "path": str(save_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}


def main():
    parser = argparse.ArgumentParser(description="AI Background Remover Desktop App & Server")
    parser.add_argument("--host", default=CONFIG["server"]["host"], help="Server host IP (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=CONFIG["server"]["port"], help="Server port (default: 8000)")
    parser.add_argument("--headless", action="store_true", help="Run strictly as headless server (no GUI window)")
    parser.add_argument("--browser", action="store_true", help="Open in default browser instead of native desktop window")
    args = parser.parse_args()

    host = args.host
    port = args.port
    server_url = f"http://127.0.0.1:{port}"

    # Start FastAPI server in background thread
    server_thread = threading.Thread(target=run_server, args=(host, port), daemon=True)
    server_thread.start()

    print(f"\n========================================================")
    print(f"  AI Background Remover Server v{__version__} Running!")
    print(f"  Local Studio UI:   {server_url}")
    print(f"  Network API URL:   http://<server-ip>:{port}/api/remove-bg")
    print(f"  Swagger Docs:      {server_url}/docs")
    print(f"========================================================\n")

    # Wait for server to start
    server_ready = wait_for_server(server_url)

    if args.headless:
        print("[App] Running in Headless Server mode. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[App] Server stopped.")
            sys.exit(0)

    # Launch Desktop GUI Window (Flow 1)
    if not args.browser:
        try:
            import webview
            window_cfg = CONFIG.get("ui", {})
            title = window_cfg.get("window_title", "AI Background Remover Studio & Server")
            width = window_cfg.get("window_width", 1380)
            height = window_cfg.get("window_height", 920)

            print("[App] Opening Native Desktop Studio window...")
            desktop_api = DesktopApi()
            webview.create_window(
                title=title,
                url=server_url,
                width=width,
                height=height,
                min_size=(900, 600),
                background_color='#090d16',
                js_api=desktop_api
            )
            # Edge Chromium backend on Windows
            webview.start(gui='edgechromium')
            print("[App] Desktop window closed.")
            sys.exit(0)
        except Exception as e:
            print(f"[App] Native window unavailable ({e}), opening in default browser...")

    # Fallback to default browser
    webbrowser.open(server_url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[App] Server stopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()
