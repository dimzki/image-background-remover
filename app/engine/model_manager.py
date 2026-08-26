import os
import time
import requests
from pathlib import Path
from typing import Dict, Optional, Callable
import onnxruntime as ort
from app.config import MODELS_DIR, CONFIG
from app.engine.providers import configure_providers

class ModelManager:
    """
    Manages local self-contained ONNX models.
    Stores all model files strictly inside <root>/models/<model_id>/
    """
    def __init__(self):
        self.sessions: Dict[str, ort.InferenceSession] = {}
        self.download_progress: Dict[str, dict] = {}
        self.current_model_key: str = CONFIG["ai"]["default_model"]
        self.providers, self.device_name = configure_providers(CONFIG["ai"]["hardware"]["prefer_gpu"])

    def get_model_info(self, model_key: str) -> Optional[dict]:
        return CONFIG["ai"]["supported_models"].get(model_key)

    def get_model_path(self, model_key: str) -> Path:
        model_info = self.get_model_info(model_key)
        if not model_info:
            raise ValueError(f"Unknown model: {model_key}")
        model_dir = MODELS_DIR / model_key
        model_dir.mkdir(parents=True, exist_ok=True)
        return model_dir / model_info.get("filename", "model.onnx")

    def is_model_downloaded(self, model_key: str) -> bool:
        path = self.get_model_path(model_key)
        return path.exists() and path.stat().st_size > 10 * 1024 * 1024  # > 10MB check

    def download_model(self, model_key: str, progress_callback: Optional[Callable[[int, str], None]] = None) -> Path:
        model_info = self.get_model_info(model_key)
        if not model_info:
            raise ValueError(f"Unknown model: {model_key}")

        model_path = self.get_model_path(model_key)
        if self.is_model_downloaded(model_key):
            if progress_callback:
                progress_callback(100, "Model ready (cached locally)")
            return model_path

        url = model_info["url"]
        temp_path = model_path.with_suffix(".tmp")
        
        self.download_progress[model_key] = {"percent": 0, "status": "Starting download...", "bytes": 0}
        print(f"[ModelManager] Downloading {model_info['name']} to {model_path}...")

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BackgroundRemoverApp/2.0"
        }

        try:
            response = requests.get(url, stream=True, timeout=30, headers=headers)
            response.raise_for_status()
            total_size = int(response.headers.get("content-length", 0))

            downloaded = 0
            chunk_size = 1024 * 1024  # 1MB chunks
            last_report_time = time.time()

            with open(temp_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        percent = int((downloaded / total_size) * 100) if total_size > 0 else 0
                        status_str = f"Downloading {model_info['name']}: {downloaded / (1024*1024):.1f}MB"
                        if total_size > 0:
                            status_str += f" / {total_size / (1024*1024):.1f}MB ({percent}%)"

                        self.download_progress[model_key] = {
                            "percent": percent,
                            "status": status_str,
                            "bytes": downloaded,
                            "total": total_size
                        }

                        if progress_callback and (time.time() - last_report_time > 0.3 or percent == 100):
                            progress_callback(percent, status_str)
                            last_report_time = time.time()

            if temp_path.exists():
                if model_path.exists():
                    model_path.unlink()
                temp_path.rename(model_path)

            self.download_progress[model_key] = {"percent": 100, "status": "Ready", "bytes": downloaded}
            if progress_callback:
                progress_callback(100, f"{model_info['name']} downloaded successfully.")

            print(f"[ModelManager] Successfully downloaded {model_key} ({downloaded / (1024*1024):.1f} MB)")
            return model_path

        except Exception as e:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            self.download_progress[model_key] = {"percent": 0, "status": f"Error: {str(e)}", "bytes": 0}
            print(f"[ModelManager] Failed to download {model_key}: {e}")
            raise

    def get_session(self, model_key: Optional[str] = None) -> ort.InferenceSession:
        if not model_key:
            model_key = self.current_model_key

        if model_key in self.sessions:
            return self.sessions[model_key]

        model_path = self.get_model_path(model_key)
        if not self.is_model_downloaded(model_key):
            self.download_model(model_key)

        print(f"[ModelManager] Initializing ONNX session for '{model_key}' on {self.device_name} with providers {self.providers}...")
        
        sess_options = ort.SessionOptions()
        # Use ORT_ENABLE_BASIC to prevent aggressive DirectML node fusion that triggers Windows TDR timeouts (887A0005)
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        sess_options.enable_mem_pattern = True
        
        try:
            session = ort.InferenceSession(
                str(model_path),
                sess_options=sess_options,
                providers=self.providers
            )
        except Exception as e:
            print(f"[ModelManager] Warning: GPU DirectML initialization failed ({e}), falling back to CPU...")
            session = ort.InferenceSession(
                str(model_path),
                sess_options=sess_options,
                providers=["CPUExecutionProvider"]
            )

        self.sessions[model_key] = session
        self.current_model_key = model_key
        return session

    def list_all_models(self) -> list:
        models_data = []
        for key, info in CONFIG["ai"]["supported_models"].items():
            models_data.append({
                "id": key,
                "name": info["name"],
                "description": info["description"],
                "downloaded": self.is_model_downloaded(key),
                "is_default": (key == self.current_model_key),
                "progress": self.download_progress.get(key, None)
            })
        return models_data


# Singleton instance
model_manager = ModelManager()
