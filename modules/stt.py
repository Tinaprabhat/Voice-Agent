"""
Speech-to-Text module using Groq Whisper API.
Converts audio (mic or file) to text.
"""

import requests
import tempfile
import os
from config import GROQ_API_KEY, GROQ_STT_MODEL, GROQ_STT_URL


def transcribe_audio(audio_bytes: bytes, filename: str = "audio.wav") -> dict:
    """
    Sends audio bytes to Groq Whisper API and returns transcription.
    
    Args:
        audio_bytes: Raw audio bytes
        filename: Original filename (used for format detection)
    
    Returns:
        dict: {"success": bool, "text": str, "error": str|None}
    """
    if not GROQ_API_KEY or GROQ_API_KEY == "your_groq_api_key_here":
        return {
            "success": False,
            "text": "",
            "error": "GROQ_API_KEY not set. Please add it to your .env file."
        }

    try:
        # Write bytes to temp file (Groq API needs a file)
        suffix = os.path.splitext(filename)[1] or ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        # Call Groq API
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
        }
        
        ext = os.path.splitext(filename)[1].lstrip(".").lower() or "webm"
        mime_map = {"wav": "audio/wav", "mp3": "audio/mpeg", "m4a": "audio/mp4",
                    "ogg": "audio/ogg", "webm": "audio/webm", "flac": "audio/flac"}
        mime_type = mime_map.get(ext, "audio/webm")

        with open(tmp_path, "rb") as audio_file:
            files = {
                "file": (filename, audio_file, mime_type),
            }
            data = {
                "model": GROQ_STT_MODEL,
                "language": "en",
                "response_format": "json",
            }
            
            response = requests.post(
                GROQ_STT_URL,
                headers=headers,
                files=files,
                data=data,
                timeout=30,
            )

        # Cleanup temp file
        os.unlink(tmp_path)

        if response.status_code == 200:
            result = response.json()
            text = result.get("text", "").strip()
            if not text:
                return {
                    "success": False,
                    "text": "",
                    "error": "Audio was transcribed but no speech was detected."
                }
            return {"success": True, "text": text, "error": None}
        else:
            return {
                "success": False,
                "text": "",
                "error": f"Groq API error ({response.status_code}): {response.text}"
            }

    except requests.exceptions.Timeout:
        return {
            "success": False,
            "text": "",
            "error": "STT request timed out. Please try again."
        }
    except Exception as e:
        return {
            "success": False,
            "text": "",
            "error": f"STT error: {str(e)}"
        }
