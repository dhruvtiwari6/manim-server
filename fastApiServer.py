from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import asyncio
import json
from typing import Optional
import uuid
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="AI-Powered Manim Video Generation API")

# Configure Google Generative AI
llm = ChatGoogleGenerativeAI(model = "gemini-2.5-flash")
# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Base directory for outputs
BASE_DIR = os.path.join(os.getcwd(), "media")
os.makedirs(BASE_DIR, exist_ok=True)

# Pydantic models
class VideoRequest(BaseModel):
    description: str
    narration: Optional[str] = None
    output_name: Optional[str] = None

class VideoResponse(BaseModel):
    status: str
    message: str
    video_path: Optional[str] = None
    video_id: Optional[str] = None
    generated_code: Optional[str] = None

# System prompt for Manim code generation
MANIM_SYSTEM_PROMPT = """You are an expert Manim code generator. Generate clean, working Manim code based on user descriptions.

CRITICAL RULES:
1. Always use 'from manim import *'
2. ALWAYS use 3D coordinates: [x, y, 0] (never [x, y])
3. Create a Scene class (name it based on the description)
4. Use VGroup(*[items]) when grouping (unpack the list)
5. For decision boundaries, use Line or FunctionGraph that DIVIDES points, not passes through them
6. Keep animations concise and clear
7. Use proper colors: RED, BLUE, YELLOW, GREEN, etc.
8. Add appropriate waits between animations (self.wait(1))

EXAMPLES:

Example 1 - Classification:
```python
from manim import *

class Classification(Scene):
    def construct(self):
        # Blue dots on left
        blue_dots = VGroup(*[
            Dot([x, y, 0], color=BLUE) 
            for x, y in [(-3, 2, 0), (-2.5, -1, 0), (-2, 1.5, 0)]
        ])
        
        # Red dots on right
        red_dots = VGroup(*[
            Dot([x, y, 0], color=RED)
            for x, y in [(2, 2, 0), (2.5, -1, 0), (3, 1, 0)]
        ])
        
        # Decision boundary
        boundary = Line([0, -3, 0], [0, 3, 0], color=YELLOW, stroke_width=4)
        
        self.play(Create(blue_dots))
        self.wait(0.5)
        self.play(Create(red_dots))
        self.wait(0.5)
        self.play(Create(boundary))
        self.wait(2)
```

Example 2 - Neural Network:
```python
from manim import *

class NeuralNetwork(Scene):
    def construct(self):
        # Input layer
        input_neurons = VGroup(*[
            Circle(radius=0.3, color=BLUE).move_to([x, y, 0])
            for x, y in [(-4, 1, 0), (-4, -1, 0)]
        ])
        
        # Hidden layer
        hidden_neurons = VGroup(*[
            Circle(radius=0.3, color=GREEN).move_to([x, y, 0])
            for x, y in [(0, 1.5, 0), (0, 0, 0), (0, -1.5, 0)]
        ])
        
        # Output layer
        output_neuron = Circle(radius=0.3, color=RED).move_to([4, 0, 0])
        
        # Create connections
        connections = VGroup()
        for inp in input_neurons:
            for hidden in hidden_neurons:
                connections.add(Line(inp.get_center(), hidden.get_center(), stroke_width=1))
        for hidden in hidden_neurons:
            connections.add(Line(hidden.get_center(), output_neuron.get_center(), stroke_width=1))
        
        self.play(Create(input_neurons))
        self.wait(0.5)
        self.play(Create(connections))
        self.wait(0.5)
        self.play(Create(hidden_neurons))
        self.wait(0.5)
        self.play(Create(output_neuron))
        self.wait(2)
```

Generate ONLY the Python code, no explanations. Ensure all coordinates are 3D [x, y, 0]."""

async def generate_manim_code(description: str) -> str:
    """Use Google Gemini to generate Manim code from description"""
    try:
        
        prompt = f"{MANIM_SYSTEM_PROMPT}\n\nUser Request: {description}\n\nGenerate the Manim code:"
        
        response = llm.invoke(prompt)
        code = response.text.strip()
        
        # Clean up the code
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].split("```")[0].strip()
        
        return code
    except Exception as e:
        raise Exception(f"Failed to generate Manim code: {str(e)}")

async def call_mcp_tool(tool_name: str, params: dict) -> str:
    """Call an MCP tool via stdio communication"""
    try:
        request = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": params
            }
        }
        
        process = await asyncio.create_subprocess_exec(
            "python", "mcp_server.py",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        request_json = json.dumps(request) + "\n"
        stdout, stderr = await process.communicate(request_json.encode())
        
        if process.returncode != 0:
            return f"ERROR: MCP server failed: {stderr.decode()}"
        
        response = json.loads(stdout.decode().strip())
        if "result" in response:
            return response["result"]["content"][0]["text"]
        elif "error" in response:
            return f"ERROR: {response['error']}"
        else:
            return "ERROR: Unexpected response format"
            
    except Exception as e:
        return f"ERROR: {str(e)}"

@app.get("/")
async def root():
    return {
        "message": "AI-Powered Manim Video Generation API",
        "description": "Describe what you want in plain English - AI generates the Manim code!",
        "endpoints": {
            "POST /generate": "Generate video from description (with optional narration)",
            "GET /video/{video_id}": "Download generated video",
            "GET /videos": "List all videos",
            "DELETE /video/{video_id}": "Delete a video",
            "GET /health": "Health check"
        }
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "output_dir": BASE_DIR}

@app.post("/generate", response_model=VideoResponse)
async def generate_video(request: VideoRequest):
    """
    Generate a Manim video from a natural language description.
    Optionally add narration to sync with the video.
    """
    try:
        # Generate unique output name if not provided
        output_name = request.output_name or f"video_{uuid.uuid4().hex[:8]}"
        
        # Step 1: Generate Manim code using AI
        print(f"Generating Manim code for: {request.description}")
        manim_code = await generate_manim_code(request.description)
        print(f"Generated code:\n{manim_code}\n")
        
        # Step 2: Create video (with or without narration)
        if request.narration:
            result = await call_mcp_tool(
                "create_video_with_narration",
                {
                    "manim_code": manim_code,
                    "narration_text": request.narration,
                    "output_name": output_name
                }
            )
        else:
            # For videos without narration, we still use the narration tool
            # but with empty narration to get proper video output
            result = await call_mcp_tool(
                "create_video_with_narration",
                {
                    "manim_code": manim_code,
                    "narration_text": "",
                    "output_name": output_name
                }
            )
        
        if "ERROR" in result or "Error" in result:
            raise HTTPException(status_code=500, detail=result)
        
        # Extract video path from result
        video_path = result.split("created: ")[-1].strip() if "Success" in result else None
        
        return VideoResponse(
            status="success",
            message="Video generated successfully from description",
            video_path=video_path,
            video_id=output_name,
            generated_code=manim_code
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/video/{video_id}")
async def download_video(video_id: str):
    """Download a generated video by ID"""
    try:
        possible_files = [
            os.path.join(BASE_DIR, f"{video_id}_synced.mp4"),
            os.path.join(BASE_DIR, f"{video_id}_final.mp4"),
            os.path.join(BASE_DIR, f"{video_id}.mp4")
        ]
        
        video_path = None
        for path in possible_files:
            if os.path.exists(path):
                video_path = path
                break
        
        if not video_path:
            raise HTTPException(status_code=404, detail="Video not found")
        
        return FileResponse(
            video_path,
            media_type="video/mp4",
            filename=f"{video_id}.mp4"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/videos")
async def list_videos():
    """List all generated videos"""
    try:
        videos = []
        for file in os.listdir(BASE_DIR):
            if file.endswith(".mp4"):
                file_path = os.path.join(BASE_DIR, file)
                videos.append({
                    "filename": file,
                    "size_mb": round(os.path.getsize(file_path) / (1024 * 1024), 2),
                    "created": os.path.getctime(file_path)
                })
        
        return {"videos": videos, "count": len(videos)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/video/{video_id}")
async def delete_video(video_id: str):
    """Delete a generated video"""
    try:
        deleted = []
        for pattern in [f"{video_id}_synced.mp4", f"{video_id}_final.mp4", f"{video_id}.mp4"]:
            path = os.path.join(BASE_DIR, pattern)
            if os.path.exists(path):
                os.remove(path)
                deleted.append(pattern)
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Video not found")
        
        return {"status": "success", "deleted": deleted}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)