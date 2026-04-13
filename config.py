"""
Central configuration for Voice Agent.
Loads environment variables and provides defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --- Paths ---
PROJECT_ROOT = Path(__file__).parent
OUTPUT_DIR = PROJECT_ROOT / os.getenv("OUTPUT_DIR", "output")
LOG_DIR = PROJECT_ROOT / "logs"

# Ensure output dir exists
OUTPUT_DIR.mkdir(exist_ok=True)

# --- Groq API (STT) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_STT_MODEL = "whisper-large-v3-turbo"
GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"

# --- Ollama (LLM) ---
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# --- Supported Intents ---
SUPPORTED_INTENTS = [
    "create_file",
    "write_code",
    "summarize",
    "general_chat",
    "calendar",
    "web_search",
    "system_commands",
]

# --- Safety ---
MAX_FILENAME_LENGTH = 100
ALLOWED_EXTENSIONS = [".py", ".txt", ".md", ".json", ".csv", ".html", ".css", ".js", ".yaml", ".yml"]
