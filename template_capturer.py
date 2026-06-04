import cv2
import numpy as np
import os
import time
import mss
import json
from pathlib import Path

class TemplateCapturer:
    def __init__(self):
        self.sct = mss.mss()
        
        # Load game area configuration from config.json
        self.game_area = self._load_game_area()
        
        # Use the game area for capturing templates (same as screen_analyzer)
        if self.game_area:
            self.monitor = {
                "left": self.game_area["x"],
                "top": self.game_area["y"],
                "width": self.game_area["width"],
                "height": self.game_area["height"]
            }
            print(f"🎯 Capturing from Game Area: {self.game_area['width']}x{self.game_area['height']} at ({self.game_area['x']}, {self.game_area['y']})")
        else:
            # Fallback to primary monitor if no config
            self.monitor = self.sct.monitors[1]
            print("⚠️ No game area config found. Capturing full screen.")
        
        self.roi_start = None
        self.roi_end = None
        self.drawing = False
        
        self.state = "DRAWING" 
        self.current_screen = None
        
    def _load_game_area(self) -> dict:
        """Load game area coordinates from config.json"""
        config_path = Path("config.json")
        if config_path.exists():
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    # Handle both flat structure (left, top, width, height) and nested (game_area: {x, y, ...})
                    if "game_area" in config:
                        # Nested structure
                        game_area = config["game_area"]
                        return {
                            "x": game_area.get("x", game_area.get("left")),
                            "y": game_area.get("y", game_area.get("top")),
                            "width": game_area.get("width"),
                            "height": game_area.get("height")
                        }
                    elif "left" in config and "top" in config:
                        # Flat structure from calibrator.py
                        return {
                            "x": config["left"],
                            "y": config["top"],
                            "width": config["width"],
                            "height": config["height"]
                        }
            except Exception as e:
                print(f"⚠️ Could not load config.json: {e}")
        return None
        
    def mouse_callback(self, event, x, y, flags, param):
        if self.state != "DRAWING":
            return

        if event == cv2.EVENT_LBUTTONDOWN:
            self.roi_start = (x, y)
            self.roi_end = (x, y)
            self.drawing = True
            
        elif event == cv2.EVENT_MOUSEMOVE:
            if self.drawing:
                self.roi_end = (x, y)
                
        elif event == cv2.EVENT_LBUTTONUP:
            if self.drawing:
                self.roi_end = (x, y)
                self.drawing = False
                
                if self.roi_start and self.roi_end:
                    x1, y1 = self.roi_start
                    x2, y2 = self.roi_end
                    if abs(x2 - x1) > 20 and abs(y2 - y1) > 20:
                        print("\n🛑 Box drawn! Check the console to name your item.")
                        self.state = "WAITING_INPUT"
                    else:
                        self.roi_start = None
                        self.roi_end = None

    def capture_screen(self) -> np.ndarray:
        """Captures the primary monitor using mss."""
        img = np.array(self.sct.grab(self.monitor))
        return img[:, :, :3]

    def run(self):
        print("📸 AI Template Capturer Started.")
        print("⏳ Please open your game and make sure the item you want is visible.")
        
        # 5-Second Countdown
        for i in range(5, 0, -1):
            print(f"Capturing screenshot in {i}...")
            time.sleep(1)
            
        print("📸 SNAP! Screenshot captured.")
        self.current_screen = self.capture_screen()
        
        print("\n" + "="*50)
        print("INSTRUCTIONS:")
        print("1. Draw a box around the item in the image window.")
        print("2. Release the mouse, then look at THIS console to name it.")
        print("3. Press 'r' on your keyboard to RETAKE the screenshot.")
        print("4. Press 'q' on your keyboard to QUIT.")
        print("="*50 + "\n")
        
        # WINDOW_NORMAL allows you to resize the window if your screen is 4K/1440p
        cv2.namedWindow("Template Capturer", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("Template Capturer", self.mouse_callback)
        
        while True:
            if self.current_screen is None:
                break
                
            display_img = self.current_screen.copy()
            
            # Draw the ROI
            if self.roi_start and self.roi_end:
                color = (0, 255, 0) if self.state == "DRAWING" else (0, 0, 255) 
                cv2.rectangle(display_img, self.roi_start, self.roi_end, color, 2)
                
            cv2.imshow("Template Capturer", display_img)
            key = cv2.waitKey(20) & 0xFF 
            
            if key == ord('q'):
                print("👋 Quitting capturer.")
                break
            elif key == ord('r'):
                print("🔄 Retaking screenshot in 3 seconds... Switch to game!")
                time.sleep(3)
                self.current_screen = self.capture_screen()
                self._reset_state()
                print("📸 SNAP! New screenshot captured.\n")
                
            if self.state == "WAITING_INPUT":
                self._handle_input()
                
        cv2.destroyAllWindows()

    def _handle_input(self):
        print("\n" + "="*40)
        print("*(Note: The image window might say 'Not Responding' while you type here. This is normal!)*")
        name = input("👉 Enter base name (e.g., 'wheat'): ").strip().lower()
        tier = input("👉 Enter tier (1, 2, or 3): ").strip()
        print("="*40 + "\n")
        
        if not name or tier not in ['1', '2', '3']:
            print("❌ Invalid input. Cancelling capture. Draw a new box.")
            self._reset_state()
            return
            
        self.state = "PROCESSING"
        self._process_and_save(name, tier)
        self._reset_state()

    def _reset_state(self):
        self.state = "DRAWING"
        self.roi_start = None
        self.roi_end = None
        self.drawing = False
        print("✅ Ready for next box! (Draw on the image or press 'r' for a new screenshot)\n")

    def _process_and_save(self, name, tier):
        x1, y1 = self.roi_start
        x2, y2 = self.roi_end
        x_min, x_max = sorted([x1, x2])
        y_min, y_max = sorted([y1, y2])
        
        # These coordinates are already relative to the game area (same as screen_analyzer sees)
        # Add small padding but keep it tight for template matching
        pad = 10 
        h, w = self.current_screen.shape[:2]
        crop_x1 = max(0, x_min - pad)
        crop_y1 = max(0, y_min - pad)
        crop_x2 = min(w, x_max + pad)
        crop_y2 = min(h, y_max + pad)
        
        roi = self.current_screen[crop_y1:crop_y2, crop_x1:crop_x2]
        
        mask = np.zeros(roi.shape[:2], np.uint8)
        bgdModel = np.zeros((1, 65), np.float64)
        fgdModel = np.zeros((1, 65), np.float64)
        
        rel_x = x_min - crop_x1
        rel_y = y_min - crop_y1
        rect = (rel_x, rel_y, x_max - x_min, y_max - y_min)
        
        print("✨ Removing background using AI (GrabCut)...")
        try:
            cv2.grabCut(roi, mask, rect, bgdModel, fgdModel, 5, cv2.GC_INIT_WITH_RECT)
        except cv2.error as e:
            print(f"❌ GrabCut failed (box might be too close to the edge of the screenshot). Try drawing with more empty space around the item.")
            return
        
        mask2 = np.where((mask==2) | (mask==0), 0, 1).astype('uint8')
        
        fg = roi * mask2[:, :, np.newaxis]
        alpha = mask2 * 255
        bgra = cv2.cvtColor(fg, cv2.COLOR_BGR2BGRA)
        bgra[:, :, 3] = alpha
        
        final_img = bgra[rel_y:rel_y+(y_max-y_min), rel_x:rel_x+(x_max-x_min)]
        
        filename = f"{name}.png" if tier == "1" else f"{name}{tier}.png"
        save_path = os.path.join("templates", filename)
        
        cv2.imwrite(save_path, final_img)
        print(f"✅ Saved transparent template to: {save_path}")
        print(f"   Template size: {final_img.shape[1]}x{final_img.shape[0]} pixels (relative to game area)")

if __name__ == "__main__":
    if not os.path.exists("templates"):
        os.makedirs("templates")
    capturer = TemplateCapturer()
    capturer.run()