#!/usr/bin/env python3
"""
Gemini Vision Integration for Visual Desktop Analysis
Analyzes enhanced screenshots and provides actionable insights
"""

import google.generativeai as genai
import json
import base64
from PIL import Image
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime
from visual_desktop_system import GridCoordinateMapper, ScreenshotEnhancer, VisualActionExecutor

logger = logging.getLogger(__name__)

class GeminiVisionAnalyzer:
    """Integrates Gemini Vision API for screenshot analysis and action planning"""
    
    def __init__(self, api_key: str = None):
        # Initialize Gemini API
        if api_key:
            genai.configure(api_key=api_key)
        else:
            import os
            api_key = os.getenv('GEMINI_API_KEY')
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found")
            genai.configure(api_key=api_key)
        
        # Use Gemini 2.5 Flash with vision capabilities
        self.model = genai.GenerativeModel('gemini-2.5-flash')
        
        logger.info("✅ Gemini Vision Analyzer initialized")
    
    def analyze_screenshot_for_action(self, screenshot_path: str, goal: str, grid_mapper: GridCoordinateMapper) -> Dict[str, Any]:
        """Analyze enhanced screenshot and determine the best action to take"""
        
        # Load the screenshot
        screenshot = Image.open(screenshot_path)
        
        # Create comprehensive analysis prompt
        prompt = self._create_vision_analysis_prompt(goal, grid_mapper)
        
        try:
            # Send to Gemini Vision
            response = self.model.generate_content([prompt, screenshot])
            response_text = response.text.strip()
            
            # Parse JSON response
            if response_text.startswith("```json"):
                response_text = response_text[7:-3].strip()
            elif response_text.startswith("```"):
                response_text = response_text[3:-3].strip()
            
            analysis = json.loads(response_text)
            
            # Validate the response
            analysis = self._validate_and_enhance_analysis(analysis, grid_mapper)
            
            logger.info(f"🧠 Vision analysis completed: {analysis.get('strategy', 'unknown')} strategy")
            return analysis
            
        except Exception as e:
            logger.error(f"❌ Vision analysis failed: {e}")
            return {
                "success": False,
                "error": f"Vision analysis failed: {str(e)}",
                "fallback_action": {"type": "take_screenshot", "reason": "Analysis failed, need fresh screenshot"}
            }
    
    def _create_vision_analysis_prompt(self, goal: str, grid_mapper: GridCoordinateMapper) -> str:
        """Create a comprehensive prompt for visual analysis"""
        
        return f"""You are an expert Windows desktop automation agent with vision capabilities. 
Analyze the provided screenshot with coordinate overlays to determine the best action for achieving the goal.

🎯 GOAL: {goal}

📊 COORDINATE SYSTEM:
- Grid cells are labeled A1 through {chr(ord('A') + grid_mapper.cols - 1)}{grid_mapper.rows}
- Screen resolution: {grid_mapper.width}x{grid_mapper.height}
- Grid size: {grid_mapper.cols} columns × {grid_mapper.rows} rows
- Each cell is {grid_mapper.cell_width}x{grid_mapper.cell_height} pixels

🎬 AVAILABLE ACTIONS:
1. click_grid("B3") - Click the center of grid cell B3
2. type_at_grid("C2", "Hello World") - Click grid C2 and type text
3. drag_grid_to_grid("A1", "D4") - Drag from A1 to D4
4. take_screenshot() - Take a new screenshot if current view is unclear
5. hotkey(["ctrl", "c"]) - Press keyboard shortcuts
6. wait(2) - Wait for 2 seconds
7. finish("Task completed successfully") - Complete the task

🔍 ANALYSIS INSTRUCTIONS:
1. Carefully examine the screenshot and identify all visible UI elements
2. Look for buttons, text fields, windows, menus, icons that relate to the goal
3. Determine which grid cell contains the most relevant element
4. Choose the most direct action to progress toward the goal
5. If you see the desired result already achieved, use the finish action
6. If the screenshot is unclear or you need a fresh view, request a new screenshot

📝 RESPONSE FORMAT (JSON only):
{{
    "analysis": "Detailed description of what you see and why you chose this action",
    "visible_elements": ["list", "of", "UI", "elements", "you", "can", "see"],
    "target_element": "Description of the element you want to interact with",
    "target_grid": "B3",
    "action": {{
        "type": "click_grid",
        "target": "B3",
        "reason": "This grid contains the Save button needed for the goal"
    }},
    "confidence": 0.95,
    "strategy": "direct_click",
    "expected_outcome": "What should happen after this action"
}}

🚨 IMPORTANT:
- Only respond with valid JSON
- Choose grid references that actually exist (A1 to {chr(ord('A') + grid_mapper.cols - 1)}{grid_mapper.rows})
- Be specific about what you see in each grid cell
- If you're unsure, take a screenshot first
- Always explain your reasoning clearly

Analyze the screenshot and provide your action plan:"""

    def _validate_and_enhance_analysis(self, analysis: Dict[str, Any], grid_mapper: GridCoordinateMapper) -> Dict[str, Any]:
        """Validate and enhance the analysis response"""
        
        # Ensure required fields exist
        if "action" not in analysis:
            analysis["action"] = {"type": "take_screenshot", "reason": "Missing action in analysis"}
        
        # Validate grid references
        action = analysis["action"]
        if action.get("type") in ["click_grid", "type_at_grid"] and "target" in action:
            target = action["target"]
            try:
                # Test if grid reference is valid
                grid_mapper.grid_to_pixels(target)
                analysis["valid_grid"] = True
            except ValueError as e:
                logger.warning(f"Invalid grid reference {target}: {e}")
                analysis["valid_grid"] = False
                analysis["action"] = {"type": "take_screenshot", "reason": f"Invalid grid reference: {target}"}
        
        # Add timestamp
        analysis["timestamp"] = datetime.now().isoformat()
        analysis["success"] = True
        
        return analysis

class VisualReActAgent:
    """Enhanced ReAct agent with visual feedback capabilities"""
    
    def __init__(self, api_key: str = None):
        # Get screen dimensions
        import pyautogui
        screen_size = pyautogui.size()
        
        # Initialize visual components
        self.grid_mapper = GridCoordinateMapper(screen_size.width, screen_size.height)
        self.screenshot_enhancer = ScreenshotEnhancer(self.grid_mapper)
        self.action_executor = VisualActionExecutor(self.grid_mapper)
        self.vision_analyzer = GeminiVisionAnalyzer(api_key)
        
        # ReAct state
        self.step_history = []
        self.max_steps = 15
        
        logger.info("✅ Visual ReAct Agent initialized with Gemini Vision")
    
    def execute_visual_goal(self, goal: str) -> Dict[str, Any]:
        """Execute a goal using visual feedback and Gemini Vision analysis"""
        
        logger.info(f"🎯 Starting visual ReAct execution: {goal}")
        
        self.step_history = []
        step_number = 0
        completed = False
        final_result = None
        execution_error = None
        
        try:
            while step_number < self.max_steps and not completed:
                step_number += 1
                logger.info(f"🔄 Visual ReAct Step {step_number}")
                
                # OBSERVE: Take enhanced screenshot
                screenshot_file, screenshot_image = self.screenshot_enhancer.take_enhanced_screenshot("grid")
                
                # REASON: Analyze screenshot with Gemini Vision
                analysis = self.vision_analyzer.analyze_screenshot_for_action(screenshot_file, goal, self.grid_mapper)
                
                if not analysis.get("success", False):
                    execution_error = analysis.get("error", "Vision analysis failed")
                    break
                
                thought = analysis.get("analysis", "No analysis provided")
                action_plan = analysis.get("action", {})
                
                logger.info(f"💭 Vision Analysis: {thought[:100]}...")
                logger.info(f"🎬 Planned Action: {action_plan}")
                
                # ACT: Execute the planned action
                observation = self._execute_visual_action(action_plan)
                
                logger.info(f"👀 Observation: {observation}")
                
                # Record the step
                self.step_history.append({
                    "step": step_number,
                    "screenshot": screenshot_file,
                    "analysis": analysis,
                    "thought": thought,
                    "action": action_plan,
                    "observation": observation,
                    "timestamp": datetime.now().isoformat()
                })
                
                # Check if completed
                if action_plan.get("type") == "finish":
                    completed = True
                    final_result = action_plan.get("result", "Task completed")
                
                # Small delay between steps
                import time
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"❌ Visual execution failed: {e}")
            execution_error = f"execution_error: {str(e)}"
            completed = False
        
        return {
            "success": completed,
            "goal": goal,
            "framework": "Visual ReAct with Gemini Vision",
            "steps_taken": step_number,
            "step_history": self.step_history,
            "final_result": final_result,
            "completed": completed,
            "execution_error": execution_error,
            "visual_analysis": True
        }
    
    def _execute_visual_action(self, action_plan: Dict[str, Any]) -> str:
        """Execute a visual action and return observation"""
        
        action_type = action_plan.get("type", "unknown")
        
        try:
            if action_type == "click_grid":
                target = action_plan.get("target", "A1")
                result = self.action_executor.click_grid(target)
                return f"✅ Clicked grid {target}: {result.get('message', 'Success')}"
                
            elif action_type == "type_at_grid":
                target = action_plan.get("target", "A1")
                text = action_plan.get("text", "")
                result = self.action_executor.type_at_grid(target, text)
                return f"✅ Typed at grid {target}: {result.get('message', 'Success')}"
                
            elif action_type == "drag_grid_to_grid":
                from_grid = action_plan.get("from", "A1")
                to_grid = action_plan.get("to", "B2")
                result = self.action_executor.drag_grid_to_grid(from_grid, to_grid)
                return f"✅ Dragged {from_grid} to {to_grid}: {result.get('message', 'Success')}"
                
            elif action_type == "take_screenshot":
                screenshot_file, _ = self.screenshot_enhancer.take_enhanced_screenshot("grid")
                return f"✅ New screenshot taken: {screenshot_file}"
                
            elif action_type == "hotkey":
                keys = action_plan.get("keys", [])
                if keys:
                    import pyautogui
                    pyautogui.hotkey(*keys)
                    return f"✅ Pressed hotkey: {'+'.join(keys)}"
                return "❌ No keys specified for hotkey"
                
            elif action_type == "wait":
                seconds = action_plan.get("seconds", 1)
                import time
                time.sleep(seconds)
                return f"✅ Waited {seconds} seconds"
                
            elif action_type == "finish":
                result = action_plan.get("result", "Task completed")
                return f"✅ Task finished: {result}"
                
            else:
                return f"❌ Unknown action type: {action_type}"
                
        except Exception as e:
            return f"❌ Action failed: {str(e)}"

# Test the visual ReAct agent
if __name__ == "__main__":
    print("🧠 Testing Visual ReAct Agent with Gemini Vision")
    print("=" * 60)
    
    import os
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not found in environment")
        exit(1)
    
    try:
        agent = VisualReActAgent(api_key)
        
        # Test with a simple goal
        result = agent.execute_visual_goal("Take a screenshot to see the current desktop")
        
        print("\n🎯 VISUAL EXECUTION RESULT:")
        print(f"Success: {result['success']}")
        print(f"Framework: {result['framework']}")
        print(f"Steps taken: {result['steps_taken']}")
        print(f"Final result: {result['final_result']}")
        
        print("\n📊 VISUAL STEP HISTORY:")
        for step in result['step_history']:
            print(f"\nStep {step['step']}:")
            print(f"  Screenshot: {step['screenshot']}")
            print(f"  Analysis: {step['thought'][:100]}...")
            print(f"  Action: {step['action']}")
            print(f"  Result: {step['observation']}")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
