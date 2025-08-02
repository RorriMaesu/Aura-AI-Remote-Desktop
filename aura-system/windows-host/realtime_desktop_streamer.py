#!/usr/bin/env python3
"""
Real-Time Desktop Streaming Server
Captures Windows 11 desktop and streams to mobile clients with intelligent adaptation
"""

import asyncio
import websockets
import json
import base64
import threading
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pyautogui
import win32gui
import win32process
import psutil
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
import logging
from dataclasses import dataclass
from enum import Enum

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class StreamQuality(Enum):
    """Video stream quality levels"""
    LOW = "low"      # 720p, 15fps, high compression
    MEDIUM = "medium" # 1080p, 30fps, medium compression  
    HIGH = "high"    # 1440p, 60fps, low compression
    AUTO = "auto"    # Adaptive based on network/device

class ApplicationType(Enum):
    """Detected application types for context-aware adaptation"""
    TEXT_EDITOR = "text_editor"
    WEB_BROWSER = "web_browser"
    FILE_MANAGER = "file_manager"  
    MEDIA_PLAYER = "media_player"
    OFFICE_SUITE = "office_suite"
    TERMINAL = "terminal"
    UNKNOWN = "unknown"

@dataclass
class WindowInfo:
    """Information about a desktop window"""
    hwnd: int
    title: str
    class_name: str
    process_name: str
    rect: Tuple[int, int, int, int]  # (left, top, right, bottom)
    is_active: bool
    app_type: ApplicationType

@dataclass
class MobileAdaptation:
    """Mobile adaptation configuration for a specific context"""
    zoom_level: float
    focus_area: Tuple[int, int, int, int]  # (x, y, width, height)
    ui_overlays: List[str]
    interaction_mode: str
    virtual_controls: Dict[str, Any]

class ApplicationContextDetector:
    """Detects and analyzes application context for mobile optimization"""
    
    def __init__(self):
        self.known_applications = {
            'notepad.exe': ApplicationType.TEXT_EDITOR,
            'code.exe': ApplicationType.TEXT_EDITOR,
            'chrome.exe': ApplicationType.WEB_BROWSER,
            'msedge.exe': ApplicationType.WEB_BROWSER,
            'explorer.exe': ApplicationType.FILE_MANAGER,
            'vlc.exe': ApplicationType.MEDIA_PLAYER,
            'winword.exe': ApplicationType.OFFICE_SUITE,
            'excel.exe': ApplicationType.OFFICE_SUITE,
            'powershell.exe': ApplicationType.TERMINAL,
            'cmd.exe': ApplicationType.TERMINAL,
        }
    
    def get_active_window_info(self) -> WindowInfo:
        """Get information about the currently active window"""
        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return self._create_unknown_window()
            
            title = win32gui.GetWindowText(hwnd)
            class_name = win32gui.GetClassName(hwnd)
            rect = win32gui.GetWindowRect(hwnd)
            
            # Get process information
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                process = psutil.Process(pid)
                process_name = process.name().lower()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                process_name = "unknown.exe"
            
            app_type = self.known_applications.get(process_name, ApplicationType.UNKNOWN)
            
            return WindowInfo(
                hwnd=hwnd,
                title=title,
                class_name=class_name,
                process_name=process_name,
                rect=rect,
                is_active=True,
                app_type=app_type
            )
            
        except Exception as e:
            logger.error(f"Failed to get active window info: {e}")
            return self._create_unknown_window()
    
    def _create_unknown_window(self) -> WindowInfo:
        """Create a default unknown window info"""
        screen_width, screen_height = pyautogui.size()
        return WindowInfo(
            hwnd=0,
            title="Desktop",
            class_name="Desktop",
            process_name="dwm.exe",
            rect=(0, 0, screen_width, screen_height),
            is_active=True,
            app_type=ApplicationType.UNKNOWN
        )

class MobileUIAdapter:
    """Adapts Windows UI for mobile interaction"""
    
    def __init__(self):
        self.screen_width, self.screen_height = pyautogui.size()
        self.mobile_width = 393  # iPhone 14 Pro width as reference
        self.mobile_height = 852  # iPhone 14 Pro height as reference
        
        # Load font for overlays
        try:
            self.font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
            self.small_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
        except:
            self.font = ImageFont.load_default()
            self.small_font = ImageFont.load_default()
    
    def adapt_for_mobile(self, screenshot: Image.Image, window_info: WindowInfo) -> Tuple[Image.Image, MobileAdaptation]:
        """Adapt screenshot for mobile viewing based on application context"""
        
        adaptation = self._get_adaptation_config(window_info)
        adapted_image = self._apply_mobile_adaptation(screenshot, adaptation, window_info)
        
        return adapted_image, adaptation
    
    def _get_adaptation_config(self, window_info: WindowInfo) -> MobileAdaptation:
        """Get mobile adaptation configuration based on application type"""
        
        if window_info.app_type == ApplicationType.TEXT_EDITOR:
            return MobileAdaptation(
                zoom_level=1.5,
                focus_area=window_info.rect,
                ui_overlays=['text_toolbar', 'cursor_helper'],
                interaction_mode='text_editing',
                virtual_controls={'keyboard': True, 'text_selection': True}
            )
        
        elif window_info.app_type == ApplicationType.WEB_BROWSER:
            return MobileAdaptation(
                zoom_level=1.2,
                focus_area=self._get_browser_content_area(window_info),
                ui_overlays=['navigation_bar', 'zoom_controls'],
                interaction_mode='web_browsing',
                virtual_controls={'scroll': True, 'zoom': True, 'tap_to_click': True}
            )
        
        elif window_info.app_type == ApplicationType.FILE_MANAGER:
            return MobileAdaptation(
                zoom_level=1.3,
                focus_area=window_info.rect,
                ui_overlays=['file_actions', 'navigation_breadcrumb'],
                interaction_mode='file_management',
                virtual_controls={'drag_drop': True, 'multi_select': True}
            )
        
        elif window_info.app_type == ApplicationType.OFFICE_SUITE:
            return MobileAdaptation(
                zoom_level=1.4,
                focus_area=self._get_office_document_area(window_info),
                ui_overlays=['office_toolbar', 'zoom_controls'],
                interaction_mode='document_editing',
                virtual_controls={'keyboard': True, 'formatting': True}
            )
        
        else:
            # Default adaptation for unknown applications
            return MobileAdaptation(
                zoom_level=1.0,
                focus_area=(0, 0, self.screen_width, self.screen_height),
                ui_overlays=['basic_controls'],
                interaction_mode='general',
                virtual_controls={'tap_to_click': True}
            )
    
    def _apply_mobile_adaptation(self, screenshot: Image.Image, adaptation: MobileAdaptation, window_info: WindowInfo) -> Image.Image:
        """Apply mobile-specific adaptations to the screenshot"""
        
        # Step 1: Crop to focus area if specified
        if adaptation.focus_area != (0, 0, self.screen_width, self.screen_height):
            left, top, right, bottom = adaptation.focus_area
            screenshot = screenshot.crop((left, top, right, bottom))
        
        # Step 2: Apply zoom
        if adaptation.zoom_level != 1.0:
            new_width = int(screenshot.width * adaptation.zoom_level)
            new_height = int(screenshot.height * adaptation.zoom_level)
            screenshot = screenshot.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Step 3: Resize to mobile viewport while maintaining aspect ratio
        mobile_image = self._resize_for_mobile(screenshot)
        
        # Step 4: Add mobile-specific UI overlays
        mobile_image = self._add_ui_overlays(mobile_image, adaptation, window_info)
        
        return mobile_image
    
    def _resize_for_mobile(self, image: Image.Image) -> Image.Image:
        """Resize image to fit mobile screen while maintaining aspect ratio"""
        
        # Calculate scaling to fit mobile screen
        scale_x = self.mobile_width / image.width
        scale_y = self.mobile_height / image.height
        scale = min(scale_x, scale_y)
        
        # Resize image
        new_width = int(image.width * scale)
        new_height = int(image.height * scale)
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Create mobile-sized canvas with black background
        mobile_canvas = Image.new('RGB', (self.mobile_width, self.mobile_height), (0, 0, 0))
        
        # Center the resized image on the canvas
        offset_x = (self.mobile_width - new_width) // 2
        offset_y = (self.mobile_height - new_height) // 2
        mobile_canvas.paste(resized, (offset_x, offset_y))
        
        return mobile_canvas
    
    def _add_ui_overlays(self, image: Image.Image, adaptation: MobileAdaptation, window_info: WindowInfo) -> Image.Image:
        """Add mobile-specific UI overlays"""
        
        draw = ImageDraw.Draw(image)
        
        # Add context-aware overlays
        for overlay_type in adaptation.ui_overlays:
            if overlay_type == 'text_toolbar':
                self._draw_text_toolbar(draw, image.size)
            elif overlay_type == 'navigation_bar':
                self._draw_navigation_bar(draw, image.size, window_info)
            elif overlay_type == 'zoom_controls':
                self._draw_zoom_controls(draw, image.size)
            elif overlay_type == 'file_actions':
                self._draw_file_actions(draw, image.size)
            elif overlay_type == 'basic_controls':
                self._draw_basic_controls(draw, image.size)
        
        return image
    
    def _draw_text_toolbar(self, draw: ImageDraw.Draw, size: Tuple[int, int]):
        """Draw text editing toolbar overlay"""
        width, height = size
        toolbar_height = 60
        
        # Semi-transparent toolbar background
        draw.rectangle([(0, height - toolbar_height), (width, height)], 
                      fill=(30, 30, 30, 180))
        
        # Text editing buttons
        buttons = ['📝', '✂️', '📋', '⌨️', '🔍']
        button_width = width // len(buttons)
        
        for i, button in enumerate(buttons):
            x = i * button_width + button_width // 2
            y = height - toolbar_height // 2
            draw.text((x - 15, y - 15), button, font=self.font, fill='white')
    
    def _draw_navigation_bar(self, draw: ImageDraw.Draw, size: Tuple[int, int], window_info: WindowInfo):
        """Draw navigation bar overlay for browsers"""
        width, _ = size
        nav_height = 50
        
        # Navigation bar background
        draw.rectangle([(0, 0), (width, nav_height)], fill=(40, 40, 40, 200))
        
        # App title/URL
        title = window_info.title[:30] + "..." if len(window_info.title) > 30 else window_info.title
        draw.text((10, 15), title, font=self.small_font, fill='white')
        
        # Navigation buttons
        draw.text((width - 100, 15), "← → ⌂", font=self.font, fill='white')
    
    def _draw_zoom_controls(self, draw: ImageDraw.Draw, size: Tuple[int, int]):
        """Draw zoom controls overlay"""
        width, height = size
        
        # Zoom buttons
        draw.ellipse([(width - 60, height - 120), (width - 20, height - 80)], 
                    fill=(50, 50, 50, 180))
        draw.text((width - 45, height - 105), "+", font=self.font, fill='white')
        
        draw.ellipse([(width - 60, height - 70), (width - 20, height - 30)], 
                    fill=(50, 50, 50, 180))
        draw.text((width - 45, height - 55), "−", font=self.font, fill='white')
    
    def _draw_file_actions(self, draw: ImageDraw.Draw, size: Tuple[int, int]):
        """Draw file management actions overlay"""
        width, height = size
        
        # Quick action buttons
        actions = ['📂', '📄', '✂️', '📋', '🗑️']
        button_size = 50
        spacing = 10
        start_x = width - (len(actions) * (button_size + spacing))
        
        for i, action in enumerate(actions):
            x = start_x + i * (button_size + spacing)
            y = 20
            
            # Button background
            draw.ellipse([(x, y), (x + button_size, y + button_size)], 
                        fill=(60, 60, 60, 180))
            
            # Action icon
            draw.text((x + 15, y + 12), action, font=self.font, fill='white')
    
    def _draw_basic_controls(self, draw: ImageDraw.Draw, size: Tuple[int, int]):
        """Draw basic interaction controls"""
        width, height = size
        
        # Help indicator
        draw.text((10, 10), "👆 Tap to click", font=self.small_font, 
                 fill=(200, 200, 200, 180))
    
    def _get_browser_content_area(self, window_info: WindowInfo) -> Tuple[int, int, int, int]:
        """Estimate browser content area excluding toolbars"""
        left, top, right, bottom = window_info.rect
        # Assume 100px for browser chrome (address bar, bookmarks, etc.)
        return (left, top + 100, right, bottom)
    
    def _get_office_document_area(self, window_info: WindowInfo) -> Tuple[int, int, int, int]:
        """Estimate Office document area excluding ribbons/toolbars"""
        left, top, right, bottom = window_info.rect
        # Assume 150px for Office ribbon and toolbars
        return (left, top + 150, right, bottom)

class DesktopStreamer:
    """Main desktop streaming server with SocketIO integration"""
    
    def __init__(self, quality: StreamQuality = StreamQuality.AUTO, frame_rate: int = 30, agent=None, frame_callback=None):
        self.stream_quality = quality
        self.frame_rate = frame_rate
        self.agent = agent
        self.frame_callback = frame_callback
        self.compression_quality = self._get_compression_quality(quality)
        self.is_streaming = False
        
        # Initialize components
        self.context_detector = ApplicationContextDetector()
        self.mobile_adapter = MobileUIAdapter()
        
        # Streaming thread
        self.stream_thread = None
        self.stop_streaming = threading.Event()
        
        logger.info(f"✅ Desktop Streamer initialized with {quality.value} quality at {frame_rate}fps")
    
    def _get_compression_quality(self, quality: StreamQuality) -> int:
        """Get JPEG compression quality based on stream quality"""
        quality_map = {
            StreamQuality.LOW: 60,
            StreamQuality.MEDIUM: 75,
            StreamQuality.HIGH: 90,
            StreamQuality.AUTO: 80
        }
        return quality_map.get(quality, 80)
    
    def start(self):
        """Start the streaming process"""
        if self.is_streaming:
            logger.warning("⚠️ Streaming already active")
            return
        
        logger.info("🚀 Starting desktop streaming...")
        self.is_streaming = True
        self.stop_streaming.clear()
        
        # Start streaming thread
        self.stream_thread = threading.Thread(target=self._streaming_loop, daemon=True)
        self.stream_thread.start()
        
        logger.info("🎥 Desktop streaming started!")
    
    def stop(self):
        """Stop the streaming process"""
        if not self.is_streaming:
            logger.warning("⚠️ Streaming not active")
            return
        
        logger.info("🛑 Stopping desktop streaming...")
        self.is_streaming = False
        self.stop_streaming.set()
        
        if self.stream_thread and self.stream_thread.is_alive():
            self.stream_thread.join(timeout=2.0)
        
        logger.info("🎥 Desktop streaming stopped!")
    
    def _streaming_loop(self):
        """Main streaming loop that captures and sends frames"""
        frame_interval = 1.0 / self.frame_rate
        frame_count = 0
        
        logger.info(f"🔧 DEBUG: Starting streaming loop with {self.frame_rate}fps ({frame_interval:.3f}s interval)")
        
        while self.is_streaming and not self.stop_streaming.is_set():
            try:
                start_time = time.time()
                frame_count += 1
                
                if frame_count % 10 == 1:  # Log every 10th frame
                    logger.info(f"🔧 DEBUG: Processing frame #{frame_count}")
                
                # Capture desktop
                screenshot = pyautogui.screenshot()
                if frame_count % 10 == 1:
                    logger.info(f"🔧 DEBUG: Screenshot captured: {screenshot.size}")
                
                # Detect application context
                window_info = self.context_detector.get_active_window_info()
                if frame_count % 10 == 1:
                    logger.info(f"🔧 DEBUG: Active window: {window_info.title}")
                
                # Adapt for mobile
                mobile_screenshot, adaptation = self.mobile_adapter.adapt_for_mobile(
                    screenshot, window_info
                )
                if frame_count % 10 == 1:
                    logger.info(f"🔧 DEBUG: Mobile adaptation: {mobile_screenshot.size}, zoom: {adaptation.zoom_level}")
                
                # Compress and encode
                frame_data = self._encode_frame(mobile_screenshot)
                if frame_count % 10 == 1:
                    logger.info(f"🔧 DEBUG: Encoded frame size: {len(frame_data)} characters")
                
                # Create frame message
                message = {
                    'type': 'frame',
                    'timestamp': datetime.now().isoformat(),
                    'image': frame_data,
                    'window_info': {
                        'title': window_info.title,
                        'app_type': window_info.app_type.value,
                        'process': window_info.process_name
                    },
                    'adaptation': {
                        'zoom_level': adaptation.zoom_level,
                        'interaction_mode': adaptation.interaction_mode,
                        'ui_overlays': adaptation.ui_overlays
                    },
                    'quality': self.stream_quality.value,
                    'fps': self.frame_rate,
                    'frame_number': frame_count
                }
                
                # Send via callback if available
                if self.frame_callback:
                    if frame_count % 10 == 1:
                        logger.info("🔧 DEBUG: Sending frame via callback")
                    self.frame_callback(message)
                else:
                    if frame_count % 10 == 1:
                        logger.warning("🔧 DEBUG: No frame callback available!")
                
                # Maintain frame rate
                elapsed = time.time() - start_time
                sleep_time = max(0, frame_interval - elapsed)
                time.sleep(sleep_time)
                
                if frame_count % 10 == 1:
                    logger.info(f"🔧 DEBUG: Frame processing time: {elapsed:.3f}s, sleep: {sleep_time:.3f}s")
                
            except Exception as e:
                logger.error(f"❌ Streaming error: {e}")
                import traceback
                logger.error(f"🔧 DEBUG: Full traceback: {traceback.format_exc()}")
                time.sleep(0.1)  # Brief pause on error
        
        logger.info(f"🔧 DEBUG: Streaming loop ended. Total frames processed: {frame_count}")
    def _encode_frame(self, image: Image.Image) -> str:
        """Encode frame for transmission"""
        import io
        
        # Convert to bytes
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG', quality=self.compression_quality, optimize=True)
        
        # Encode to base64
        frame_bytes = buffer.getvalue()
        return base64.b64encode(frame_bytes).decode('utf-8')

def main():
    """Main entry point"""
    print("🖥️ Real-Time Desktop Streaming Server")
    print("=" * 50)
    print("Features:")
    print("• Real-time desktop capture and streaming")
    print("• Mobile UI adaptation")
    print("• Application-specific optimizations")
    print("• Context-aware overlays")
    print("• WebSocket-based streaming")
    print("=" * 50)
    
    # Create and start streamer
    streamer = DesktopStreamer(port=8765)
    
    try:
        streamer.start_server()
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")

if __name__ == "__main__":
    main()
