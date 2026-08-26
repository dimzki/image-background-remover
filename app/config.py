import os
import sys
import json
from pathlib import Path

# Resolve base directories strictly inside the application root
if getattr(sys, 'frozen', False):
    # PyInstaller standalone executable directory
    ROOT_DIR = Path(sys.executable).parent.resolve()
else:
    # Standard script directory (parent of app/)
    ROOT_DIR = Path(__file__).resolve().parent.parent

MODELS_DIR = ROOT_DIR / "models"
LOGS_DIR = ROOT_DIR / "logs"
WEB_DIR = ROOT_DIR / "app" / "web"
DOCS_DIR = ROOT_DIR / "docs"
CONFIG_FILE = ROOT_DIR / "config.json"

# Ensure all self-contained directories exist
MODELS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
DOCS_DIR.mkdir(parents=True, exist_ok=True)

# Enforce clean local caches: prevent global huggingface/torch clutter
os.environ["HF_HOME"] = str(MODELS_DIR / "_hf_cache")
os.environ["TORCH_HOME"] = str(MODELS_DIR / "_torch_cache")
os.environ["ONNXRUNTIME_CACHE_DIR"] = str(MODELS_DIR / "_onnx_cache")


def load_config() -> dict:
    default_cfg = {
        "server": {
            "host": "0.0.0.0",
            "port": 8000,
            "cors_origins": ["*"],
            "api_key_enabled": False,
            "api_key": ""
        },
        "ai": {
            "default_model": "isnet-anime",
            "supported_models": {
                "isnet-anime": {
                    "name": "IS-Net Anime (Specialized for Illustrations & Anime)",
                    "description": "Gold-standard model trained specifically for 2D illustrations, anime art, characters with props, and separating complex background graphics.",
                    "repo_id": "skytnt/anime-seg",
                    "filename": "isnet-anime.onnx",
                    "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-anime.onnx",
                    "input_size": [1024, 1024],
                    "mean": [0.485, 0.456, 0.406],
                    "std": [0.229, 0.224, 0.225],
                    "normalize": True
                },
                "birefnet-lite": {
                    "name": "BiRefNet-Lite (General Photos & High Quality)",
                    "description": "State-of-the-art BiRefNet architecture optimized for fast GPU photo inference.",
                    "repo_id": "onnx-community/BiRefNet_lite-ONNX",
                    "filename": "model.onnx",
                    "url": "https://huggingface.co/onnx-community/BiRefNet_lite-ONNX/resolve/main/onnx/model.onnx",
                    "input_size": [1024, 1024],
                    "mean": [0.485, 0.456, 0.406],
                    "std": [0.229, 0.224, 0.225],
                    "normalize": True
                },
                "rmbg-1.4": {
                    "name": "BRIA RMBG-1.4 (Ultra-Fast ~50ms)",
                    "description": "Standard fast background removal model matching Kreeatif app.",
                    "repo_id": "briaai/RMBG-1.4",
                    "filename": "model.onnx",
                    "url": "https://huggingface.co/briaai/RMBG-1.4/resolve/main/onnx/model.onnx",
                    "input_size": [1024, 1024],
                    "mean": [0.5, 0.5, 0.5],
                    "std": [1.0, 1.0, 1.0],
                    "normalize": True
                }
            },
            "hardware": {
                "prefer_gpu": True,
                "providers": ["DmlExecutionProvider", "CUDAExecutionProvider", "CPUExecutionProvider"],
                "gpu_concurrency": 4,
                "max_queue_size": 100
            },
            "post_processing": {
                "default_refine_edges": True,
                "hermite_smoothing": True,
                "defringe_low_threshold": 12,
                "solid_high_threshold": 238
            }
        },
        "ui": {
            "window_title": "AI Background Remover Studio & Server",
            "window_width": 1380,
            "window_height": 920,
            "open_browser_fallback": True
        }
    }

    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                for k, v in user_cfg.items():
                    if isinstance(v, dict) and k in default_cfg:
                        default_cfg[k].update(v)
                    else:
                        default_cfg[k] = v
        except Exception as e:
            print(f"[Config] Warning: Failed to parse {CONFIG_FILE}, using defaults. Error: {e}")

    return default_cfg


CONFIG = load_config()
