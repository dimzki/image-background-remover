import io
import time
import base64
import zipfile
import aiohttp
from typing import Optional, List
from PIL import Image
from fastapi import APIRouter, UploadFile, File, Form, Query, Request, HTTPException, Response
from fastapi.responses import JSONResponse

from app.queue.async_queue import inference_queue, PriorityLevel
from app.api.schemas import RemoveBgJsonRequest, RemoveBgJsonResponse, BatchResponse, BatchItemResponse
from app.engine.model_manager import model_manager

router = APIRouter(prefix="/api", tags=["Background Removal"])


def pil_to_bytes(img: Image.Image, format: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=format, optimize=True)
    return buf.getvalue()


def pil_to_base64(img: Image.Image, format: str = "PNG") -> str:
    img_bytes = pil_to_bytes(img, format)
    b64_str = base64.b64encode(img_bytes).decode("utf-8")
    return f"data:image/{format.lower()};base64,{b64_str}"


async def download_image_from_url(url: str) -> bytes:
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise HTTPException(status_code=400, detail=f"Failed to fetch image from URL (HTTP {resp.status})")
            return await resp.read()


@router.post("/remove-bg", summary="Remove background from image (File Upload or Binary)")
async def remove_bg_endpoint(
    request: Request,
    file: Optional[UploadFile] = File(None, description="Image file (PNG, JPG, WebP, etc.)"),
    model: Optional[str] = Form(None, description="Model: 'isnet-anime' (default), 'birefnet-lite', or 'rmbg-1.4'"),
    refine_edges: Optional[bool] = Form(True, description="Enable sub-pixel Hermite edge smoothing"),
    clean_artifacts: Optional[bool] = Form(True, description="Filter isolated floating background debris & bubbles"),
    defringe_low: Optional[int] = Form(15, description="Defringing noise suppression (0-150)"),
    solid_high: Optional[int] = Form(238, description="Solid interior threshold (150-255)"),
    bg_color: Optional[str] = Form(None, description="Replace background with solid hex color (e.g. '#FFFFFF')"),
    format: Optional[str] = Query("png", description="Output format: 'png' (binary), 'base64' (JSON), or 'mask'")
):
    """
    Primary endpoint for removing backgrounds.
    Accepts standard multipart/form-data file uploads.
    """
    if not file:
        raise HTTPException(status_code=400, detail="No image file provided in request.")

    client_ip = request.client.host if request.client else "unknown"
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        result = await inference_queue.submit(
            image_bytes_or_pil=image_bytes,
            model_key=model,
            refine_edges=refine_edges,
            clean_artifacts=clean_artifacts,
            defringe_low=defringe_low,
            solid_high=solid_high,
            bg_color=bg_color,
            priority=PriorityLevel.NORMAL,
            client_info=client_ip,
            endpoint="/api/remove-bg"
        )

        output_img = result["mask"] if format.lower() == "mask" else result["image"]

        if format.lower() in ["base64", "json"]:
            return RemoveBgJsonResponse(
                success=True,
                image_base64=pil_to_base64(result["image"]),
                mask_base64=pil_to_base64(result["mask"]),
                latency_ms=result["latency_ms"],
                model_used=result["model"],
                width=result["width"],
                height=result["height"],
                device=result["device"]
            )

        # Default: Return raw PNG image stream
        png_bytes = pil_to_bytes(output_img, "PNG")
        return Response(
            content=png_bytes,
            media_type="image/png",
            headers={
                "X-Process-Time-Ms": str(result["latency_ms"]),
                "X-Model-Used": result["model"],
                "X-Image-Width": str(result["width"]),
                "X-Image-Height": str(result["height"]),
                "X-Device": result["device"],
                "Content-Disposition": f'inline; filename="removed_{file.filename or "output.png"}"'
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Background removal failed: {str(e)}")


@router.post("/remove-bg-json", response_model=RemoveBgJsonResponse, summary="Remove background via Base64 or URL (JSON Payload)")
async def remove_bg_json_endpoint(request: Request, payload: RemoveBgJsonRequest):
    """
    JSON endpoint for microservices and backend systems.
    Accepts Base64 image strings or image URLs.
    """
    client_ip = request.client.host if request.client else "unknown"

    if payload.image_base64:
        # Strip header data URI if present
        b64_data = payload.image_base64
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        try:
            image_bytes = base64.b64decode(b64_data)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid Base64 image encoding.")
    elif payload.image_url:
        image_bytes = await download_image_from_url(payload.image_url)
    else:
        raise HTTPException(status_code=400, detail="Either 'image_base64' or 'image_url' must be provided.")

    try:
        result = await inference_queue.submit(
            image_bytes_or_pil=image_bytes,
            model_key=payload.model,
            refine_edges=payload.refine_edges,
            clean_artifacts=payload.clean_artifacts,
            defringe_low=payload.defringe_low,
            solid_high=payload.solid_high,
            bg_color=payload.bg_color,
            priority=PriorityLevel.NORMAL,
            client_info=client_ip,
            endpoint="/api/remove-bg-json"
        )

        return RemoveBgJsonResponse(
            success=True,
            image_base64=pil_to_base64(result["image"]),
            mask_base64=pil_to_base64(result["mask"]),
            latency_ms=result["latency_ms"],
            model_used=result["model"],
            width=result["width"],
            height=result["height"],
            device=result["device"]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Background removal failed: {str(e)}")


@router.post("/download-image", summary="Trigger browser file download attachment for Base64 image")
async def download_image_endpoint(payload: RemoveBgJsonRequest):
    """Generates a downloadable attachment stream with Content-Disposition headers."""
    if not payload.image_base64:
        raise HTTPException(status_code=400, detail="No image_base64 provided.")

    b64_data = payload.image_base64
    if "," in b64_data:
        b64_data = b64_data.split(",", 1)[1]

    try:
        img_bytes = base64.b64decode(b64_data)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 payload.")

    return Response(
        content=img_bytes,
        media_type="image/png",
        headers={
            "Content-Disposition": 'attachment; filename="removed_background.png"'
        }
    )


@router.post("/remove-bg-batch", summary="Batch background removal (Multiple Files / ZIP)")
async def remove_bg_batch_endpoint(
    request: Request,
    files: List[UploadFile] = File(..., description="List of image files to process"),
    model: Optional[str] = Form(None),
    refine_edges: Optional[bool] = Form(True),
    as_zip: Optional[bool] = Form(False, description="Return all results zipped in a single .zip file")
):
    """
    Processes multiple images concurrently using the GPU worker pool.
    Optionally packages all output PNGs into a downloadable ZIP archive.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    client_ip = request.client.host if request.client else "unknown"
    start_total = time.perf_counter()
    batch_results: List[BatchItemResponse] = []
    zip_buffer = io.BytesIO() if as_zip else None

    successful_count = 0
    failed_count = 0

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) if as_zip else io.BytesIO() as zf:
        for file in files:
            file_bytes = await file.read()
            if not file_bytes:
                failed_count += 1
                batch_results.append(BatchItemResponse(
                    filename=file.filename or "unknown",
                    success=False,
                    latency_ms=0,
                    error="Empty file"
                ))
                continue

            try:
                result = await inference_queue.submit(
                    image_bytes_or_pil=file_bytes,
                    model_key=model,
                    refine_edges=refine_edges,
                    priority=PriorityLevel.BATCH,
                    client_info=client_ip,
                    endpoint="/api/remove-bg-batch"
                )

                successful_count += 1
                out_png_bytes = pil_to_bytes(result["image"], "PNG")

                if as_zip:
                    base_name = file.filename.rsplit(".", 1)[0] if file.filename else "image"
                    zf.writestr(f"removed_{base_name}.png", out_png_bytes)

                batch_results.append(BatchItemResponse(
                    filename=file.filename or "unknown",
                    success=True,
                    image_base64=pil_to_base64(result["image"]) if not as_zip else None,
                    latency_ms=result["latency_ms"]
                ))
            except Exception as e:
                failed_count += 1
                batch_results.append(BatchItemResponse(
                    filename=file.filename or "unknown",
                    success=False,
                    latency_ms=0,
                    error=str(e)
                ))

    total_time_ms = round((time.perf_counter() - start_total) * 1000, 1)

    if as_zip:
        zip_buffer.seek(0)
        return Response(
            content=zip_buffer.getvalue(),
            media_type="application/zip",
            headers={
                "Content-Disposition": 'attachment; filename="removed_backgrounds_batch.zip"',
                "X-Total-Processed": str(successful_count),
                "X-Total-Time-Ms": str(total_time_ms)
            }
        )

    return BatchResponse(
        total_images=len(files),
        successful=successful_count,
        failed=failed_count,
        total_latency_ms=total_time_ms,
        results=batch_results
    )
