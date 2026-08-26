import onnxruntime as ort
from typing import List, Tuple


def get_available_providers() -> List[str]:
    """Returns available execution providers in ONNX Runtime."""
    return ort.get_available_providers()


def configure_providers(prefer_gpu: bool = True) -> Tuple[List[str], str]:
    """
    Selects optimal execution provider chain.
    Prioritizes DirectML (DirectX 12 / RTX 5090 / 5070) > CUDA > CPU.
    """
    available = get_available_providers()
    chosen_providers = []
    device_name = "CPU"

    if prefer_gpu:
        if "DmlExecutionProvider" in available:
            chosen_providers.append("DmlExecutionProvider")
            device_name = "GPU (DirectML - RTX 50-Series / DirectX 12)"
        elif "CUDAExecutionProvider" in available:
            chosen_providers.append("CUDAExecutionProvider")
            device_name = "GPU (NVIDIA CUDA)"

    chosen_providers.append("CPUExecutionProvider")
    if device_name == "CPU":
        device_name = "CPU (Fallback)"

    return chosen_providers, device_name


def get_gpu_info() -> dict:
    """Attempts to retrieve GPU model and memory details."""
    available = get_available_providers()
    info = {
        "has_gpu": ("DmlExecutionProvider" in available or "CUDAExecutionProvider" in available),
        "active_provider": "DmlExecutionProvider" if "DmlExecutionProvider" in available else (
            "CUDAExecutionProvider" if "CUDAExecutionProvider" in available else "CPUExecutionProvider"
        ),
        "available_providers": available,
        "device_description": "Hardware Accelerated (NVIDIA RTX 50-Series Compatible)" if (
            "DmlExecutionProvider" in available or "CUDAExecutionProvider" in available
        ) else "CPU Standard"
    }
    return info
