import time
import io
import numpy as np
from PIL import Image, ImageColor
from typing import Tuple, Optional, Union
from app.config import CONFIG
from app.engine.model_manager import model_manager

class ImageProcessor:
    """
    High-performance GPU-accelerated background removal processor.
    Applies tensor normalization, ONNX inference, and sub-pixel edge refinement.
    """
    def __init__(self):
        self.manager = model_manager

    def preprocess(self, img: Image.Image, model_key: str) -> Tuple[np.ndarray, Tuple[int, int]]:
        model_info = self.manager.get_model_info(model_key)
        input_w, input_h = model_info.get("input_size", [1024, 1024])
        orig_w, orig_h = img.size

        # Convert to RGB
        rgb_img = img.convert("RGB")
        resized_img = rgb_img.resize((input_w, input_h), Image.Resampling.BILINEAR)

        # Convert to float32 NumPy array [0..1]
        img_np = np.array(resized_img, dtype=np.float32) / 255.0

        # Normalization
        if model_info.get("normalize", True):
            mean = np.array(model_info.get("mean", [0.485, 0.456, 0.406]), dtype=np.float32)
            std = np.array(model_info.get("std", [0.229, 0.224, 0.225]), dtype=np.float32)
            img_np = (img_np - mean) / std

        # Transpose to (1, C, H, W)
        tensor = np.transpose(img_np, (2, 0, 1))
        tensor = np.expand_dims(tensor, axis=0)

        return tensor, (orig_w, orig_h)

    def postprocess(
        self,
        raw_mask_np: np.ndarray,
        orig_img: Image.Image,
        refine_edges: bool = True,
        defringe_low: int = 12,
        solid_high: int = 238,
        bg_color: Optional[str] = None
    ) -> Tuple[Image.Image, Image.Image]:
        """
        Refines mask and composites output image with alpha transparency or custom background.
        Returns (result_rgba_image, mask_grayscale_image).
        """
        orig_w, orig_h = orig_img.size

        # Squeeze dimensions
        mask = np.squeeze(raw_mask_np)

        # Apply sigmoid if raw logits
        if np.min(mask) < -0.001 or np.max(mask) > 1.001:
            mask = 1.0 / (1.0 + np.exp(-mask))

        mask = np.clip(mask, 0.0, 1.0)
        mask_uint8 = (mask * 255.0).astype(np.uint8)

        # Resize mask to original image dimensions
        mask_img = Image.fromarray(mask_uint8, mode="L")
        mask_img = mask_img.resize((orig_w, orig_h), Image.Resampling.BILINEAR)
        mask_data = np.array(mask_img, dtype=np.float32)

        # Edge refinement: Defringing + Hermite smooth interpolation
        if refine_edges:
            refined_alpha = np.zeros_like(mask_data, dtype=np.uint8)
            
            # Mask areas
            low_thresh = float(defringe_low)
            high_thresh = float(solid_high)
            
            # Solid foreground
            solid_mask = mask_data >= high_thresh
            refined_alpha[solid_mask] = 255
            
            # Smooth edge transition (Hermite curve: t * t * (3 - 2 * t))
            transition_mask = (mask_data > low_thresh) & (mask_data < high_thresh)
            t = (mask_data[transition_mask] - low_thresh) / (high_thresh - low_thresh)
            hermite = t * t * (3.0 - 2.0 * t) * 255.0
            refined_alpha[transition_mask] = np.round(hermite).astype(np.uint8)
            
            final_mask_img = Image.fromarray(refined_alpha, mode="L")
        else:
            final_mask_img = mask_img
            refined_alpha = np.array(mask_img, dtype=np.uint8)

        # Build output image
        orig_rgba = orig_img.convert("RGBA")
        r, g, b, orig_a = orig_rgba.split()
        orig_a_np = np.array(orig_a, dtype=np.float32)

        # Composite alpha with original image transparency if present
        combined_alpha = (orig_a_np / 255.0 * refined_alpha).astype(np.uint8)
        alpha_channel = Image.fromarray(combined_alpha, mode="L")

        result_rgba = Image.merge("RGBA", (r, g, b, alpha_channel))

        # If custom solid background color is requested (e.g. '#FFFFFF' or 'rgb(255,255,255)')
        if bg_color and bg_color.strip() != "":
            try:
                parsed_color = ImageColor.getrgb(bg_color.strip())
                bg_canvas = Image.new("RGBA", (orig_w, orig_h), parsed_color + (255,))
                bg_canvas.paste(result_rgba, (0, 0), mask=alpha_channel)
                result_rgba = bg_canvas
            except Exception as e:
                print(f"[Processor] Warning: Invalid bg_color '{bg_color}': {e}")

        return result_rgba, final_mask_img

    def remove_background(
        self,
        image_input: Union[Image.Image, bytes],
        model_key: Optional[str] = None,
        refine_edges: Optional[bool] = None,
        defringe_low: Optional[int] = None,
        solid_high: Optional[int] = None,
        bg_color: Optional[str] = None
    ) -> dict:
        """
        Executes end-to-end background removal.
        Returns dict containing output Image, mask Image, latency_ms, model_used, and dimensions.
        """
        start_time = time.perf_counter()

        if model_key is None:
            model_key = CONFIG["ai"]["default_model"]
        if refine_edges is None:
            refine_edges = CONFIG["ai"]["post_processing"]["default_refine_edges"]
        if defringe_low is None:
            defringe_low = CONFIG["ai"]["post_processing"]["defringe_low_threshold"]
        if solid_high is None:
            solid_high = CONFIG["ai"]["post_processing"]["solid_high_threshold"]

        # Parse image
        if isinstance(image_input, bytes):
            img = Image.open(io.BytesIO(image_input))
        else:
            img = image_input

        # 1. Preprocess
        tensor, orig_dim = self.preprocess(img, model_key)

        # 2. Get ONNX Inference Session
        session = self.manager.get_session(model_key)
        input_name = session.get_inputs()[0].name

        # 3. Inference on GPU with automatic fallback
        try:
            outputs = session.run(None, {input_name: tensor})
        except Exception as e:
            print(f"[Processor] DirectML GPU inference warning ({e}), falling back to CPU execution...")
            import onnxruntime as ort
            model_path = self.manager.get_model_path(model_key)
            cpu_opts = ort.SessionOptions()
            cpu_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            cpu_session = ort.InferenceSession(str(model_path), sess_options=cpu_opts, providers=["CPUExecutionProvider"])
            self.manager.sessions[model_key] = cpu_session
            outputs = cpu_session.run(None, {input_name: tensor})

        raw_mask = outputs[0]

        # 4. Postprocess & Edge Refinement
        result_img, mask_img = self.postprocess(
            raw_mask,
            img,
            refine_edges=refine_edges,
            defringe_low=defringe_low,
            solid_high=solid_high,
            bg_color=bg_color
        )

        latency_ms = round((time.perf_counter() - start_time) * 1000, 1)

        return {
            "image": result_img,
            "mask": mask_img,
            "latency_ms": latency_ms,
            "model": model_key,
            "width": orig_dim[0],
            "height": orig_dim[1],
            "device": self.manager.device_name
        }


# Singleton processor
processor = ImageProcessor()
