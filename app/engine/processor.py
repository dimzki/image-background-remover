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

    def clean_isolated_artifacts(self, mask_uint8: np.ndarray, min_area_ratio: float = 0.003, max_relative_ratio: float = 0.04) -> np.ndarray:
        """
        Removes disconnected floating background debris, bubble patches, halos,
        and stray pixels using morphological connected components analysis.
        """
        try:
            import cv2
            _, binary = cv2.threshold(mask_uint8, 25, 255, cv2.THRESH_BINARY)
            num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
            
            if num_labels <= 1:
                return mask_uint8
                
            total_pixels = mask_uint8.shape[0] * mask_uint8.shape[1]
            areas = stats[1:, cv2.CC_STAT_AREA]
            if len(areas) == 0:
                return mask_uint8
                
            max_area = np.max(areas)
            min_pixels = int(total_pixels * min_area_ratio) # e.g. 0.3% of image
            
            cleaned = mask_uint8.copy()
            for i in range(1, num_labels):
                area = stats[i, cv2.CC_STAT_AREA]
                # If component is a small isolated island compared to the primary subject
                if area < max_relative_ratio * max_area and area < min_pixels:
                    cleaned[labels == i] = 0
                    
            return cleaned
        except Exception as e:
            return mask_uint8

    def postprocess(
        self,
        raw_mask_np: np.ndarray,
        orig_img: Image.Image,
        refine_edges: bool = True,
        clean_artifacts: bool = True,
        defringe_low: int = 15,
        solid_high: int = 238,
        bg_color: Optional[str] = None
    ) -> Tuple[Image.Image, Image.Image]:
        """
        Refines mask, removes floating background debris, and composites output image.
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
        mask_data = np.array(mask_img, dtype=np.uint8)

        # Filter isolated background debris and bubble patches
        if clean_artifacts:
            mask_data = self.clean_isolated_artifacts(mask_data)

        mask_float = mask_data.astype(np.float32)

        # Edge refinement: Defringing + Hermite smooth interpolation
        if refine_edges:
            refined_alpha = np.zeros_like(mask_float, dtype=np.uint8)
            
            # Dynamic threshold bounds
            low_thresh = float(defringe_low)
            high_thresh = max(float(solid_high), low_thresh + 15.0)
            
            # Solid foreground
            solid_mask = mask_float >= high_thresh
            refined_alpha[solid_mask] = 255
            
            # Smooth edge transition (Hermite curve: t * t * (3 - 2 * t))
            transition_mask = (mask_float > low_thresh) & (mask_float < high_thresh)
            t = (mask_float[transition_mask] - low_thresh) / (high_thresh - low_thresh)
            hermite = t * t * (3.0 - 2.0 * t) * 255.0
            refined_alpha[transition_mask] = np.round(hermite).astype(np.uint8)
            
            final_mask_img = Image.fromarray(refined_alpha, mode="L")
        else:
            final_mask_img = Image.fromarray(mask_data, mode="L")
            refined_alpha = mask_data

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
        clean_artifacts: Optional[bool] = None,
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
        if clean_artifacts is None:
            clean_artifacts = True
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
            clean_artifacts=clean_artifacts,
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
