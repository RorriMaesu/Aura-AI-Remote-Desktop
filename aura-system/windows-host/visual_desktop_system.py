#!/usr/bin/env python3
"""
Visual Desktop Interaction System
Grid-based coordinate mapping and screenshot enhancement
"""

import cv2
import numpy as np
import pyautogui
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from typing import Tuple, List, Dict, Any
import os
import logging

logger = logging.getLogger(__name__)

class GridCoordinateMapper:
    """Converts between grid references (A1, B2, etc.) and pixel coordinates"""
    
    def __init__(self, screen_width: int = 1920, screen_height: int = 1080, grid_size: Tuple[int, int] = (8, 6)):
        self.width = screen_width
        self.height = screen_height
        self.cols, self.rows = grid_size
        self.cell_width = screen_width // self.cols
        self.cell_height = screen_height // self.rows
        
        logger.info(f"✅ Grid mapper initialized: {self.cols}x{self.rows} grid on {screen_width}x{screen_height} screen")
        logger.info(f"   Cell size: {self.cell_width}x{self.cell_height} pixels")
    
    def grid_to_pixels(self, grid_ref: str) -> Tuple[int, int]:
        """Convert grid reference like 'B3' to (x, y) pixel coordinates"""
        if len(grid_ref) < 2:
            raise ValueError(f"Invalid grid reference: {grid_ref}")
        
        col_char = grid_ref[0].upper()
        row_num = grid_ref[1:]
        
        if col_char < 'A' or col_char > chr(ord('A') + self.cols - 1):
            raise ValueError(f"Column {col_char} out of range A-{chr(ord('A') + self.cols - 1)}")
        
        try:
            row = int(row_num)
            if row < 1 or row > self.rows:
                raise ValueError(f"Row {row} out of range 1-{self.rows}")
        except ValueError:
            raise ValueError(f"Invalid row number: {row_num}")
        
        col = ord(col_char) - ord('A')
        row_idx = row - 1
        
        # Calculate center of grid cell
        x = col * self.cell_width + self.cell_width // 2
        y = row_idx * self.cell_height + self.cell_height // 2
        
        return (x, y)
    
    def pixels_to_grid(self, x: int, y: int) -> str:
        """Convert pixel coordinates to grid reference"""
        col = min(x // self.cell_width, self.cols - 1)
        row = min(y // self.cell_height, self.rows - 1)
        
        col_char = chr(ord('A') + col)
        row_num = row + 1
        
        return f"{col_char}{row_num}"
    
    def get_grid_bounds(self, grid_ref: str) -> Dict[str, int]:
        """Get the pixel bounds of a grid cell"""
        col_char = grid_ref[0].upper()
        row_num = int(grid_ref[1:])
        
        col = ord(col_char) - ord('A')
        row_idx = row_num - 1
        
        return {
            'left': col * self.cell_width,
            'top': row_idx * self.cell_height,
            'right': (col + 1) * self.cell_width,
            'bottom': (row_idx + 1) * self.cell_height,
            'width': self.cell_width,
            'height': self.cell_height
        }

class ScreenshotEnhancer:
    """Enhances screenshots with coordinate overlays and visual guides"""
    
    def __init__(self, grid_mapper: GridCoordinateMapper):
        self.grid_mapper = grid_mapper
        self.font_size = 24
        
        # Try to load a font, fallback to default if not available
        try:
            self.font = ImageFont.truetype("arial.ttf", self.font_size)
        except:
            try:
                self.font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", self.font_size)
            except:
                self.font = ImageFont.load_default()
                logger.warning("Using default font - labels may be small")
    
    def take_enhanced_screenshot(self, overlay_type: str = "grid") -> Tuple[str, Image.Image]:
        """Take screenshot and add coordinate overlays"""
        
        # Take base screenshot
        screenshot = pyautogui.screenshot()
        
        # Create enhanced version based on overlay type
        if overlay_type == "grid":
            enhanced = self.add_grid_overlay(screenshot)
        elif overlay_type == "coordinates":
            enhanced = self.add_coordinate_overlay(screenshot)
        elif overlay_type == "hybrid":
            enhanced = self.add_hybrid_overlay(screenshot)
        else:
            enhanced = screenshot
        
        # Save enhanced screenshot
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"enhanced_screenshot_{overlay_type}_{timestamp}.png"
        enhanced.save(filename)
        
        logger.info(f"📸 Enhanced screenshot saved: {filename}")
        return filename, enhanced
    
    def add_grid_overlay(self, screenshot: Image.Image) -> Image.Image:
        """Add grid lines and cell labels to screenshot"""
        enhanced = screenshot.copy()
        draw = ImageDraw.Draw(enhanced)
        
        # Grid colors
        grid_color = (255, 0, 0, 128)  # Semi-transparent red
        text_color = (255, 255, 255)  # White text
        text_bg_color = (0, 0, 0, 180)  # Semi-transparent black background
        
        # Draw vertical grid lines
        for col in range(self.grid_mapper.cols + 1):
            x = col * self.grid_mapper.cell_width
            draw.line([(x, 0), (x, self.grid_mapper.height)], fill=grid_color, width=2)
        
        # Draw horizontal grid lines
        for row in range(self.grid_mapper.rows + 1):
            y = row * self.grid_mapper.cell_height
            draw.line([(0, y), (self.grid_mapper.width, y)], fill=grid_color, width=2)
        
        # Add grid cell labels
        for col in range(self.grid_mapper.cols):
            for row in range(self.grid_mapper.rows):
                # Calculate label position (top-left of cell)
                x = col * self.grid_mapper.cell_width + 5
                y = row * self.grid_mapper.cell_height + 5
                
                # Create grid reference
                col_char = chr(ord('A') + col)
                row_num = row + 1
                label = f"{col_char}{row_num}"
                
                # Draw background rectangle for text
                text_bbox = draw.textbbox((x, y), label, font=self.font)
                draw.rectangle(text_bbox, fill=text_bg_color)
                
                # Draw text
                draw.text((x, y), label, fill=text_color, font=self.font)
        
        return enhanced
    
    def add_coordinate_overlay(self, screenshot: Image.Image) -> Image.Image:
        """Add pixel coordinate markers at key positions"""
        enhanced = screenshot.copy()
        draw = ImageDraw.Draw(enhanced)
        
        # Add coordinate markers at grid intersections
        marker_color = (0, 255, 0)  # Green
        text_color = (255, 255, 255)  # White
        
        for col in range(0, self.grid_mapper.cols + 1, 2):  # Every 2nd column
            for row in range(0, self.grid_mapper.rows + 1, 2):  # Every 2nd row
                x = col * self.grid_mapper.cell_width
                y = row * self.grid_mapper.cell_height
                
                # Draw crosshair marker
                marker_size = 10
                draw.line([(x - marker_size, y), (x + marker_size, y)], fill=marker_color, width=2)
                draw.line([(x, y - marker_size), (x, y + marker_size)], fill=marker_color, width=2)
                
                # Add coordinate text
                coord_text = f"({x},{y})"
                text_x = x + marker_size + 5
                text_y = y - marker_size
                draw.text((text_x, text_y), coord_text, fill=text_color, font=self.font)
        
        return enhanced
    
    def add_hybrid_overlay(self, screenshot: Image.Image) -> Image.Image:
        """Combine grid and coordinate overlays"""
        enhanced = self.add_grid_overlay(screenshot)
        
        # Add center crosshair
        draw = ImageDraw.Draw(enhanced)
        center_x = self.grid_mapper.width // 2
        center_y = self.grid_mapper.height // 2
        
        # Draw center marker
        center_color = (255, 255, 0)  # Yellow
        marker_size = 20
        draw.line([(center_x - marker_size, center_y), (center_x + marker_size, center_y)], 
                 fill=center_color, width=3)
        draw.line([(center_x, center_y - marker_size), (center_x, center_y + marker_size)], 
                 fill=center_color, width=3)
        
        # Add center coordinate label
        center_text = f"CENTER ({center_x},{center_y})"
        draw.text((center_x + 25, center_y - 10), center_text, fill=(255, 255, 255), font=self.font)
        
        return enhanced

class VisualActionExecutor:
    """Executes actions based on visual grid coordinates"""
    
    def __init__(self, grid_mapper: GridCoordinateMapper):
        self.grid_mapper = grid_mapper
        
        # Configure pyautogui for safety
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1  # Small pause between actions
        
        logger.info("✅ Visual Action Executor initialized")
    
    def click_grid(self, grid_ref: str) -> Dict[str, Any]:
        """Click at the center of a grid cell"""
        try:
            x, y = self.grid_mapper.grid_to_pixels(grid_ref)
            
            logger.info(f"🖱️ Clicking grid {grid_ref} at ({x}, {y})")
            pyautogui.click(x, y)
            
            return {
                "success": True,
                "action": "click_grid",
                "grid_ref": grid_ref,
                "coordinates": (x, y),
                "message": f"Clicked grid cell {grid_ref} at ({x}, {y})"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to click grid {grid_ref}: {e}")
            return {
                "success": False,
                "action": "click_grid",
                "grid_ref": grid_ref,
                "error": str(e)
            }
    
    def drag_grid_to_grid(self, from_grid: str, to_grid: str, duration: float = 0.5) -> Dict[str, Any]:
        """Drag from one grid cell to another"""
        try:
            from_x, from_y = self.grid_mapper.grid_to_pixels(from_grid)
            to_x, to_y = self.grid_mapper.grid_to_pixels(to_grid)
            
            logger.info(f"🖱️ Dragging from {from_grid} ({from_x}, {from_y}) to {to_grid} ({to_x}, {to_y})")
            pyautogui.drag(to_x - from_x, to_y - from_y, duration=duration, button='left')
            
            return {
                "success": True,
                "action": "drag_grid_to_grid", 
                "from_grid": from_grid,
                "to_grid": to_grid,
                "from_coordinates": (from_x, from_y),
                "to_coordinates": (to_x, to_y),
                "message": f"Dragged from {from_grid} to {to_grid}"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to drag from {from_grid} to {to_grid}: {e}")
            return {
                "success": False,
                "action": "drag_grid_to_grid",
                "from_grid": from_grid,
                "to_grid": to_grid,
                "error": str(e)
            }
    
    def type_at_grid(self, grid_ref: str, text: str) -> Dict[str, Any]:
        """Click at grid position and type text"""
        try:
            # First click at the position
            click_result = self.click_grid(grid_ref)
            if not click_result["success"]:
                return click_result
            
            # Small delay to ensure click is processed
            pyautogui.sleep(0.2)
            
            # Type the text
            logger.info(f"⌨️ Typing '{text}' at grid {grid_ref}")
            pyautogui.typewrite(text)
            
            return {
                "success": True,
                "action": "type_at_grid",
                "grid_ref": grid_ref,
                "text": text,
                "message": f"Typed '{text}' at grid {grid_ref}"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to type at grid {grid_ref}: {e}")
            return {
                "success": False,
                "action": "type_at_grid",
                "grid_ref": grid_ref,
                "text": text,
                "error": str(e)
            }

# Test the visual system
if __name__ == "__main__":
    print("🖼️ Testing Visual Desktop Interaction System")
    print("=" * 60)
    
    # Initialize components
    screen_size = pyautogui.size()
    print(f"Screen size detected: {screen_size}")
    
    grid_mapper = GridCoordinateMapper(screen_size.width, screen_size.height)
    enhancer = ScreenshotEnhancer(grid_mapper)
    executor = VisualActionExecutor(grid_mapper)
    
    # Test coordinate conversion
    print(f"\nTesting coordinate conversion:")
    test_grids = ["A1", "B2", "D4", "H6"]
    for grid in test_grids:
        try:
            x, y = grid_mapper.grid_to_pixels(grid)
            back_to_grid = grid_mapper.pixels_to_grid(x, y)
            print(f"  {grid} → ({x}, {y}) → {back_to_grid}")
        except Exception as e:
            print(f"  {grid} → ERROR: {e}")
    
    # Test screenshot enhancement
    print(f"\nTaking enhanced screenshots...")
    try:
        grid_file, _ = enhancer.take_enhanced_screenshot("grid")
        print(f"  Grid overlay: {grid_file}")
        
        coord_file, _ = enhancer.take_enhanced_screenshot("coordinates") 
        print(f"  Coordinate overlay: {coord_file}")
        
        hybrid_file, _ = enhancer.take_enhanced_screenshot("hybrid")
        print(f"  Hybrid overlay: {hybrid_file}")
        
    except Exception as e:
        print(f"  Screenshot error: {e}")
    
    print(f"\n✅ Visual system test completed!")
