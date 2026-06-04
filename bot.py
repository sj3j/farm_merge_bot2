import time
import logging
import pydirectinput
from window_controller import WindowController
from screen_analyzer import ScreenAnalyzer
from merge_strategy import MergeStrategy

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class FarmMergeBot:
    """Main engine that ties everything together."""
    
    def __init__(self):
        self.controller = WindowController("config.json")
        self.analyzer = ScreenAnalyzer("templates")
        self.strategy = MergeStrategy()
        
        # Define generator coordinates RELATIVE to the captured game area
        # Adjust these based on where your Barns/Silos appear inside the calibrated region
        self.generators = [
            {"name": "Gen 1", "x": 50, "y": 50},
            {"name": "Gen 2", "x": 150, "y": 50}
        ]
        
    def run(self):
        logging.info("🚜 Farm Merge Valley Bot started. Press Ctrl+C to stop.")
        try:
            while True:
                start_time = time.time()
                
                # 1. Observation
                screen = self.controller.capture_screen()
                items = self.analyzer.detect_items(screen)
                logging.info(f"👁️ Scanned board: {len(items)} items in {time.time() - start_time:.3f}s")
                
                # Safety check: If no items detected after multiple scans, pause and warn
                if len(items) == 0:
                    logging.warning("⚠️ No items detected! Ensure the game window is visible and in the calibrated area.")
                    time.sleep(3.0)
                    continue
                
                # 2. Decision
                actions = self.strategy.evaluate_board(items)
                
                if actions:
                    for action in actions:
                        logging.info(f"⚡ Executing: {action.description}")
                        self._execute_action(action)
                        time.sleep(0.25) 
                    time.sleep(1.5) # Wait for merge animations
                else:
                    # 3. Fallback: Tap generators if board is running low
                    if len(items) < 8:
                        self._tap_generators()
                        time.sleep(2.0)
                    else:
                        logging.info("⏳ No merges found. Waiting for spawns...")
                        time.sleep(2.0) 
                        
        except KeyboardInterrupt:
            logging.info("🛑 Bot stopped by user.")

    def _execute_action(self, action):
        """Translates logical grid actions into hardware mouse movements."""
        # Calculate pixel coordinates (center of the grid cell)
        # These are RELATIVE to the captured game area
        
        # Ensure we're dragging from the center of the item's detected position
        # Use the actual detected center if available
        start_x_rel = int(action.item1.x)
        start_y_rel = int(action.item1.y)
        
        # Calculate target position based on grid coordinates
        target_x_rel = action.item2_grid[0] * self.analyzer.cell_size + self.analyzer.grid_offset_x
        target_y_rel = action.item2_grid[1] * self.analyzer.cell_size + self.analyzer.grid_offset_y
        
        # Safety bounds check - ensure coordinates are within the game area
        max_x = self.controller.region["width"]
        max_y = self.controller.region["height"]
        
        start_x_rel = max(0, min(start_x_rel, max_x - 1))
        start_y_rel = max(0, min(start_y_rel, max_y - 1))
        target_x_rel = max(0, min(target_x_rel, max_x - 1))
        target_y_rel = max(0, min(target_y_rel, max_y - 1))
        
        self.controller.drag_to(start_x_rel, start_y_rel, target_x_rel, target_y_rel, duration=0.5)

    def _tap_generators(self):
        """Clicks on item generators to spawn new crops/animals."""
        logging.info("📦 Tapping generators to refill board...")
        for gen in self.generators:
            self.controller.click_at(gen["x"], gen["y"])
            time.sleep(0.6)

if __name__ == "__main__":
    bot = FarmMergeBot()
    bot.run()