# AI Background Remover — Backend Integration Guide

> **Version:** 2.0  
> **Server Port:** `8000` (default, configurable in `config.json`)  
> **Hardware Acceleration:** DirectML & CUDA (NVIDIA RTX 5090 / RTX 5070)  
> **AI Architecture:** BRIA RMBG-2.0 (BiRefNet) & RMBG-1.4  

---

## 1. Overview

The **AI Background Remover** is a standalone, GPU-accelerated microservice and studio application. It provides two operational flows:
1. **Interactive Desktop Window**: Used on the server/desktop PC for manual drag-and-drop, clipboard screenshot pasting (`Ctrl+V`), before/after split slider inspection, and single-click downloads.
2. **High-Performance REST API**: Called remotely by your backend services, web applications, and worker queues to perform sub-100ms background cutouts.

---

## 2. Server Connection & Health Check

| Property | Value |
|---|---|
| **Base URL (Local)** | `http://localhost:8000` |
| **Base URL (Network)** | `http://<server-pc-ip>:8000` |
| **Interactive Docs (Swagger)** | `http://<server-pc-ip>:8000/docs` |
| **Liveness Health Check** | `GET /health` |
| **Telemetry & GPU Status** | `GET /api/status` |
| **Inspect Active & Queued Tasks** | `GET /api/queue` |
| **Cancel / Abort Specific Job** | `DELETE /api/queue/{job_id}` |
| **Clear All Pending Queued Jobs** | `POST /api/queue/clear` |

### Health Check Request
```http
GET /health HTTP/1.1
Host: <server-pc-ip>:8000
```
**Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "2.0.0"
}
```

---

## 3. API Endpoints

### Endpoint 1: `POST /api/remove-bg` (Multipart File Upload — Recommended)

Upload an image file directly. Returns raw PNG image bytes by default, or JSON with Base64.

#### Request Parameters (Form-Data)

### Supported AI Models
| Model Key | Default? | GPU Speed | Best For |
|---|---|---|---|
| **`birefnet-lite`** | **Yes** (Default) | **~100–150 ms** | State-of-the-art BiRefNet architecture. High accuracy on complex silhouettes. |
| **`rmbg-1.4`** | Optional | **~45–60 ms** | Ultra-fast production model (matches Kreeatif app). Ideal for bulk real-time processing. |
| `refine_edges` | boolean | No | `true` | Enables sub-pixel Hermite edge smoothing & noise defringing |
| `defringe_low` | integer | No | `12` | Noise suppression threshold (0-50) |
| `bg_color` | string | No | `null` | Optional hex color to fill background (e.g. `'#FFFFFF'`) |

#### Query Parameters
- `format`: Output format. Options: `png` (binary image stream, default), `base64` (JSON with Base64), `mask` (binary mask).

#### Response Headers (Binary Mode)
- `Content-Type`: `image/png`
- `X-Process-Time-Ms`: Inference latency in milliseconds (e.g. `84.2`)
- `X-Model-Used`: Model name (e.g. `rmbg-2.0`)
- `X-Image-Width`: Native image width
- `X-Image-Height`: Native image height
- `X-Device`: Hardware execution provider (e.g. `GPU (DirectML)`)

---

### Endpoint 2: `POST /api/remove-bg-json` (JSON Base64 / URL Payload)

For microservices communicating strictly via JSON payloads or image URLs.

#### Request Body Schema
```json
{
  "image_base64": "data:image/jpeg;base64,...",
  "image_url": "https://example.com/photo.jpg",
  "model": "rmbg-2.0",
  "refine_edges": true,
  "defringe_low": 12,
  "bg_color": null,
  "format": "base64"
}
```
*(Note: Provide either `image_base64` or `image_url`)*

#### Response Body Schema (200 OK)
```json
{
  "success": true,
  "image_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
  "mask_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
  "latency_ms": 82.5,
  "model_used": "rmbg-2.0",
  "width": 1920,
  "height": 1080,
  "device": "GPU (DirectML - RTX 50-Series)"
}
```

---

### Endpoint 3: `POST /api/remove-bg-batch` (Bulk Processing & ZIP Export)

Process multiple images concurrently on the GPU worker queue.

#### Request Parameters
- `files`: Array of binary image files (`multipart/form-data`)
- `model`: Optional model key
- `as_zip`: `true` to receive a `.zip` archive containing all processed PNGs; `false` to receive a JSON array.

---

## 4. Code Examples

### Node.js (Axios)
```javascript
const fs = require('fs');
const axios = require('axios');
const FormData = require('form-data');

async function removeBackground() {
  const form = new FormData();
  form.append('file', fs.createReadStream('input.jpg'));
  form.append('model', 'rmbg-2.0');
  form.append('refine_edges', 'true');

  const response = await axios.post('http://<server-pc-ip>:8000/api/remove-bg', form, {
    headers: form.getHeaders(),
    responseType: 'arraybuffer'
  });

  fs.writeFileSync('output_transparent.png', response.data);
  console.log(`Success! Latency: ${response.headers['x-process-time-ms']}ms`);
}

removeBackground();
```

### Python (Requests)
```python
import requests

def remove_bg(image_path: str, output_path: str = "output.png"):
    url = "http://<server-pc-ip>:8000/api/remove-bg"
    with open(image_path, "rb") as f:
        files = {"file": f}
        data = {"model": "rmbg-2.0", "refine_edges": True}
        response = requests.post(url, files=files, data=data)
        response.raise_for_status()

    with open(output_path, "wb") as out:
        out.write(response.content)

    print(f"Processed in {response.headers.get('X-Process-Time-Ms')} ms")

remove_bg("input.jpg")
```

### cURL
```bash
curl -X POST "http://<server-pc-ip>:8000/api/remove-bg" \
  -F "file=@input.jpg" \
  -F "model=rmbg-2.0" \
  -F "refine_edges=true" \
  -o "output_transparent.png"
```

### C# (.NET)
```csharp
using System;
using System.IO;
using System.Net.Http;
using System.Threading.Tasks;

class Program {
    static async Task Main() {
        using var client = new HttpClient();
        using var form = new MultipartFormDataContent();
        using var stream = File.OpenRead("input.jpg");
        
        form.Add(new StreamContent(stream), "file", "input.jpg");
        form.Add(new StringContent("rmbg-2.0"), "model");
        form.Add(new StringContent("true"), "refine_edges");

        var response = await client.PostAsync("http://<server-pc-ip>:8000/api/remove-bg", form);
        response.EnsureSuccessStatusCode();

        var bytes = await response.Content.ReadAsByteArrayAsync();
        await File.WriteAllBytesAsync("output_transparent.png", bytes);
    }
}
```

---

## 5. Performance & Concurrency Tuning

1. **RTX 5090 / 5070 GPU Throughput**:
   - The app runs a non-blocking asynchronous queue with configurable concurrency in `config.json` (`gpu_concurrency: 4`).
   - For an RTX 5090 (24GB/32GB VRAM), `gpu_concurrency` can be increased to `8` to handle high concurrent API workloads.
2. **Keep-Alive Connections**:
   - Backend microservices should reuse HTTP connection pools (`http.Agent` in Node.js, `requests.Session` in Python) to avoid TLS/TCP handshake overhead.
3. **Self-Contained Storage**:
   - All models and logs are strictly isolated within the application folder root.
