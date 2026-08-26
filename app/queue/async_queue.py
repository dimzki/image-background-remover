import asyncio
import time
import uuid
from typing import Optional, Callable, Any, Dict, List
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from app.config import CONFIG
from app.engine.processor import processor

class PriorityLevel:
    HIGH = 1     # UI / Interactive requests
    NORMAL = 2   # Standard API requests
    BATCH = 3    # Bulk background batch jobs

class QueueJob:
    def __init__(
        self,
        job_id: str,
        priority: int,
        model: str,
        client: str,
        endpoint: str,
        image_data: Any,
        params: dict
    ):
        self.job_id = job_id
        self.priority = priority
        self.model = model
        self.client = client
        self.endpoint = endpoint
        self.image_data = image_data
        self.params = params
        self.created_at = time.time()
        self.started_at: Optional[float] = None
        self.status = "queued"  # "queued", "running", "completed", "cancelled", "failed"
        self.future = asyncio.get_running_loop().create_future()
        self.is_cancelled = False

    def to_dict(self) -> dict:
        now = time.time()
        elapsed = round(now - (self.started_at or self.created_at), 1)
        return {
            "job_id": self.job_id,
            "status": self.status,
            "priority": "HIGH" if self.priority == PriorityLevel.HIGH else ("NORMAL" if self.priority == PriorityLevel.NORMAL else "BATCH"),
            "model": self.model,
            "client": self.client,
            "endpoint": self.endpoint,
            "created_at": time.strftime("%H:%M:%S", time.localtime(self.created_at)),
            "elapsed_sec": elapsed,
            "is_running": (self.status == "running")
        }

class JobMetrics:
    def __init__(self):
        self.total_processed: int = 0
        self.total_errors: int = 0
        self.total_cancelled: int = 0
        self.latencies: deque = deque(maxlen=100)
        self.recent_logs: deque = deque(maxlen=100)
        self.start_time: float = time.time()

    def get_avg_latency(self) -> float:
        if not self.latencies:
            return 0.0
        return round(sum(self.latencies) / len(self.latencies), 1)

    def log_request(self, method: str, path: str, status_code: int, latency_ms: float, client: str, model: str, extra: str = ""):
        entry = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": time.strftime("%H:%M:%S"),
            "method": method,
            "path": path,
            "status_code": status_code,
            "latency_ms": round(latency_ms, 1),
            "client": client,
            "model": model,
            "extra": extra
        }
        self.recent_logs.appendleft(entry)

    def get_stats(self, active_count: int = 0, queued_count: int = 0) -> dict:
        uptime_sec = int(time.time() - self.start_time)
        return {
            "total_processed": self.total_processed,
            "total_errors": self.total_errors,
            "total_cancelled": self.total_cancelled,
            "active_jobs": active_count,
            "queued_jobs": queued_count,
            "avg_latency_ms": self.get_avg_latency(),
            "uptime_seconds": uptime_sec,
            "uptime_formatted": f"{uptime_sec // 3600}h {(uptime_sec % 3600) // 60}m {uptime_sec % 60}s"
        }

class AsyncInferenceQueue:
    """
    Async priority queue and worker concurrency pool with full job management:
    - Inspection of active and queued tasks
    - Cancellation / removal of single jobs
    - Bulk clearing of queued jobs
    """
    def __init__(self):
        concurrency = CONFIG["ai"]["hardware"].get("gpu_concurrency", 4)
        self.concurrency = concurrency
        self.semaphore = asyncio.Semaphore(concurrency)
        self.executor = ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="GpuWorker")
        self.metrics = JobMetrics()
        self.active_jobs: Dict[str, QueueJob] = {}
        self.queued_jobs: Dict[str, QueueJob] = {}

    def get_all_jobs(self) -> dict:
        """Returns lists of active and queued jobs."""
        return {
            "active": [job.to_dict() for job in self.active_jobs.values()],
            "queued": [job.to_dict() for job in self.queued_jobs.values()],
            "stats": self.metrics.get_stats(len(self.active_jobs), len(self.queued_jobs))
        }

    def cancel_job(self, job_id: str) -> bool:
        """Cancels a specific job by ID."""
        # If in queued
        if job_id in self.queued_jobs:
            job = self.queued_jobs.pop(job_id)
            job.is_cancelled = True
            job.status = "cancelled"
            self.metrics.total_cancelled += 1
            if not job.future.done():
                job.future.set_exception(asyncio.CancelledError(f"Job {job_id} was cancelled by user."))
            self.metrics.log_request("CANCEL", job.endpoint, 499, 0, job.client, job.model, "Cancelled in queue")
            return True

        # If in active
        if job_id in self.active_jobs:
            job = self.active_jobs[job_id]
            job.is_cancelled = True
            job.status = "cancelled"
            self.metrics.total_cancelled += 1
            return True

        return False

    def clear_queue(self) -> int:
        """Cancels all pending queued jobs."""
        cancelled_count = 0
        job_ids = list(self.queued_jobs.keys())
        for jid in job_ids:
            if self.cancel_job(jid):
                cancelled_count += 1
        return cancelled_count

    async def submit(
        self,
        image_bytes_or_pil: Any,
        model_key: Optional[str] = None,
        refine_edges: Optional[bool] = None,
        clean_artifacts: Optional[bool] = None,
        defringe_low: Optional[int] = None,
        solid_high: Optional[int] = None,
        bg_color: Optional[str] = None,
        priority: int = PriorityLevel.NORMAL,
        client_info: str = "127.0.0.1",
        endpoint: str = "/api/remove-bg"
    ) -> dict:
        job_id = f"job_{uuid.uuid4().hex[:8]}"
        job = QueueJob(
            job_id=job_id,
            priority=priority,
            model=model_key or CONFIG["ai"]["default_model"],
            client=client_info,
            endpoint=endpoint,
            image_data=image_bytes_or_pil,
            params={
                "refine_edges": refine_edges,
                "clean_artifacts": clean_artifacts,
                "defringe_low": defringe_low,
                "solid_high": solid_high,
                "bg_color": bg_color
            }
        )

        self.queued_jobs[job_id] = job
        start_req = time.perf_counter()

        try:
            async with self.semaphore:
                # If job was cancelled while waiting in queue
                if job.is_cancelled:
                    raise asyncio.CancelledError(f"Job {job_id} was cancelled.")

                # Move from queued to active
                self.queued_jobs.pop(job_id, None)
                job.status = "running"
                job.started_at = time.time()
                self.active_jobs[job_id] = job

                loop = asyncio.get_running_loop()
                result = await loop.run_in_executor(
                    self.executor,
                    processor.remove_background,
                    image_bytes_or_pil,
                    job.model,
                    refine_edges,
                    clean_artifacts,
                    defringe_low,
                    solid_high,
                    bg_color
                )

                # Check if cancelled during execution
                if job.is_cancelled:
                    raise asyncio.CancelledError(f"Job {job_id} was cancelled during execution.")

                self.active_jobs.pop(job_id, None)
                job.status = "completed"
                self.metrics.total_processed += 1
                
                total_latency = (time.perf_counter() - start_req) * 1000.0
                self.metrics.latencies.append(total_latency)
                
                self.metrics.log_request(
                    method="POST",
                    path=endpoint,
                    status_code=200,
                    latency_ms=total_latency,
                    client=client_info,
                    model=result.get("model", "unknown"),
                    extra=f"{result.get('width', 0)}x{result.get('height', 0)}px"
                )

                return result

        except asyncio.CancelledError:
            self.queued_jobs.pop(job_id, None)
            self.active_jobs.pop(job_id, None)
            raise

        except Exception as e:
            self.queued_jobs.pop(job_id, None)
            self.active_jobs.pop(job_id, None)
            self.metrics.total_errors += 1
            
            total_latency = (time.perf_counter() - start_req) * 1000.0
            self.metrics.log_request(
                method="POST",
                path=endpoint,
                status_code=500,
                latency_ms=total_latency,
                client=client_info,
                model=job.model,
                extra=f"Error: {str(e)[:40]}"
            )
            raise


# Global queue singleton
inference_queue = AsyncInferenceQueue()
