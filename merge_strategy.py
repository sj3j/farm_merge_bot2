import math
from typing import List, Dict, Tuple, Optional
from screen_analyzer import Item
from dataclasses import dataclass

@dataclass
class Action:
    type: str 
    item1: Item
    item2_grid: Tuple[int, int] 
    description: str

class MergeStrategy:
    """The brain of the bot. Implements the SWAP method and Deadlock Breaker."""
    
    def __init__(self):
        self.tier_weights = {
            "wheat": 1, "carrot": 2, "sugarcane": 3, "soybean": 4,
            "chick": 5, "cow": 6, "goat": 7, "pig": 8
        }

    def evaluate_board(self, items: List[Item], grid_width: int = 9, grid_height: int = 9) -> Optional[List[Action]]:
        groups: Dict[str, List[Item]] = {}
        for item in items:
            key = f"{item.name}_t{item.tier}"
            if key not in groups:
                groups[key] = []
            groups[key].append(item)
            
        sorted_keys = sorted(groups.keys(), key=lambda k: self.tier_weights.get(k.split('_')[0], 99))
        
        for key in sorted_keys:
            group = groups[key]
            if len(group) >= 5:
                return self._calculate_5_merge(group)
                
        for key in sorted_keys:
            group = groups[key]
            if len(group) >= 3:
                return self._calculate_3_merge(group)
                
        if len(items) >= (grid_width * grid_height) * 0.85: 
            return self._deadlock_breaker(items)
            
        return None

    def _calculate_5_merge(self, items: List[Item]) -> List[Action]:
        actions = []
        target = items[0]
        remaining = [i for i in items if i != target]
        
        remaining.sort(key=lambda i: math.hypot(i.x - target.x, i.y - target.y))
        setup_items = remaining[:3]
        finisher_item = remaining[3]
        
        adjacents = self._get_adjacent_cells(target.grid_x, target.grid_y)
        # Filter adjacents to avoid cells ABOVE the target (gy-1)
        adjacents = [(x, y) for x, y in adjacents if y >= target.grid_y]
        
        for i, setup_item in enumerate(setup_items):
            if i < len(adjacents):
                actions.append(Action(
                    type="swap",
                    item1=setup_item,
                    item2_grid=adjacents[i],
                    description=f"[SWAP] {setup_item.name} -> Adjacent {adjacents[i]}"
                ))
                
        if adjacents and len(setup_items) > 0:
            actions.append(Action(
                type="merge",
                item1=finisher_item,
                item2_grid=adjacents[0], # The first setup item's grid cell
                description=f"[MERGE] {finisher_item.name} -> Target {target.name} (via setup at {adjacents[0]})"
            ))
        else:
            actions.append(Action(
                type="merge",
                item1=finisher_item,
                item2_grid=(target.grid_x, target.grid_y),
                description=f"[MERGE] {finisher_item.name} -> Target {target.name}"
            ))
        
        return actions

    def _get_adjacent_cells(self, gx: int, gy: int) -> List[Tuple[int, int]]:
        cells = [
            (gx-1, gy-1), (gx, gy-1), (gx+1, gy-1),
            (gx-1, gy),                 (gx+1, gy),
            (gx-1, gy+1), (gx, gy+1), (gx+1, gy+1)
        ]
        return [(x, y) for x, y in cells if x >= 0 and y >= 0]

    def _calculate_3_merge(self, items: List[Item]) -> List[Action]:
        actions = []
        target = items[0] # A
        item_B = items[1] # B
        item_C = items[2] # C

        # We want to place B adjacent to A, then drag C onto B
        adjacents = self._get_adjacent_cells(target.grid_x, target.grid_y)
        # Filter adjacents to avoid cells ABOVE the target (gy-1)
        adjacents = [(x, y) for x, y in adjacents if y >= target.grid_y]
        
        if adjacents:
            # Swap B into the adjacent cell
            target_adjacent = adjacents[0]
            actions.append(Action(
                type="swap",
                item1=item_B,
                item2_grid=target_adjacent,
                description=f"[SWAP] {item_B.name} (B) -> Beside {target.name} (A) at {target_adjacent}"
            ))

            # Drag C onto B's new location (target_adjacent)
            actions.append(Action(
                type="merge",
                item1=item_C,
                item2_grid=target_adjacent,
                description=f"[3-MERGE] {item_C.name} (C) -> onto {item_B.name} (B) at {target_adjacent}"
            ))
        else:
            # Fallback if no adjacents found (should rarely happen unless at extreme edge)
            for item in [item_B, item_C]:
                actions.append(Action(
                    type="merge",
                    item1=item,
                    item2_grid=(target.grid_x, target.grid_y),
                    description=f"[3-MERGE] {item.name} -> {target.name}"
                ))

        return actions

    def _deadlock_breaker(self, items: List[Item]) -> List[Action]:
        if len(items) >= 2:
            return [Action(
                type="swap",
                item1=items[0],
                item2_grid=(items[1].grid_x, items[1].grid_y),
                description="[DEADLOCK] Board Shuffle"
            )]
        return []