import io
import sys
import time
import base64
from PIL import Image, ImageDraw
import numpy as np

from app.config import CONFIG, MODELS_DIR
from app.engine.providers import configure_providers, get_gpu_info
from app.engine.model_manager import model_manager
from app.engine.processor import processor


def create_test_image() -> Image.Image:
    """Creates a synthetic test image with a subject and contrasting background."""
    img = Image.new("RGB", (640, 640), color=(30, 144, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse([160, 120, 480, 440], fill=(255, 100, 50), outline=(255, 255, 255), width=4)
    draw.rectangle([240, 360, 400, 560], fill=(50, 205, 50), outline=(255, 255, 255), width=4)
    return img


def test_system():
    print("\n[TEST 1] Checking Hardware Providers & GPU Detection...", flush=True)
    providers, dev_name = configure_providers(True)
    gpu_info = get_gpu_info()
    print(f"  Available Providers: {providers}", flush=True)
    print(f"  Active Device: {dev_name}", flush=True)
    assert len(providers) > 0, "No execution providers found."
    print("  -> Passed!", flush=True)

    print("\n[TEST 2] Testing Model Manager & Self-Contained Cache...", flush=True)
    model_key = "birefnet-lite"
    print(f"  Default model: {model_key}", flush=True)
    print(f"  Models directory: {MODELS_DIR}", flush=True)
    
    model_path = model_manager.get_model_path(model_key)
    print(f"  Target path: {model_path}", flush=True)
    assert model_path.exists(), "Model file was not found."
    print(f"  Model cached: {model_path.stat().st_size / (1024*1024):.1f} MB", flush=True)
    print("  -> Passed!", flush=True)

    print("\n[TEST 3] Testing ONNX Session Initialization & Inference...", flush=True)
    session = model_manager.get_session(model_key)
    print(f"  Session loaded: {session.get_inputs()[0].name} -> {session.get_outputs()[0].name}", flush=True)

    test_img = create_test_image()
    print("  Running GPU background removal...", flush=True)
    res = processor.remove_background(test_img, model_key=model_key, refine_edges=True)

    print(f"  Result Latency: {res['latency_ms']} ms", flush=True)
    print(f"  Result Dimensions: {res['width']}x{res['height']}", flush=True)
    print(f"  Result Device: {res['device']}", flush=True)
    print(f"  Result Model: {res['model']}", flush=True)
    
    assert res["image"].mode == "RGBA", "Output image is not RGBA"
    assert res["mask"].mode == "L", "Output mask is not Grayscale (L)"
    print("  -> Passed!", flush=True)

    print("\n[TEST 4] Testing RMBG-1.4 Fast Engine...", flush=True)
    model_14 = "rmbg-1.4"
    if not model_manager.is_model_downloaded(model_14):
        print(f"  Downloading {model_14}...", flush=True)
        model_manager.download_model(model_14)
    res_14 = processor.remove_background(test_img, model_key=model_14, refine_edges=True)
    print(f"  RMBG-1.4 Latency: {res_14['latency_ms']} ms", flush=True)
    print("  -> Passed!", flush=True)

    print("\n========================================================", flush=True)
    print("  ALL CORE ENGINE & GPU TESTS PASSED SUCCESSFULLY!", flush=True)
    print("========================================================\n", flush=True)


if __name__ == "__main__":
    test_system()
