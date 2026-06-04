import cv2
import numpy as np
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import logging

@dataclass
class Item:
    name: str
    tier: int
    x: int 
    y: int 
    grid_x: int
    grid_y: int
    bbox: Tuple[int, int, int, int]

class ScreenAnalyzer:
    """The computer vision module. Optimized with Local Maxima Extraction to prevent freezing."""
    
    def __init__(self, template_dir: str = "templates"):
        self.SCALE_FACTOR = 0.5   
        self.CROP_MARGIN = 0.15   
        self.templates = self._load_templates(template_dir)
        self.cell_size = 100 
        self.grid_offset_x = 0
        self.grid_offset_y = 0
        
    def _load_templates(self, template_dir: str) -> Dict[str, Tuple[np.ndarray, Tuple[int, int]]]:
        templates = {}
        base_items = {
            "wheat": 1, "carrot": 2, "sugarcane": 3, "soybean": 4,
            "chick": 5, "cow": 6, "goat": 7, "pig": 8
        }
        
        for base, _ in base_items.items():
            for tier_mult in range(1, 4): 
                filename = f"{base}.png" if tier_mult == 1 else f"{base}{tier_mult}.png"
                path = Path(template_dir) / filename
                
                if path.exists():
                    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
                    if img is not None:
                        if len(img.shape) == 3 and img.shape[2] == 4:
                            bgr = img[:, :, :3]
                        else:
                            bgr = img
                            
                        h, w = bgr.shape[:2]
                        
                        # CROP: Remove opaque background edges
                        crop_x = int(w * self.CROP_MARGIN)
                        crop_y = int(h * self.CROP_MARGIN)
                        if crop_x * 2 < w and crop_y * 2 < h:
                            cropped = bgr[crop_y:h-crop_y, crop_x:w-crop_x]
                        else:
                            cropped = bgr
                            
                        gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
                        scaled = cv2.resize(gray, (0, 0), fx=self.SCALE_FACTOR, fy=self.SCALE_FACTOR, interpolation=cv2.INTER_AREA)
                        
                        templates[f"{base}_t{tier_mult}"] = (scaled, (w, h))
                    else:
                        logging.error(f"Failed to read image file: {filename}")
                else:
                    logging.warning(f"Template not found: {filename}")
                    
        return templates

    def detect_items(self, screen: np.ndarray) -> List[Item]:
        detections = []
        
        screen_gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        screen_scaled = cv2.resize(screen_gray, (0, 0), fx=self.SCALE_FACTOR, fy=self.SCALE_FACTOR, interpolation=cv2.INTER_AREA)
        
        for name, (template_scaled, (orig_w, orig_h)) in self.templates.items():
            res = cv2.matchTemplate(screen_scaled, template_scaled, cv2.TM_CCOEFF_NORMED)
            threshold = 0.75 
            
            # 🚀 EFFICIENT PEAK FINDING (Prevents NMS Freeze)
            # We use dilation to find the absolute "peak center" of matching blobs.
            # This ensures we only grab 1 coordinate per item instead of thousands of overlapping pixels.
            kernel = np.ones((5, 5), np.uint8)
            dilated = cv2.dilate(res, kernel, iterations=1)
            
            # Extract exact local maxima
            local_maximas = np.where((res == dilated) & (res >= threshold))
            locs = list(zip(local_maximas[1], local_maximas[0]))
            
            # SAFETY CAP: If opaque templates cause massive noise, keep only the top 20 absolute highest peaks.
            # This guarantees NMS never receives more than 20 boxes per template, preventing the O(N^2) freeze.
            if len(locs) > 20:
                scores = [res[y, x] for x, y in locs]
                sorted_indices = np.argsort(scores)[::-1][:20]
                locs = [locs[i] for i in sorted_indices]
            
            crop_x = int(orig_w * self.CROP_MARGIN)
            crop_y = int(orig_h * self.CROP_MARGIN)
            
            for pt in locs:
                orig_x = int(pt[0] / self.SCALE_FACTOR)
                orig_y = int(pt[1] / self.SCALE_FACTOR)
                
                true_x = orig_x - crop_x
                true_y = orig_y - crop_y
                
                score = res[pt[1], pt[0]]
                detections.append({
                    "name": name,
                    "bbox": (true_x, true_y, true_x + orig_w, true_y + orig_h),
                    "score": score,
                    "center": (true_x + orig_w // 2, true_y + orig_h // 2)
                })
                
        nms_detections = self._apply_nms(detections)
        return self._map_to_grid(nms_detections)

    def _apply_nms(self, detections: List[dict]) -> List[dict]:
        if not detections: return []
        
        boxes = np.array([d["bbox"] for d in detections])
        scores = np.array([d["score"] for d in detections])
        
        x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
        areas = (x2 - x1 + 1) * (y2 - y1 + 1)
        
        order = scores.argsort()[::-1]
        keep = []
        
        while order.size > 0:
            i = order[0]
            keep.append(i)
            xx1 = np.maximum(x1[i], x1[order[1:]])
            yy1 = np.maximum(y1[i], y1[order[1:]])
            xx2 = np.minimum(x2[i], x2[order[1:]])
            yy2 = np.minimum(y2[i], y2[order[1:]])
            
            w = np.maximum(0.0, xx2 - xx1 + 1)
            h = np.maximum(0.0, yy2 - yy1 + 1)
            inter = w * h
            ovr = inter / (areas[i] + areas[order[1:]] - inter)
            
            inds = np.where(ovr <= 0.3)[0]
            order = order[inds + 1]
            
        return [detections[i] for i in keep]

    def _map_to_grid(self, detections: List[dict]) -> List[Item]:
        if not detections: return []
        
        # If there are very few items, calculating average width/height and grid offset
        # might be inaccurate or fail. Default to 100 if we don't have enough data.
        if len(detections) >= 3:
            avg_w = np.mean([d["bbox"][2] - d["bbox"][0] for d in detections])
            avg_h = np.mean([d["bbox"][3] - d["bbox"][1] for d in detections])
            self.cell_size = int(max(avg_w, avg_h) * 1.1)
        else:
            self.cell_size = 100
        
        centers = [d["center"] for d in detections]
        self.grid_offset_x, self.grid_offset_y = self._find_grid_offset(centers, self.cell_size)
        
        items = []
        for d in detections:
            cx, cy = d["center"]
            # Prevent division by zero if cell_size somehow becomes 0
            safe_cell_size = max(1, self.cell_size)
            gx = int(round((cx - self.grid_offset_x) / safe_cell_size))
            gy = int(round((cy - self.grid_offset_y) / safe_cell_size))
            
            parts = d["name"].split("_")
            base_name = parts[0]
            tier = int(parts[1][1]) 
            
            items.append(Item(
                name=base_name, tier=tier, x=cx, y=cy,
                grid_x=gx, grid_y=gy, bbox=d["bbox"]
            ))
        return items

    def _find_grid_offset(self, centers: List[Tuple[int, int]], cell_size: int) -> Tuple[int, int]:
        if not centers or cell_size <= 0:
            return 0, 0

        # If there's only 1 item, the offset is precisely its location modulo cell_size
        if len(centers) == 1:
            return centers[0][0] % cell_size, centers[0][1] % cell_size

        x_offsets = [cx % cell_size for cx, cy in centers]
        y_offsets = [cy % cell_size for cx, cy in centers]
        
        def get_peak(offsets, bins=20):
            if not offsets: return 0
            counts, edges = np.histogram(offsets, bins=bins, range=(0, cell_size))
            peak_idx = np.argmax(counts)
            return int((edges[peak_idx] + edges[peak_idx+1]) / 2)
            
        return get_peak(x_offsets), get_peak(y_offsets)