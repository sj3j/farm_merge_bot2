import cv2
import numpy as np
import mss
import json
import os

class GameAreaCalibrator:
    def __init__(self):
        self.drawing = False
        self.start_x, self.start_y = -1, -1
        self.end_x, self.end_y = -1, -1
        self.screenshot = None
        
        # Scale factor for display (0.5 means show at 50% size to fit on screen)
        self.SCALE = 0.5 
        
    def mouse_callback(self, event, x, y, flags, param):
        # Convert scaled window coordinates back to absolute screen coordinates
        abs_x = int(x / self.SCALE)
        abs_y = int(y / self.SCALE)
        
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.start_x, self.start_y = abs_x, abs_y
            self.end_x, self.end_y = abs_x, abs_y
        elif event == cv2.EVENT_MOUSEMOVE:
            if self.drawing:
                self.end_x, self.end_y = abs_x, abs_y
        elif event == cv2.EVENT_LBUTTONUP:
            self.drawing = False
            self.end_x, self.end_y = abs_x, abs_y

    def run(self):
        print("🎯 Game Area Calibrator Started.")
        print("1. Taking a full-screen screenshot... (Ensure Discord and the game are visible)")
        
        with mss.mss() as sct:
            monitor = sct.monitors[1] # Primary monitor
            self.screenshot = np.array(sct.grab(monitor))[:, :, :3] 
            
        print("2. Drawing interface ready. Please draw a box tightly around the GAME GRID.")
        print("3. Release the mouse to save. Press 'r' to reset, 'q' to quit.\n")
        
        cv2.namedWindow("Calibrate Game Area", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("Calibrate Game Area", self.mouse_callback)
        
        while True:
            # Create a scaled copy for display to ensure it fits on the screen
            h, w = self.screenshot.shape[:2]
            display_img = cv2.resize(self.screenshot, (int(w*self.SCALE), int(h*self.SCALE)))
            
            # Draw the box using SCALED coordinates for the display
            if self.start_x != -1 and self.start_y != -1:
                sx1, sy1 = int(self.start_x * self.SCALE), int(self.start_y * self.SCALE)
                sx2, sy2 = int(self.end_x * self.SCALE), int(self.end_y * self.SCALE)
                cv2.rectangle(display_img, (sx1, sy1), (sx2, sy2), (0, 255, 0), 2)
                
            cv2.imshow("Calibrate Game Area", display_img)
            key = cv2.waitKey(20) & 0xFF
            
            if key == ord('q'):
                print("❌ Calibration cancelled.")
                break
            elif key == ord('r'):
                self.start_x, self.start_y = -1, -1
                print("🔄 Box reset.")
            elif not self.drawing and self.start_x != -1 and self.start_y != -1:
                if abs(self.start_x - self.end_x) > 50 and abs(self.start_y - self.end_y) > 50:
                    self._save_region()
                    break
                
        cv2.destroyAllWindows()

    def _save_region(self):
        x1, x2 = sorted([self.start_x, self.end_x])
        y1, y2 = sorted([self.start_y, self.end_y])
        
        region = {
            "left": int(x1),
            "top": int(y1),
            "width": int(x2 - x1),
            "height": int(y2 - y1)
        }
        
        with open("config.json", "w") as f:
            json.dump(region, f, indent=4)
            
        print(f"\n✅ Game Area Locked and Saved to config.json!")
        print(f"👉 Left: {region['left']}, Top: {region['top']}, Width: {region['width']}, Height: {region['height']}")
        print("The bot will now ONLY capture and click inside this exact area.")

if __name__ == "__main__":
    calibrator = GameAreaCalibrator()
    calibrator.run()