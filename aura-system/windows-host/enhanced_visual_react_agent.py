#!/usr/bin/env python3
"""
Enhanced ReAct Agent with Visual Feedback
Integrates the visual desktop system with the existing ReAct framework
"""

import os
import json
import time
import logging
import google.generativeai as genai
from datetime import datetime
from typing import Dict, List, Any, Optional
import pyautogui
from dataclasses import dataclass

# Import our visual components
from visual_desktop_system import GridCoordinateMapper, ScreenshotEnhancer, VisualActionExecutor
from gemini_vision_integration import GeminiVisionAnalyzer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class VisualReActStep:
    """A single step in the Visual ReAct loop"""
    thought: str
    action: Dict[str, Any]
    observation: str
    screenshot_path: str
    visual_analysis: Dict[str, Any]
    timestamp: str
    step_number: int

class EnhancedVisualReActAgent:
    """
    Enhanced ReAct Agent that combines text-based reasoning with visual feedback
    Falls back to visual analysis when standard actions fail
    """
    
    def __init__(self, api_key: str = None):
        # Initialize Gemini API
        if api_key:
            genai.configure(api_key=api_key)
        else:
            api_key = os.getenv('GEMINI_API_KEY')
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found")
            genai.configure(api_key=api_key)
        
        # Initialize text-based model for reasoning
        self.text_model = genai.GenerativeModel('gemini-2.5-flash')
        
        # Get screen dimensions and initialize visual components
        screen_size = pyautogui.size()
        self.grid_mapper = GridCoordinateMapper(screen_size.width, screen_size.height)
        self.screenshot_enhancer = ScreenshotEnhancer(self.grid_mapper)
        self.action_executor = VisualActionExecutor(self.grid_mapper)
        self.vision_analyzer = GeminiVisionAnalyzer(api_key)
        
        # Traditional action space (from original ReAct agent)
        self.traditional_actions = {
            "click": self._click_action,
            "type": self._type_action,
            "hotkey": self._hotkey_action,
            "screenshot": self._screenshot_action,
            "open_application": self._open_application_action,
            "execute_command": self._execute_command_action,
            "wait": self._wait_action,
            "finish": self._finish_action
        }
        
        # Visual action space
        self.visual_actions = {
            "click_grid": self._visual_click_grid,
            "type_at_grid": self._visual_type_at_grid,
            "drag_grid_to_grid": self._visual_drag_grid,
            "visual_screenshot": self._visual_screenshot,
            "analyze_screen": self._analyze_screen
        }
        
        # Combined action space
        self.action_space = {**self.traditional_actions, **self.visual_actions}
        
        # ReAct loop state
        self.current_goal = ""
        self.step_history: List[VisualReActStep] = []
        self.max_steps = 20
        self.visual_mode = False  # Start with traditional mode
        
        logger.info("✅ Enhanced Visual ReAct Agent initialized")
    
    def execute_goal(self, goal: str, prefer_visual: bool = False) -> Dict[str, Any]:
        """
        Execute a goal using enhanced ReAct with visual feedback capabilities
        
        Args:
            goal: High-level user goal
            prefer_visual: Start with visual mode if True
            
        Returns:
            Dict with execution results and visual analysis data
        """
        logger.info(f"🎯 Starting Enhanced ReAct execution: {goal}")
        
        self.current_goal = goal
        self.step_history = []
        self.visual_mode = prefer_visual
        
        step_number = 0
        completed = False
        final_result = None
        execution_error = None
        visual_fallback_used = False
        
        try:
            while step_number < self.max_steps and not completed:
                step_number += 1
                logger.info(f"🔄 Enhanced ReAct Step {step_number} ({'Visual' if self.visual_mode else 'Traditional'} Mode)")
                
                # Take screenshot for context (always useful)
                screenshot_path, screenshot_image = self.screenshot_enhancer.take_enhanced_screenshot("grid")
                
                # REASON: Generate thought and action
                if self.visual_mode:
                    thought, action, visual_analysis = self._visual_reason_step(screenshot_path)
                else:
                    thought, action = self._traditional_reason_step()
                    visual_analysis = {"mode": "traditional", "screenshot": screenshot_path}
                
                logger.info(f"💭 Thought: {thought}")
                logger.info(f"🎬 Action: {action}")
                
                # ACT: Execute the action
                observation = self._act_step(action)
                
                logger.info(f"👀 Observation: {observation}")
                
                # Record the step
                react_step = VisualReActStep(
                    thought=thought,
                    action=action,
                    observation=observation,
                    screenshot_path=screenshot_path,
                    visual_analysis=visual_analysis,
                    timestamp=datetime.now().isoformat(),
                    step_number=step_number
                )
                self.step_history.append(react_step)
                
                # Check if we're done
                if action.get("tool") == "finish":
                    completed = True
                    final_result = action.get("result", "Task completed")
                
                # Check if we should switch to visual mode (if action failed and we're not already visual)
                if not self.visual_mode and ("❌" in observation or "failed" in observation.lower()):
                    logger.info("🔄 Switching to visual mode due to action failure")
                    self.visual_mode = True
                    visual_fallback_used = True
                
                # Check for reasoning failures
                if self._detect_reasoning_failure():
                    if not self.visual_mode:
                        logger.info("🔄 Switching to visual mode due to reasoning failure")
                        self.visual_mode = True
                        visual_fallback_used = True
                    else:
                        logger.warning("⚠️ Reasoning failure in visual mode - may need to stop")
                        execution_error = "reasoning_failure_visual_mode"
                        break
                
                # Small delay between steps
                time.sleep(0.5)
                
        except Exception as e:
            logger.error(f"❌ Enhanced execution failed: {e}")
            execution_error = f"execution_error: {str(e)}"
            completed = False
        
        return {
            "success": completed,
            "goal": goal,
            "framework": "Enhanced ReAct with Visual Feedback",
            "visual_fallback_used": visual_fallback_used,
            "final_mode": "Visual" if self.visual_mode else "Traditional",
            "steps_taken": step_number,
            "step_history": [
                {
                    "step": step.step_number,
                    "thought": step.thought,
                    "action": step.action,
                    "observation": step.observation,
                    "screenshot": step.screenshot_path,
                    "visual_analysis": step.visual_analysis,
                    "timestamp": step.timestamp
                }
                for step in self.step_history
            ],
            "final_result": final_result,
            "completed": completed,
            "execution_error": execution_error
        }
    
    def _traditional_reason_step(self) -> tuple[str, Dict[str, Any]]:
        """Traditional text-based reasoning (from original ReAct agent)"""
        
        # Build context from step history
        context = f"GOAL: {self.current_goal}\\n\\n"
        
        if self.step_history:
            context += "PREVIOUS STEPS:\\n"
            for step in self.step_history[-3:]:  # Last 3 steps for context
                context += f"Step {step.step_number}:\\n"
                context += f"  Thought: {step.thought}\\n"
                context += f"  Action: {step.action}\\n"
                context += f"  Observation: {step.observation}\\n\\n"
        
        # Create traditional reasoning prompt
        system_prompt = f"""You are an expert Windows desktop automation agent using the Enhanced ReAct framework.

GOAL: {self.current_goal}

CURRENT CONTEXT:
{context}

AVAILABLE ACTIONS (Traditional Mode):
1. "click" - Click at coordinates: {{"tool": "click", "x": 100, "y": 200}}
2. "type" - Type text: {{"tool": "type", "text": "hello world"}}
3. "hotkey" - Press key combination: {{"tool": "hotkey", "keys": ["ctrl", "c"]}}
4. "screenshot" - Take screenshot: {{"tool": "screenshot"}}
5. "open_application" - Open app: {{"tool": "open_application", "app": "calc.exe"}}
6. "execute_command" - Run command: {{"tool": "execute_command", "command": "dir"}}
7. "wait" - Wait seconds: {{"tool": "wait", "seconds": 2}}
8. "finish" - Complete task: {{"tool": "finish", "result": "Task completed successfully"}}

VISUAL ACTIONS (Available if needed):
9. "click_grid" - Click grid cell: {{"tool": "click_grid", "grid": "B3"}}
10. "analyze_screen" - Analyze current screen: {{"tool": "analyze_screen"}}

You must respond in this EXACT JSON format:
{{
    "thought": "My reasoning about what to do next and why",
    "action": {{"tool": "action_name", "param1": "value1", "param2": "value2"}}
}}

Think step by step and choose the best action. If traditional actions are failing, consider using visual actions.

Respond with valid JSON only:"""

        try:
            response = self.text_model.generate_content(system_prompt)
            response_text = response.text.strip()
            
            # Parse JSON response
            if response_text.startswith("```json"):
                response_text = response_text[7:-3].strip()
            elif response_text.startswith("```"):
                response_text = response_text[3:-3].strip()
            
            parsed_response = json.loads(response_text)
            
            return parsed_response["thought"], parsed_response["action"]
            
        except Exception as e:
            logger.error(f"❌ Traditional reasoning failed: {e}")
            return f"Error in reasoning: {e}", {"tool": "analyze_screen"}
    
    def _visual_reason_step(self, screenshot_path: str) -> tuple[str, Dict[str, Any], Dict[str, Any]]:
        """Visual reasoning using Gemini Vision analysis"""
        
        try:
            # Use Gemini Vision to analyze the screenshot
            analysis = self.vision_analyzer.analyze_screenshot_for_action(
                screenshot_path, self.current_goal, self.grid_mapper
            )
            
            if analysis.get("success", False):
                thought = analysis.get("analysis", "Visual analysis completed")
                action = analysis.get("action", {"tool": "screenshot"})
                
                # Convert visual action format to ReAct action format
                if action.get("type") == "click_grid":
                    action = {"tool": "click_grid", "grid": action.get("target", "A1")}
                elif action.get("type") == "type_at_grid":
                    action = {"tool": "type_at_grid", "grid": action.get("target", "A1"), "text": action.get("text", "")}
                elif action.get("type") == "finish":
                    action = {"tool": "finish", "result": action.get("result", "Task completed")}
                
                return thought, action, analysis
            else:
                return "Visual analysis failed", {"tool": "screenshot"}, analysis
                
        except Exception as e:
            logger.error(f"❌ Visual reasoning failed: {e}")
            return f"Visual reasoning error: {e}", {"tool": "screenshot"}, {"error": str(e)}
    
    def _act_step(self, action: Dict[str, Any]) -> str:
        """Execute action using appropriate method (traditional or visual)"""
        tool_name = action.get("tool", "unknown")
        
        if tool_name not in self.action_space:
            return f"❌ Unknown tool: {tool_name}"
        
        try:
            result = self.action_space[tool_name](action)
            return f"✅ {tool_name}: {result}"
        except Exception as e:
            return f"❌ {tool_name} failed: {str(e)}"
    
    # Visual action implementations
    def _visual_click_grid(self, action: Dict[str, Any]) -> str:
        """Click at grid position using visual system"""
        grid_ref = action.get("grid", "A1")
        result = self.action_executor.click_grid(grid_ref)
        return result.get("message", f"Clicked grid {grid_ref}")
    
    def _visual_type_at_grid(self, action: Dict[str, Any]) -> str:
        """Type at grid position using visual system"""
        grid_ref = action.get("grid", "A1")
        text = action.get("text", "")
        result = self.action_executor.type_at_grid(grid_ref, text)
        return result.get("message", f"Typed '{text}' at grid {grid_ref}")
    
    def _visual_drag_grid(self, action: Dict[str, Any]) -> str:
        """Drag between grid positions"""
        from_grid = action.get("from", "A1")
        to_grid = action.get("to", "B2")
        result = self.action_executor.drag_grid_to_grid(from_grid, to_grid)
        return result.get("message", f"Dragged from {from_grid} to {to_grid}")
    
    def _visual_screenshot(self, action: Dict[str, Any]) -> str:
        """Take enhanced screenshot"""
        screenshot_path, _ = self.screenshot_enhancer.take_enhanced_screenshot("grid")
        return f"Enhanced screenshot saved: {screenshot_path}"
    
    def _analyze_screen(self, action: Dict[str, Any]) -> str:
        """Analyze current screen with Gemini Vision"""
        try:
            screenshot_path, _ = self.screenshot_enhancer.take_enhanced_screenshot("grid")
            analysis = self.vision_analyzer.analyze_screenshot_for_action(
                screenshot_path, self.current_goal, self.grid_mapper
            )
            
            if analysis.get("success", False):
                elements = analysis.get("visible_elements", [])
                target = analysis.get("target_element", "No specific target identified")
                return f"Screen analysis: Found {len(elements)} elements. Target: {target}"
            else:
                return f"Screen analysis failed: {analysis.get('error', 'Unknown error')}"
                
        except Exception as e:
            return f"Screen analysis error: {str(e)}"
    
    # Traditional action implementations (from original agent)
    def _click_action(self, action: Dict[str, Any]) -> str:
        """Traditional click at pixel coordinates"""
        x = action.get("x", 0)
        y = action.get("y", 0)
        pyautogui.click(x, y)
        return f"Clicked at ({x}, {y})"
    
    def _type_action(self, action: Dict[str, Any]) -> str:
        """Traditional type text"""
        text = action.get("text", "")
        pyautogui.typewrite(text)
        return f"Typed: '{text}'"
    
    def _hotkey_action(self, action: Dict[str, Any]) -> str:
        """Traditional hotkey press"""
        keys = action.get("keys", [])
        if keys:
            pyautogui.hotkey(*keys)
            return f"Pressed: {'+'.join(keys)}"
        return "No keys specified"
    
    def _screenshot_action(self, action: Dict[str, Any]) -> str:
        """Traditional screenshot"""
        screenshot = pyautogui.screenshot()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.png"
        screenshot.save(filename)
        return f"Screenshot saved: {filename}"
    
    def _open_application_action(self, action: Dict[str, Any]) -> str:
        """Traditional open application"""
        app = action.get("app", "")
        if not app:
            return "No application specified"
        
        try:
            pyautogui.hotkey('win', 'r')
            time.sleep(0.5)
            pyautogui.typewrite(app)
            pyautogui.press('enter')
            return f"Opened application: {app}"
        except Exception as e:
            return f"Failed to open {app}: {str(e)}"
    
    def _execute_command_action(self, action: Dict[str, Any]) -> str:
        """Traditional execute command"""
        command = action.get("command", "")
        if not command:
            return "No command specified"
        
        try:
            import subprocess
            result = subprocess.run(
                command, 
                shell=True, 
                capture_output=True, 
                text=True, 
                timeout=10
            )
            if result.returncode == 0:
                return f"Command output: {result.stdout.strip()}"
            else:
                return f"Command failed: {result.stderr.strip()}"
        except Exception as e:
            return f"Command execution failed: {str(e)}"
    
    def _wait_action(self, action: Dict[str, Any]) -> str:
        """Traditional wait"""
        seconds = action.get("seconds", 1)
        time.sleep(seconds)
        return f"Waited {seconds} seconds"
    
    def _finish_action(self, action: Dict[str, Any]) -> str:
        """Traditional finish"""
        result = action.get("result", "Task completed")
        return f"Task finished: {result}"
    
    def _detect_reasoning_failure(self) -> bool:
        """Detect if reasoning is failing (simplified version)"""
        if len(self.step_history) < 3:
            return False
        
        recent_steps = self.step_history[-3:]
        
        # Check for repetitive actions
        actions = [step.action.get("tool") for step in recent_steps]
        if len(set(actions)) == 1 and actions[0] not in ["finish", "wait"]:
            return True
        
        # Check for multiple failures
        failed_actions = sum(1 for step in recent_steps 
                           if "❌" in step.observation or "failed" in step.observation.lower())
        
        return failed_actions >= 2

# Test the enhanced agent
if __name__ == "__main__":
    print("🧠 Testing Enhanced Visual ReAct Agent")
    print("=" * 60)
    
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not found in environment")
        exit(1)
    
    try:
        agent = EnhancedVisualReActAgent(api_key)
        
        # Test with a goal that might need visual feedback
        result = agent.execute_goal("Open calculator and take a screenshot", prefer_visual=False)
        
        print("\\n🎯 ENHANCED EXECUTION RESULT:")
        print(f"Success: {result['success']}")
        print(f"Framework: {result['framework']}")
        print(f"Visual Fallback Used: {result['visual_fallback_used']}")
        print(f"Final Mode: {result['final_mode']}")
        print(f"Steps taken: {result['steps_taken']}")
        print(f"Final result: {result['final_result']}")
        
        print("\\n📊 ENHANCED STEP HISTORY:")
        for step in result['step_history']:
            print(f"\\nStep {step['step']}:")
            print(f"  Thought: {step['thought'][:100]}...")
            print(f"  Action: {step['action']}")
            print(f"  Result: {step['observation'][:100]}...")
            print(f"  Screenshot: {step['screenshot']}")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
