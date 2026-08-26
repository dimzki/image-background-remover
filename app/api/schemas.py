from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class RemoveBgJsonRequest(BaseModel):
    image_base64: Optional[str] = Field(None, description="Base64-encoded image string (with or without data URI prefix)")
    image_url: Optional[str] = Field(None, description="Publicly accessible image URL")
    model: Optional[str] = Field(None, description="Model key: 'rmbg-2.0' (default) or 'rmbg-1.4'")
    refine_edges: Optional[bool] = Field(True, description="Enable sub-pixel Hermite edge smoothing & defringing")
    clean_artifacts: Optional[bool] = Field(True, description="Filter isolated floating background debris & bubbles")
    defringe_low: Optional[int] = Field(15, description="Defringing noise suppression threshold (0-150)")
    solid_high: Optional[int] = Field(238, description="Solid interior threshold (150-255)")
    bg_color: Optional[str] = Field(None, description="Optional background color hex (e.g. '#FFFFFF')")
    format: Optional[str] = Field("base64", description="Output format: 'base64', 'mask', or 'json'")


class RemoveBgJsonResponse(BaseModel):
    success: bool = True
    image_base64: str = Field(..., description="Processed image as Base64 PNG string (data:image/png;base64,...)")
    mask_base64: Optional[str] = Field(None, description="Alpha mask as Base64 PNG string")
    latency_ms: float
    model_used: str
    width: int
    height: int
    device: str


class BatchItemResponse(BaseModel):
    filename: str
    success: bool
    image_base64: Optional[str] = None
    latency_ms: float
    error: Optional[str] = None


class BatchResponse(BaseModel):
    total_images: int
    successful: int
    failed: int
    total_latency_ms: float
    results: List[BatchItemResponse]


class ModelInfoItem(BaseModel):
    id: str
    name: str
    description: str
    downloaded: bool
    is_default: bool
    progress: Optional[Dict[str, Any]] = None


class SystemStatusResponse(BaseModel):
    status: str
    version: str
    gpu_info: Dict[str, Any]
    metrics: Dict[str, Any]
    models: List[ModelInfoItem]
