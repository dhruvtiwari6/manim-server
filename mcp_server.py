# import os
# import re
# import subprocess
# import shutil
# import glob
# from mcp.server.fastmcp import FastMCP

# mcp = FastMCP("ManimServer")

# BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "media"))
# os.makedirs(BASE_DIR, exist_ok=True)

# def get_duration(file_path: str) -> float:
#     """Gets duration of any media file using ffprobe."""
#     try:
#         cmd = [
#             "ffprobe", "-v", "error", "-show_entries", "format=duration",
#             "-of", "default=noprint_wrappers=1:nokey=1", file_path
#         ]
#         result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
#         if result.returncode == 0 and result.stdout.strip():
#             return float(result.stdout.strip())
#         return 0.0
#     except Exception as e:
#         print(f"Warning: Could not get duration for {file_path}: {e}")
#         return 0.0

# @mcp.tool()
# def execute_manim_code(manim_code: str) -> str:
#     """
#     Executes Manim code and returns the path to the generated video.
    
#     Args:
#         manim_code: The Manim Python code to execute
        
#     Returns:
#         Path to the generated video file, or error message
#     """
#     tmpdir = os.path.join(BASE_DIR, "manim_tmp")
#     os.makedirs(tmpdir, exist_ok=True)
#     script_path = os.path.join(tmpdir, "scene.py")

#     # Clean up the code
#     clean_code = manim_code.replace("\\n", "\n").replace("\\t", "\t").strip()
    
#     # Remove code fence markers if present
#     if clean_code.startswith("```"):
#         clean_code = clean_code.split("```")[1]
#         if clean_code.startswith("python"):
#             clean_code = clean_code[6:]
#     clean_code = clean_code.strip().rstrip("```").strip()
    
#     # Write the code to file
#     with open(script_path, "w") as f:
#         f.write(clean_code)
    
#     # Extract scene class name
#     match = re.search(r"class\s+(\w+)\(Scene\):", clean_code)
#     if not match:
#         return "Error: No Scene class found in code. Code must contain 'class YourSceneName(Scene):'"
    
#     scene = match.group(1)

#     # Run Manim
#     try:
#         result = subprocess.run(
#             ["manim", "-ql", "--media_dir", tmpdir, script_path, scene],
#             capture_output=True,
#             text=True,
#             timeout=60
#         )

#         if result.returncode == 0:
#             # Find the generated video
#             videos = glob.glob(os.path.join(tmpdir, "videos", "**", f"{scene}.mp4"), recursive=True)
#             final_videos = [v for v in videos if "partial_movie_files" not in v]
            
#             if final_videos:
#                 dest = os.path.join(BASE_DIR, f"{scene}_temp.mp4")
#                 shutil.move(final_videos[0], dest)
#                 return dest
#             else:
#                 return f"Error: Video file not found after rendering. Output: {result.stdout}"
#         else:
#             return f"Error: Manim rendering failed.\nSTDERR: {result.stderr}\nSTDOUT: {result.stdout}"
    
#     except subprocess.TimeoutExpired:
#         return "Error: Manim rendering timed out (60s limit)"
#     except Exception as e:
#         return f"Error: {str(e)}"

# @mcp.tool()
# def create_video_with_narration(
#     manim_code: str, 
#     narration_text: str, 
#     output_name: str = "final"
# ) -> str:
#     """
#     Creates a Manim video and optionally adds narration with perfect synchronization.
    
#     If narration_text is empty, just creates the video without audio.
#     If narration_text is provided, generates audio and syncs it with the video.
    
#     Args:
#         manim_code: The Manim Python code to execute
#         narration_text: Text to convert to speech (can be empty)
#         output_name: Name for the output file (default: "final")
        
#     Returns:
#         Success message with path to final video, or error message
#     """
#     # 1. Generate Video
#     print(f"[1/4] Generating video...")
#     video_path = execute_manim_code(manim_code)
#     if video_path.startswith("Error"):
#         return video_path

#     if not os.path.exists(video_path):
#         return f"Error: Video was not created at {video_path}"

#     # 2. Handle narration
#     if not narration_text or narration_text.strip() == "":
#         # No narration - just copy the video to output
#         print(f"[2/4] No narration provided, using video as-is")
#         final_output = os.path.join(BASE_DIR, f"{output_name}_synced.mp4")
#         shutil.copy(video_path, final_output)
#         return f"Success! Video created: {final_output}"
    
#     # 3. Generate Audio
#     print(f"[2/4] Generating narration audio...")
#     try:
#         from gtts import gTTS
#         audio_path = os.path.join(BASE_DIR, f"{output_name}.mp3")
#         gTTS(text=narration_text, lang='en', slow=False).save(audio_path)
#     except Exception as e:
#         return f"Error generating audio: {str(e)}"

#     if not os.path.exists(audio_path):
#         return f"Error: Audio was not created at {audio_path}"

#     # 4. Get Durations
#     print(f"[3/4] Calculating durations...")
#     v_dur = get_duration(video_path)
#     a_dur = get_duration(audio_path)
    
#     if v_dur == 0:
#         return f"Error: Could not determine video duration for {video_path}"
#     if a_dur == 0:
#         return f"Error: Could not determine audio duration for {audio_path}"
    
#     print(f"  Video duration: {v_dur:.2f}s")
#     print(f"  Audio duration: {a_dur:.2f}s")
    
#     final_output = os.path.join(BASE_DIR, f"{output_name}_synced.mp4")

#     # 5. Perfect Sync Logic using FFmpeg
#     print(f"[4/4] Syncing audio and video...")
    
#     try:
#         if v_dur < a_dur:
#             # Video is shorter: Freeze the last frame
#             diff = a_dur - v_dur
#             print(f"  Video is {diff:.2f}s shorter - padding with last frame")
#             cmd = [
#                 "ffmpeg", "-y", "-v", "error",
#                 "-i", video_path,
#                 "-i", audio_path,
#                 "-vf", f"tpad=stop_mode=clone:stop_duration={diff}",
#                 "-c:v", "libx264", "-c:a", "aac",
#                 "-shortest",
#                 final_output
#             ]
#         elif v_dur > a_dur:
#             # Video is longer: Audio will have silence at end
#             diff = v_dur - a_dur
#             print(f"  Audio is {diff:.2f}s shorter - will have silence at end")
#             cmd = [
#                 "ffmpeg", "-y", "-v", "error",
#                 "-i", video_path,
#                 "-i", audio_path,
#                 "-c:v", "copy", "-c:a", "aac",
#                 "-map", "0:v:0", "-map", "1:a:0",
#                 final_output
#             ]
#         else:
#             # Perfect match
#             print(f"  Durations match perfectly!")
#             cmd = [
#                 "ffmpeg", "-y", "-v", "error",
#                 "-i", video_path,
#                 "-i", audio_path,
#                 "-c:v", "copy", "-c:a", "aac",
#                 final_output
#             ]

#         result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
#         if result.returncode != 0:
#             return f"Error: FFmpeg failed.\nSTDERR: {result.stderr}"
        
#         if not os.path.exists(final_output):
#             return f"Error: Final video was not created at {final_output}"
        
#         # Clean up temporary files
#         try:
#             if os.path.exists(video_path):
#                 os.remove(video_path)
#             if os.path.exists(audio_path):
#                 os.remove(audio_path)
#         except:
#             pass  # Not critical if cleanup fails
        
#         return f"Success! Video created: {final_output}"
    
#     except subprocess.TimeoutExpired:
#         return "Error: FFmpeg timed out (30s limit)"
#     except Exception as e:
#         return f"Error during sync: {str(e)}"

# if __name__ == "__main__":
#     mcp.run(transport="stdio")




#!/usr/bin/env python3
"""
MCP Server for Manim Video Generation
Handles video creation with proper JSON-RPC protocol
"""

import os
import re
import subprocess
import shutil
import glob
import json
import sys
from typing import Dict, Any

# Base directory for outputs
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "media"))
os.makedirs(BASE_DIR, exist_ok=True)

def log(message: str):
    """Log to stderr so it doesn't interfere with JSON-RPC"""
    print(message, file=sys.stderr)

def get_duration(file_path: str) -> float:
    """Gets duration of any media file using ffprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", file_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
        return 0.0
    except Exception as e:
        log(f"Warning: Could not get duration for {file_path}: {e}")
        return 0.0

def execute_manim_code(manim_code: str) -> str:
    """
    Executes Manim code and returns the path to the generated video.
    """
    tmpdir = os.path.join(BASE_DIR, "manim_tmp")
    os.makedirs(tmpdir, exist_ok=True)
    script_path = os.path.join(tmpdir, "scene.py")

    # Clean up the code
    clean_code = manim_code.replace("\\n", "\n").replace("\\t", "\t").strip()
    
    # Remove code fence markers if present
    if clean_code.startswith("```"):
        clean_code = clean_code.split("```")[1]
        if clean_code.startswith("python"):
            clean_code = clean_code[6:]
    clean_code = clean_code.strip().rstrip("```").strip()
    
    # Write the code to file
    with open(script_path, "w") as f:
        f.write(clean_code)
    
    # Extract scene class name
    match = re.search(r"class\s+(\w+)\(Scene\):", clean_code)
    if not match:
        return "Error: No Scene class found in code. Code must contain 'class YourSceneName(Scene):'"
    
    scene = match.group(1)
    log(f"Rendering scene: {scene}")

    # Run Manim
    try:
        result = subprocess.run(
            ["manim", "-ql", "--media_dir", tmpdir, script_path, scene],
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode == 0:
            # Find the generated video
            videos = glob.glob(os.path.join(tmpdir, "videos", "**", f"{scene}.mp4"), recursive=True)
            final_videos = [v for v in videos if "partial_movie_files" not in v]
            
            if final_videos:
                dest = os.path.join(BASE_DIR, f"{scene}_temp.mp4")
                shutil.move(final_videos[0], dest)
                log(f"Video created at: {dest}")
                return dest
            else:
                return f"Error: Video file not found after rendering. Output: {result.stdout}"
        else:
            return f"Error: Manim rendering failed.\nSTDERR: {result.stderr}\nSTDOUT: {result.stdout}"
    
    except subprocess.TimeoutExpired:
        return "Error: Manim rendering timed out (60s limit)"
    except Exception as e:
        return f"Error: {str(e)}"

def create_video_with_narration(
    manim_code: str, 
    narration_text: str, 
    output_name: str = "final"
) -> str:
    """
    Creates a Manim video and optionally adds narration with perfect synchronization.
    """
    log(f"[1/4] Generating video for: {output_name}")
    
    # 1. Generate Video
    video_path = execute_manim_code(manim_code)
    if video_path.startswith("Error"):
        return video_path

    if not os.path.exists(video_path):
        return f"Error: Video was not created at {video_path}"

    # 2. Handle narration
    if not narration_text or narration_text.strip() == "":
        # No narration - just copy the video to output
        log(f"[2/4] No narration provided, using video as-is")
        final_output = os.path.join(BASE_DIR, f"{output_name}_synced.mp4")
        shutil.copy(video_path, final_output)
        return f"Success! Video created: {final_output}"
    
    # 3. Generate Audio
    log(f"[2/4] Generating narration audio...")
    try:
        from gtts import gTTS
        audio_path = os.path.join(BASE_DIR, f"{output_name}.mp3")
        gTTS(text=narration_text, lang='en', slow=False).save(audio_path)
    except Exception as e:
        return f"Error generating audio: {str(e)}"

    if not os.path.exists(audio_path):
        return f"Error: Audio was not created at {audio_path}"

    # 4. Get Durations
    log(f"[3/4] Calculating durations...")
    v_dur = get_duration(video_path)
    a_dur = get_duration(audio_path)
    
    if v_dur == 0:
        return f"Error: Could not determine video duration for {video_path}"
    if a_dur == 0:
        return f"Error: Could not determine audio duration for {audio_path}"
    
    log(f"  Video duration: {v_dur:.2f}s")
    log(f"  Audio duration: {a_dur:.2f}s")
    
    final_output = os.path.join(BASE_DIR, f"{output_name}_synced.mp4")

    # 5. Perfect Sync Logic using FFmpeg
    log(f"[4/4] Syncing audio and video...")
    
    try:
        if v_dur < a_dur:
            # Video is shorter: Freeze the last frame
            diff = a_dur - v_dur
            log(f"  Video is {diff:.2f}s shorter - padding with last frame")
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-i", video_path,
                "-i", audio_path,
                "-vf", f"tpad=stop_mode=clone:stop_duration={diff}",
                "-c:v", "libx264", "-c:a", "aac",
                "-shortest",
                final_output
            ]
        elif v_dur > a_dur:
            # Video is longer: Audio will have silence at end
            diff = v_dur - a_dur
            log(f"  Audio is {diff:.2f}s shorter - will have silence at end")
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-i", video_path,
                "-i", audio_path,
                "-c:v", "copy", "-c:a", "aac",
                "-map", "0:v:0", "-map", "1:a:0",
                final_output
            ]
        else:
            # Perfect match
            log(f"  Durations match perfectly!")
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-i", video_path,
                "-i", audio_path,
                "-c:v", "copy", "-c:a", "aac",
                final_output
            ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode != 0:
            return f"Error: FFmpeg failed.\nSTDERR: {result.stderr}"
        
        if not os.path.exists(final_output):
            return f"Error: Final video was not created at {final_output}"
        
        # Clean up temporary files
        try:
            if os.path.exists(video_path):
                os.remove(video_path)
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass  # Not critical if cleanup fails
        
        return f"Success! Video created: {final_output}"
    
    except subprocess.TimeoutExpired:
        return "Error: FFmpeg timed out (30s limit)"
    except Exception as e:
        return f"Error during sync: {str(e)}"

def handle_request(request: Dict[str, Any]) -> Dict[str, Any]:
    """Handle JSON-RPC request"""
    try:
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        
        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            
            log(f"Calling tool: {tool_name}")
            log(f"Arguments: {json.dumps(arguments, indent=2)}")
            
            if tool_name == "create_video_with_narration":
                result = create_video_with_narration(
                    manim_code=arguments.get("manim_code", ""),
                    narration_text=arguments.get("narration_text", ""),
                    output_name=arguments.get("output_name", "final")
                )
                
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                }
            elif tool_name == "execute_manim_code":
                result = execute_manim_code(
                    manim_code=arguments.get("manim_code", "")
                )
                
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                }
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Unknown tool: {tool_name}"
                    }
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32601,
                    "message": f"Unknown method: {method}"
                }
            }
            
    except Exception as e:
        log(f"Error handling request: {e}")
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {
                "code": -32603,
                "message": f"Internal error: {str(e)}"
            }
        }

def main():
    """Main entry point for stdio-based JSON-RPC server"""
    log("MCP Server starting...")
    
    try:
        # Read from stdin
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            
            log(f"Received request: {line}")
            
            try:
                request = json.loads(line)
                response = handle_request(request)
                
                # Write response to stdout
                print(json.dumps(response), flush=True)
                log(f"Sent response: {json.dumps(response)}")
                
            except json.JSONDecodeError as e:
                log(f"Invalid JSON: {e}")
                error_response = {
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32700,
                        "message": f"Parse error: {str(e)}"
                    }
                }
                print(json.dumps(error_response), flush=True)
                
    except KeyboardInterrupt:
        log("Server stopped by user")
    except Exception as e:
        log(f"Server error: {e}")

if __name__ == "__main__":
    main()