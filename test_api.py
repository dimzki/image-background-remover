import io
import time
import base64
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from main import app


def create_test_image_bytes() -> bytes:
    img = Image.new("RGB", (320, 320), color=(220, 20, 60)) # Crimson
    draw = ImageDraw.Draw(img)
    draw.ellipse([80, 80, 240, 240], fill=(255, 255, 0), outline=(0, 0, 0), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_api_suite():
    client = TestClient(app)

    print("\n[API TEST 1] Testing /health and /api/status...")
    r_health = client.get("/health")
    print(f"  Health Check Status: {r_health.status_code}, Response: {r_health.json()}")
    assert r_health.status_code == 200

    r_status = client.get("/api/status")
    print(f"  Status Code: {r_status.status_code}")
    status_data = r_status.json()
    print(f"  Active GPU Provider: {status_data['gpu_info']['active_provider']}")
    print(f"  Active Models: {[m['id'] for m in status_data['models']]}")
    assert r_status.status_code == 200

    print("\n[API TEST 2] Testing POST /api/remove-bg (Multipart Binary Output)...")
    img_bytes = create_test_image_bytes()
    files = {"file": ("test_crimson.png", img_bytes, "image/png")}
    data = {"model": "rmbg-1.4", "refine_edges": "true"}

    start = time.perf_counter()
    r_remove = client.post("/api/remove-bg", files=files, data=data)
    elapsed_ms = (time.perf_counter() - start) * 1000

    print(f"  Status: {r_remove.status_code}")
    print(f"  Content-Type: {r_remove.headers.get('content-type')}")
    print(f"  X-Process-Time-Ms: {r_remove.headers.get('X-Process-Time-Ms')} ms")
    print(f"  Total Roundtrip: {elapsed_ms:.1f} ms")
    assert r_remove.status_code == 200
    assert r_remove.headers.get("content-type") == "image/png"

    # Verify returned bytes form a valid RGBA image
    out_img = Image.open(io.BytesIO(r_remove.content))
    print(f"  Output Image Mode: {out_img.mode}, Size: {out_img.size}")
    assert out_img.mode == "RGBA"

    print("\n[API TEST 3] Testing POST /api/remove-bg-json (Base64 JSON)...")
    b64_str = f"data:image/png;base64,{base64.b64encode(img_bytes).decode('utf-8')}"
    json_payload = {
        "image_base64": b64_str,
        "model": "rmbg-1.4",
        "refine_edges": True
    }
    r_json = client.post("/api/remove-bg-json", json=json_payload)
    print(f"  Status: {r_json.status_code}")
    json_data = r_json.json()
    print(f"  Success: {json_data['success']}")
    print(f"  Latency: {json_data['latency_ms']} ms")
    print(f"  Model: {json_data['model_used']}")
    assert r_json.status_code == 200
    assert json_data["success"] is True
    assert json_data["image_base64"].startswith("data:image/png;base64,")

    print("\n[API TEST 4] Testing POST /api/remove-bg-batch (Multi-File Batch)...")
    batch_files = [
        ("files", ("img1.png", img_bytes, "image/png")),
        ("files", ("img2.png", img_bytes, "image/png")),
    ]
    r_batch = client.post("/api/remove-bg-batch", files=batch_files, data={"model": "rmbg-1.4"})
    print(f"  Status: {r_batch.status_code}")
    batch_data = r_batch.json()
    print(f"  Batch Processed: {batch_data['successful']} / {batch_data['total_images']}")
    assert r_batch.status_code == 200
    assert batch_data["successful"] == 2

    print("\n========================================================")
    print("  ALL API ENDPOINTS PASSED VERIFICATION!")
    print("========================================================\n")


if __name__ == "__main__":
    test_api_suite()
