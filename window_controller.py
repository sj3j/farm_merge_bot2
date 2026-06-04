import time
import mss
import pydirectinput
import numpy as np
import json
import os
from dataclasses import dataclass
from typing import Tuple, Optional

@dataclass
class Region:
    left: int
    top: int
    width: int
    height: int

class WindowController:
    """Handles hyper-fast screen capturing and precise mouse control."""
    
    def __init__(self, config_path: str = "config.json"):
        self.sct = mss.mss()
        
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                cfg = json.load(f)
                self.region = {
                    "top": int(cfg["top"]), 
                    "left": int(cfg["left"]), 
                    "width": int(cfg["width"]), 
                    "height": int(cfg["height"])
                }
            print(f"🎯 Loaded Game Area: {self.region['width']}x{self.region['height']} at ({self.region['left']}, {self.region['top']})")
        else:
            raise FileNotFoundError("❌ config.json not found! Please run 'python calibrator.py' first to select the game area.")
        
        pydirectinput.PAUSE = 0.005 
        pydirectinput.FAILSAFE = False

    def capture_screen(self) -> np.ndarray:
        """Captures ONLY the calibrated game area using mss for maximum speed."""
        img = np.array(self.sct.grab(self.region))
        return img[:, :, :3] 

    def drag_to(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: float = 0.5):
        """Executes a hardware drag action. Coordinates are relative to the captured game area."""
        abs_start_x = start_x + self.region["left"]
        abs_start_y = start_y + self.region["top"]
        abs_end_x = end_x + self.region["left"]
        abs_end_y = end_y + self.region["top"]
        
        # Move to start position
        pydirectinput.moveTo(abs_start_x, abs_start_y)
        time.sleep(0.15)  # Pause before pressing
        
        # Press mouse down
        pydirectinput.mouseDown()
        time.sleep(0.2)  # Pause after pressing to ensure game registers click
        
        # Drag to target with smooth duration
        pydirectinput.moveTo(abs_end_x, abs_end_y, duration=duration)
        time.sleep(0.15)  # Pause at end before releasing
        
        # Release mouse
        pydirectinput.mouseUp()
        time.sleep(0.15)  # Final pause

    def click_at(self, rel_x: int, rel_y: int):
        """Clicks at a coordinate relative to the captured game area."""
        abs_x = rel_x + self.region["left"]
        abs_y = rel_y + self.region["top"]
        pydirectinput.click(abs_x, abs_y)