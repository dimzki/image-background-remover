# AI Background Remover Pro (Standalone Windows GPU App & Server)

A high-performance standalone application and REST API microservice for AI background removal on Windows with hardware acceleration (NVIDIA RTX 5090 / RTX 5070 via DirectML & CUDA).

---

## Quick Start (1-Click Launch)

You have multiple ways to start the app:

1. **Direct Native Executable**: Double-click `Background Remover.exe`
2. **Batch Script**: Double-click `start_app.bat`
3. **Command Line**:
   ```powershell
   python main.py
   ```
   - Run as headless server: `python main.py --headless`
   - Run on custom port: `python main.py --port 8080`

When launched, the server automatically starts on `http://0.0.0.0:8000` and opens the native Desktop Studio window.

---

## Dual Operational Flows

### Flow 1: Desktop Studio Window (Manual Use)
- **Drag & Drop** or **Paste from Clipboard** (`Ctrl + V`).
- **Before / After Comparison Slider**: Interactive split comparison with zoom and pan.
- **Background Replacement**: Switch between transparent checkerboard, solid white, dark, custom hex color, or custom image.
- **Batch Processing Tab**: Upload multiple images and download all cutouts as a `.zip` archive.
- **Live API Monitor Tab**: Real-time inspection feed of all incoming backend requests and telemetry.

### Flow 2: High-Performance REST API (for Backend Team)
- **Interactive Swagger Docs**: `http://localhost:8000/docs`
- **Liveness Probe**: `GET http://localhost:8000/health`
- **Remove BG (Multipart File Upload)**: `POST http://<server-ip>:8000/api/remove-bg`
- **Remove BG (Base64 JSON / URL)**: `POST http://<server-ip>:8000/api/remove-bg-json`
- **Batch Processing**: `POST http://<server-ip>:8000/api/remove-bg-batch`

---

## 100% Self-Contained Directory Structure

All AI model weights, configuration, logs, and caches reside strictly in the root application folder:

```
image-background-remover/
├── Background Remover.exe      # 1-Click Native Windows Desktop Executable
├── start_app.bat               # 1-Click Windows Batch Script
├── main.py                     # Main server and desktop application entrypoint
├── config.json                 # Server, GPU concurrency, and AI model settings
├── requirements.txt            # Python dependencies
├── models/                     # 100% local ONNX model weights cache (BiRefNet, RMBG)
├── logs/                       # Local application and API telemetry logs
├── docs/
│   ├── Backend_Integration_Guide.pdf  # Printable integration PDF guide for BE team
│   ├── Backend_Integration_Guide.md   # Markdown integration reference
│   └── generate_pdf_guide.py          # Script to regenerate the PDF guide
├── app/
│   ├── config.py               # Self-contained path resolver
│   ├── engine/                 # ONNX DirectML/CUDA GPU inference & Hermite edge refiner
│   ├── queue/                  # Async priority queue & GPU worker pool
│   ├── api/                    # FastAPI endpoints (/api/remove-bg, /api/status, etc.)
│   └── web/                    # Studio GUI (HTML5, Modern CSS, Vanilla JS)
```

---

## Backend Integration Guide (PDF)

A dedicated, comprehensive guide has been generated in:
`docs/Backend_Integration_Guide.pdf`

It contains complete API specifications, request/response formats, error codes, performance recommendations, and copy-paste code snippets for:
- **Node.js (Axios / Fetch)**
- **Python (Requests / aiohttp)**
- **cURL**
- **C# (.NET HttpClient)**
- **PHP**
