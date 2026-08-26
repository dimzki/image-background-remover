import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from app import __version__
from app.config import CONFIG
from app.engine.providers import get_gpu_info
from app.engine.model_manager import model_manager
from app.queue.async_queue import inference_queue
from app.api.schemas import SystemStatusResponse

router = APIRouter(tags=["System & Telemetry"])


class SelectModelRequest(BaseModel):
    model: str


@router.get("/health", summary="Health check liveness probe")
async def health_check():
    return {"status": "healthy", "version": __version__}


@router.get("/api/status", response_model=SystemStatusResponse, summary="Get server & GPU status")
async def get_system_status():
    gpu_info = get_gpu_info()
    metrics = inference_queue.metrics.get_stats(
        len(inference_queue.active_jobs),
        len(inference_queue.queued_jobs)
    )
    models = model_manager.list_all_models()

    return SystemStatusResponse(
        status="running",
        version=__version__,
        gpu_info=gpu_info,
        metrics=metrics,
        models=models
    )


@router.get("/api/queue", summary="List all active and queued background removal jobs")
async def list_queue_jobs():
    """Returns real-time list of all active and queued jobs with telemetry."""
    return inference_queue.get_all_jobs()


@router.delete("/api/queue/{job_id}", summary="Cancel and remove a specific job from queue")
@router.post("/api/queue/cancel/{job_id}", summary="Cancel and remove a specific job from queue (POST)")
async def cancel_queue_job(job_id: str):
    """Cancels a job in the queue or signals termination."""
    success = inference_queue.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found or already completed.")
    return {"success": True, "message": f"Job '{job_id}' successfully cancelled."}


@router.post("/api/queue/clear", summary="Clear and cancel all pending queued jobs")
async def clear_entire_queue():
    """Cancels all pending jobs waiting in the queue."""
    cancelled = inference_queue.clear_queue()
    return {"success": True, "cancelled_count": cancelled, "message": f"Cancelled {cancelled} queued jobs."}


@router.get("/api/models", summary="List supported AI models and download states")
async def list_models():
    return {
        "active_model": model_manager.current_model_key,
        "models": model_manager.list_all_models()
    }


@router.post("/api/models/download", summary="Trigger background download for a model")
async def trigger_model_download(payload: SelectModelRequest, background_tasks: BackgroundTasks):
    model_key = payload.model
    if model_key not in CONFIG["ai"]["supported_models"]:
        raise HTTPException(status_code=404, detail=f"Unknown model: {model_key}")

    if model_manager.is_model_downloaded(model_key):
        return {"success": True, "message": f"Model {model_key} is already downloaded."}

    # Run download in background thread
    loop = asyncio.get_running_loop()
    background_tasks.add_task(loop.run_in_executor, None, model_manager.download_model, model_key)

    return {
        "success": True,
        "message": f"Started downloading {model_key} in the background."
    }


@router.post("/api/models/select", summary="Select active default AI model")
async def select_model(payload: SelectModelRequest):
    model_key = payload.model
    if model_key not in CONFIG["ai"]["supported_models"]:
        raise HTTPException(status_code=404, detail=f"Unknown model: {model_key}")

    model_manager.current_model_key = model_key
    # Warm up session if downloaded
    if model_manager.is_model_downloaded(model_key):
        model_manager.get_session(model_key)

    return {
        "success": True,
        "active_model": model_key,
        "name": CONFIG["ai"]["supported_models"][model_key]["name"]
    }


@router.get("/api/logs", summary="Get recent API request logs for live dashboard")
async def get_recent_logs():
    return {
        "logs": list(inference_queue.metrics.recent_logs),
        "stats": inference_queue.metrics.get_stats()
    }
