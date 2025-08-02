#!/usr/bin/env python3
"""
Enhanced Visual ReAct Mobile Server with Real-Time Desktop Streaming
Mobile-optimized web interface for the Enhanced Visual ReAct Agent with live desktop streaming
"""

from flask import Flask, request, jsonify, render_template_string, send_file
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import os
import logging
from datetime import datetime
from enhanced_visual_react_agent import EnhancedVisualReActAgent
import asyncio
import threading
import json
import base64
import time

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
    logger = logging.getLogger(__name__)
    logger.info("✅ Environment variables loaded from .env file")
except ImportError:
    logger = logging.getLogger(__name__)
    logger.warning("⚠️ python-dotenv not installed, using system environment variables")

# Import the desktop streamer
from realtime_desktop_streamer import DesktopStreamer, StreamQuality

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize the Enhanced Visual ReAct agent
try:
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        logger.warning("⚠️ No GEMINI_API_KEY found in environment")
        agent = None
    else:
        agent = EnhancedVisualReActAgent(api_key)
        logger.info("✅ Enhanced Visual ReAct Agent initialized")
except Exception as e:
    logger.error(f"❌ Failed to initialize enhanced agent: {e}")
    agent = None

# Initialize the desktop streamer
desktop_streamer = None

# Enhanced mobile HTML interface
ENHANCED_MOBILE_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🔬 Enhanced Visual ReAct Agent</title>
    <script src="https://cdn.socket.io/4.0.0/socket.io.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 500px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            overflow: hidden;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px 20px;
            text-align: center;
        }
        .header h1 {
            font-size: 24px;
            margin-bottom: 10px;
        }
        .header p {
            opacity: 0.9;
            font-size: 14px;
        }
        .feature-badges {
            display: flex;
            justify-content: center;
            gap: 10px;
            margin-top: 15px;
            flex-wrap: wrap;
        }
        .badge {
            background: rgba(255,255,255,0.2);
            padding: 5px 10px;
            border-radius: 15px;
            font-size: 12px;
            font-weight: 600;
        }
        .content {
            padding: 30px 20px;
        }
        .mode-selector {
            margin-bottom: 20px;
            text-align: center;
        }
        .mode-selector label {
            font-weight: 600;
            margin-bottom: 10px;
            display: block;
        }
        .mode-buttons {
            display: flex;
            gap: 10px;
        }
        .mode-btn {
            flex: 1;
            padding: 10px;
            border: 2px solid #667eea;
            background: white;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.3s;
            font-weight: 600;
        }
        .mode-btn.active {
            background: #667eea;
            color: white;
        }
        .input-group {
            margin-bottom: 20px;
        }
        label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #333;
        }
        input, textarea {
            width: 100%;
            padding: 15px;
            border: 2px solid #e1e5e9;
            border-radius: 10px;
            font-size: 16px;
            transition: border-color 0.3s;
        }
        input:focus, textarea:focus {
            outline: none;
            border-color: #667eea;
        }
        textarea {
            min-height: 80px;
            resize: vertical;
        }
        .button {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s;
        }
        .button:hover {
            transform: translateY(-2px);
        }
        .button:disabled {
            opacity: 0.6;
            transform: none;
            cursor: not-allowed;
        }
        .result {
            margin-top: 30px;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
            display: none;
        }
        .result.success {
            background: #d4edda;
            border-left: 4px solid #28a745;
        }
        .result.error {
            background: #f8d7da;
            border-left: 4px solid #dc3545;
        }
        .step-history {
            margin-top: 15px;
        }
        .step {
            background: white;
            margin: 10px 0;
            padding: 15px;
            border-radius: 8px;
            border-left: 3px solid #667eea;
        }
        .step.visual {
            border-left-color: #28a745;
        }
        .step-number {
            font-weight: bold;
            color: #667eea;
            margin-bottom: 5px;
        }
        .step-mode {
            display: inline-block;
            background: #e9ecef;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 10px;
            font-weight: 600;
            margin-left: 10px;
        }
        .step-mode.visual {
            background: #d4edda;
            color: #155724;
        }
        .thought {
            font-style: italic;
            color: #666;
            margin: 5px 0;
        }
        .action {
            background: #f0f0f0;
            padding: 8px;
            border-radius: 4px;
            font-family: monospace;
            font-size: 12px;
            margin: 5px 0;
        }
        .observation {
            color: #333;
            margin: 5px 0;
        }
        .screenshot-link {
            display: inline-block;
            background: #007bff;
            color: white;
            padding: 4px 8px;
            border-radius: 4px;
            text-decoration: none;
            font-size: 11px;
            margin-top: 5px;
        }
        .loading {
            text-align: center;
            color: #667eea;
            font-weight: 600;
        }
        .quick-commands {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
            margin-bottom: 20px;
        }
        .quick-cmd {
            background: #e9ecef;
            border: 1px solid #dee2e6;
            padding: 10px;
            border-radius: 8px;
            cursor: pointer;
            text-align: center;
            font-size: 14px;
            transition: background-color 0.2s;
        }
        .quick-cmd:hover {
            background: #dee2e6;
        }
        .visual-quick-cmd {
            background: #d4edda;
            border-color: #c3e6cb;
        }
        .visual-quick-cmd:hover {
            background: #c3e6cb;
        }
        /* Streaming section styles */
        .streaming-section {
            margin-top: 30px;
            text-align: center;
        }
        .streaming-title {
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 10px;
        }
        .streaming-controls {
            margin-bottom: 15px;
        }
        .streaming-button {
            padding: 10px 20px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            transition: background-color 0.3s;
            font-size: 14px;
        }
        .streaming-button:hover {
            background: #0056b3;
        }
        .streaming-status {
            font-size: 14px;
            color: #666;
        }
        .streaming-error {
            color: #dc3545;
            font-weight: 600;
        }
        .video-container {
            position: relative;
            width: 100%;
            max-height: 300px;
            margin-top: 10px;
            background: #000;
            border-radius: 10px;
            overflow: hidden;
            text-align: center;
        }
        .video-container canvas {
            max-width: 100%;
            max-height: 300px;
            object-fit: contain;
            border-radius: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔬 Enhanced Visual ReAct Agent</h1>
            <p>Advanced Reason-Act-Observe with Visual Feedback</p>
            <div class="feature-badges">
                <span class="badge">🧠 Gemini Vision</span>
                <span class="badge">📊 Grid System</span>
                <span class="badge">🔄 Auto Fallback</span>
                <span class="badge">📸 Visual Analysis</span>
            </div>
        </div>
        
        <div class="content">
            <div class="mode-selector">
                <label>Execution Mode:</label>
                <div class="mode-buttons">
                    <div class="mode-btn active" onclick="setMode('traditional')" id="traditionalBtn">
                        🎯 Traditional
                    </div>
                    <div class="mode-btn" onclick="setMode('visual')" id="visualBtn">
                        👁️ Visual First
                    </div>
                </div>
            </div>
            
            <div class="quick-commands">
                <div class="quick-cmd" onclick="setCommand('Open calculator')">🧮 Calculator</div>
                <div class="quick-cmd" onclick="setCommand('Open notepad')">📝 Notepad</div>
                <div class="quick-cmd visual-quick-cmd" onclick="setCommand('Find and click the start button')">🎯 Find Start</div>
                <div class="quick-cmd visual-quick-cmd" onclick="setCommand('Take a screenshot and analyze what you see')">📸 Visual Analysis</div>
            </div>
            
            <div class="input-group">
                <label for="command">What would you like me to do?</label>
                <textarea 
                    id="command" 
                    placeholder="e.g., 'Open calculator and compute 15 + 27' or 'Find the file menu and click it'"
                    rows="3"
                ></textarea>
            </div>
            
            <button class="button" onclick="executeCommand()" id="executeBtn">
                🚀 Execute with Enhanced ReAct
            </button>
            
            <div class="result" id="result"></div>
            
            <div class="streaming-section" id="streamingSection">
                <div class="streaming-title">📺 Real-Time Desktop Streaming</div>
                <div class="streaming-controls">
                    <button class="streaming-button" id="startStreamingBtn" onclick="startStreaming()">▶️ Start Streaming</button>
                    <button class="streaming-button" id="stopStreamingBtn" onclick="stopStreaming()" style="display:none;">⏹️ Stop Streaming</button>
                </div>
                <div class="streaming-status" id="streamingStatus">Ready to stream desktop</div>
                <div class="video-container" id="videoContainer" style="display:none;">
                    <canvas id="desktopCanvas" style="width:100%; height:100%; border-radius:10px;"></canvas>
                </div>
            </div>
        </div>
    </div>

    <script>
        let currentMode = 'traditional';
        let isStreamingActive = false;
        let socket = null;
        
        // Initialize Socket.IO connection after page load
        window.addEventListener('load', function() {
            if (typeof io !== 'undefined') {
                socket = io();
                
                socket.on('connect', () => {
                    console.log('Socket connected');
                    document.getElementById('streamingStatus').textContent = '🔗 Connected to server';
                });
                
                socket.on('disconnect', () => {
                    console.log('Socket disconnected');
                    // Ensure UI reflects the disconnected state
                    if (isStreamingActive) {
                        stopStreaming(false); // Stop UI without notifying server which is already gone
                    }
                    document.getElementById('streamingStatus').textContent = '❌ Disconnected from server';
                });
                
                socket.on('stream_data', (data) => {
                    if (isStreamingActive && data.image) {
                        displayFrame(data.image, data);
                    }
                });
            } else {
                console.error('Socket.IO library not loaded');
                document.getElementById('streamingStatus').textContent = '❌ Socket.IO not available';
            }
        });
        
        function setMode(mode) {
            currentMode = mode;
            document.getElementById('traditionalBtn').classList.toggle('active', mode === 'traditional');
            document.getElementById('visualBtn').classList.toggle('active', mode === 'visual');
        }
        
        function setCommand(cmd) {
            document.getElementById('command').value = cmd;
        }
        
        async function executeCommand() {
            const command = document.getElementById('command').value.trim();
            if (!command) {
                alert('Please enter a command');
                return;
            }
            
            const btn = document.getElementById('executeBtn');
            const result = document.getElementById('result');
            
            // Show loading state
            btn.disabled = true;
            btn.textContent = '🔄 Executing...';
            result.style.display = 'block';
            result.className = 'result loading';
            result.innerHTML = '<p class="loading">🧠 Enhanced ReAct Agent is thinking and acting...</p>';
            
            try {
                const response = await fetch('/api/enhanced-react-execute', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ 
                        goal: command, 
                        prefer_visual: currentMode === 'visual' 
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    result.className = 'result success';
                    let html = `
                        <h3>✅ Task Completed Successfully!</h3>
                        <p><strong>Goal:</strong> ${data.goal}</p>
                        <p><strong>Framework:</strong> ${data.framework}</p>
                        <p><strong>Final Mode:</strong> ${data.final_mode}</p>
                        <p><strong>Steps Taken:</strong> ${data.steps_taken}</p>
                        <p><strong>Visual Fallback Used:</strong> ${data.visual_fallback_used ? '🔄 Yes' : '📱 No'}</p>
                        <p><strong>Result:</strong> ${data.final_result}</p>
                    `;
                    
                    if (data.step_history && data.step_history.length > 0) {
                        html += '<div class="step-history"><h4>🔄 Enhanced ReAct Steps:</h4>';
                        data.step_history.forEach(step => {
                            const isVisual = step.visual_analysis && step.visual_analysis.mode !== 'traditional';
                            html += `
                                <div class="step ${isVisual ? 'visual' : ''}">
                                    <div class="step-number">
                                        Step ${step.step}
                                        <span class="step-mode ${isVisual ? 'visual' : ''}">${isVisual ? 'VISUAL' : 'TRADITIONAL'}</span>
                                    </div>
                                    <div class="thought">💭 ${step.thought}</div>
                                    <div class="action">🎬 ${JSON.stringify(step.action)}</div>
                                    <div class="observation">👀 ${step.observation}</div>
                                    <a href="/screenshot/${step.screenshot.split('/').pop()}" class="screenshot-link" target="_blank">📸 View Screenshot</a>
                                </div>
                            `;
                        });
                        html += '</div>';
                    }
                    
                    result.innerHTML = html;
                } else {
                    result.className = 'result error';
                    result.innerHTML = `
                        <h3>❌ Task Failed</h3>
                        <p><strong>Goal:</strong> ${data.goal}</p>
                        <p><strong>Framework:</strong> ${data.framework || 'Unknown'}</p>
                        <p><strong>Error:</strong> ${data.execution_error || data.error || 'Unknown error'}</p>
                        <p><strong>Steps Attempted:</strong> ${data.steps_taken || 0}</p>
                        <p><strong>Visual Fallback Used:</strong> ${data.visual_fallback_used ? '🔄 Yes' : '📱 No'}</p>
                    `;
                }
            } catch (error) {
                result.className = 'result error';
                result.innerHTML = `
                    <h3>❌ Request Failed</h3>
                    <p>Error: ${error.message}</p>
                `;
            } finally {
                btn.disabled = false;
                btn.textContent = '🚀 Execute with Enhanced ReAct';
            }
        }
        
        function startStreaming() {
            const status = document.getElementById('streamingStatus');
            const videoContainer = document.getElementById('videoContainer');
            const startBtn = document.getElementById('startStreamingBtn');
            const stopBtn = document.getElementById('stopStreamingBtn');
            
            status.textContent = '🔄 Starting streaming...';
            startBtn.disabled = true;
            
            fetch('/api/start-streaming', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        isStreamingActive = true;
                        status.textContent = '📺 Streaming live desktop...';
                        videoContainer.style.display = 'block';
                        startBtn.style.display = 'none';
                        stopBtn.style.display = 'block';
                    } else {
                        status.textContent = '❌ Failed to start streaming: ' + (data.error || 'Unknown error');
                        console.error('Streaming error:', data.error);
                        startBtn.disabled = false;
                    }
                })
                .catch(error => {
                    status.textContent = '❌ Error starting streaming';
                    console.error('Streaming request error:', error);
                    startBtn.disabled = false;
                });
        }
        
        function stopStreaming(notifyServer = true) {
            const status = document.getElementById('streamingStatus');
            const videoContainer = document.getElementById('videoContainer');
            const startBtn = document.getElementById('startStreamingBtn');
            const stopBtn = document.getElementById('stopStreamingBtn');
            
            isStreamingActive = false;
            
            if (notifyServer) {
                status.textContent = '⏹️ Stopping streaming...';
                stopBtn.disabled = true;
                
                fetch('/api/stop-streaming', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            status.textContent = '📺 Streaming stopped';
                        } else {
                            status.textContent = '❌ Failed to stop streaming: ' + (data.error || 'Unknown error');
                        }
                    })
                    .catch(error => {
                        status.textContent = '❌ Error stopping streaming';
                    })
                    .finally(() => {
                        videoContainer.style.display = 'none';
                        startBtn.style.display = 'block';
                        startBtn.disabled = false;
                        stopBtn.style.display = 'none';
                        stopBtn.disabled = false;
                    });
            } else {
                // Just update the UI
                status.textContent = 'Ready to stream desktop';
                videoContainer.style.display = 'none';
                startBtn.style.display = 'block';
                startBtn.disabled = false;
                stopBtn.style.display = 'none';
                stopBtn.disabled = false;
            }
        }
        
        function displayFrame(imageData, frameInfo) {
            const canvas = document.getElementById('desktopCanvas');
            const ctx = canvas.getContext('2d');
            
            const img = new Image();
            img.onload = function() {
                canvas.width = img.width;
                canvas.height = img.height;
                ctx.drawImage(img, 0, 0);
                
                if (frameInfo.window_info && frameInfo.adaptation) {
                    const status = document.getElementById('streamingStatus');
                    status.textContent = `📺 Streaming: ${frameInfo.window_info.title} (${frameInfo.adaptation.zoom_level}x zoom)`;
                }
            };
            img.src = 'data:image/jpeg;base64,' + imageData;
        }
        
        document.getElementById('command').addEventListener('keydown', function(e) {
            if (e.ctrlKey && e.key === 'Enter') {
                executeCommand();
            }
        });
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    """Serve the enhanced mobile interface"""
    return render_template_string(ENHANCED_MOBILE_HTML)

@app.route('/api/enhanced-react-execute', methods=['POST'])
def enhanced_react_execute():
    """Execute a goal using the Enhanced Visual ReAct framework"""
    try:
        if not agent:
            return jsonify({
                "success": False,
                "error": "Enhanced agent not initialized - check GEMINI_API_KEY",
                "goal": request.json.get('goal', ''),
                "steps_taken": 0
            })
        
        data = request.get_json()
        goal = data.get('goal', '').strip()
        prefer_visual = data.get('prefer_visual', False)
        
        if not goal:
            return jsonify({
                "success": False,
                "error": "No goal provided",
                "goal": goal,
                "steps_taken": 0
            })
        
        logger.info(f"🎯 Executing Enhanced ReAct goal: {goal} (prefer_visual: {prefer_visual})");
        
        result = agent.execute_goal(goal, prefer_visual=prefer_visual)
        
        logger.info(f"✅ Enhanced ReAct execution completed: Success={result['success']}, Steps={result['steps_taken']}, Visual Fallback={result.get('visual_fallback_used', False)}")
        
        return jsonify(result)
        
    except Exception as e:
        logger.error(f"❌ Enhanced ReAct execution failed: {e}")
        return jsonify({
            "success": False,
            "error": str(e),
            "goal": request.json.get('goal', '') if request.json else '',
            "steps_taken": 0
        }), 500

@app.route('/screenshot/<filename>')
def serve_screenshot(filename):
    """Serve screenshot files"""
    try:
        # Basic security check
        if '..' in filename or os.path.isabs(filename):
            return "Invalid path", 400
        return send_file(filename, as_attachment=False)
    except FileNotFoundError:
        return "Screenshot not found", 404

@app.route('/api/status')
def status():
    """Get enhanced agent status"""
    if not agent:
        return jsonify({
            "agent_initialized": False,
            "error": "Enhanced agent not initialized - check GEMINI_API_KEY"
        })
    
    return jsonify({
        "agent_initialized": True,
        "framework": "Enhanced ReAct with Visual Feedback",
        "features": {
            "visual_feedback": True,
            "grid_coordinate_system": True,
            "gemini_vision_analysis": True,
            "automatic_fallback": True,
            "traditional_actions": True,
            "visual_actions": True
        },
        "grid_info": {
            "screen_width": agent.grid_mapper.width,
            "screen_height": agent.grid_mapper.height,
            "grid_size": f"{agent.grid_mapper.cols}x{agent.grid_mapper.rows}",
            "cell_size": f"{agent.grid_mapper.cell_width}x{agent.grid_mapper.cell_height}"
        },
        "available_actions": {
            "traditional": list(agent.traditional_actions.keys()),
            "visual": list(agent.visual_actions.keys())
        },
        "timestamp": datetime.now().isoformat()
    })

@app.route('/api/start-streaming', methods=['POST'])
def start_streaming():
    """Start real-time desktop streaming"""
    global desktop_streamer
    
    try:
        if desktop_streamer and desktop_streamer.is_streaming:
            return jsonify({
                "success": False,
                "error": "Streaming already in progress"
            })
        
        desktop_streamer = DesktopStreamer(
            quality=StreamQuality.HIGH,
            frame_rate=10,
            agent=agent,
            frame_callback=stream_frame_callback
        )
        desktop_streamer.start()
        
        logger.info("✅ Desktop streaming started")
        
        return jsonify({
            "success": True,
            "message": "Streaming started",
            "agent_enabled": agent is not None
        })
    except Exception as e:
        logger.error(f"❌ Failed to start streaming: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/stop-streaming', methods=['POST'])
def stop_streaming():
    """Stop real-time desktop streaming"""
    global desktop_streamer
    
    try:
        if desktop_streamer and desktop_streamer.is_streaming:
            desktop_streamer.stop()
            desktop_streamer = None # Clean up the instance
            logger.info("✅ Desktop streaming stopped")
        else:
            logger.warning("⚠️ Attempted to stop streaming, but it was not active")
        
        return jsonify({
            "success": True,
            "message": "Streaming stopped"
        })
    except Exception as e:
        logger.error(f"❌ Failed to stop streaming: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

def stream_frame_callback(frame_data):
    """Callback function to send frames to connected clients via SocketIO."""
    try:
        # Use socketio.emit for thread-safe communication
        socketio.emit('stream_data', frame_data)
    except Exception as e:
        logger.error(f"❌ Failed to emit stream data: {e}")

# SocketIO event handlers
@socketio.on('connect')
def handle_connect():
    """Handle client connection to SocketIO"""
    logger.info(f"🔗 Client connected: {request.sid}")
    emit('status', {'message': 'Connected to Enhanced Visual ReAct Agent'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection, ensuring the stream is stopped."""
    global desktop_streamer
    logger.info(f"🔗 Client disconnected: {request.sid}")
    
    # Check if this is the last client, but for simplicity in a single-user
    # context, we can stop the stream on any disconnect.
    if desktop_streamer and desktop_streamer.is_streaming:
        logger.info(f"Client {request.sid} disconnected, stopping stream.")
        desktop_streamer.stop()
        desktop_streamer = None

if __name__ == '__main__':
    print("🔬 Starting Enhanced Visual ReAct Desktop Agent Server...")
    print("🤖 Framework: Enhanced Reason-Act-Observe with Visual Feedback")
    print("============================================================")
    print("🌐 Web Interface: http://0.0.0.0:8080")
    print("📱 Mobile optimized interface available")
    print("🔬 Enhanced Features:")
    print("   • 🧠 Gemini Vision API integration")
    print("   • 📊 Grid-based coordinate system")
    print("   • 🔄 Automatic visual fallback")
    print("   • 📸 Enhanced screenshot analysis")
    print("   • 🎯 Traditional + Visual action modes")
    print("   • 👁️ Real-time visual feedback")
    print("   • 📺 Real-time desktop streaming")
    print("============================================================")
    
    if not agent:
        print("⚠️  WARNING: No GEMINI_API_KEY found in environment")
        print("   Set your Gemini API key for full Enhanced Visual capabilities:")
        print("   $env:GEMINI_API_KEY='your_key_here'")
        print("============================================================")
    
    socketio.run(app, host='0.0.0.0', port=8080, debug=False, allow_unsafe_werkzeug=True)