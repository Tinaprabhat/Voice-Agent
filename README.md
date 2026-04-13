# 🎙️ Voice-Controlled Local AI Agent

A voice-controlled AI agent that accepts audio input, classifies user intent, executes local tools, and displays the entire pipeline in a clean UI.

## 🏗️ Architecture

```
Audio Input (Mic / Upload / Text)
        │
        ▼
┌───────────────────────┐
│   Streamlit UI         │
│   (Frontend)           │
└──────────┬────────────┘
           │ audio bytes
           ▼
┌───────────────────────┐
│   STT Module           │
│   (Groq Whisper API)   │
│   audio → text         │
└──────────┬────────────┘
           │ transcribed text
           ▼
┌───────────────────────┐
│   Intent Classifier    │
│   (Ollama Phi-3 Mini)  │
│   text → JSON intent   │
│   + Session Memory     │
└──────────┬────────────┘
           │ {intent, params}
           ▼
┌───────────────────────┐
│   Tool Router          │
│   intent → tool func   │
└──────────┬────────────┘
           │
     ┌─────┼─────┬────────────┐
     ▼     ▼     ▼            ▼
  Create  Code  Summarize   Chat
  File    Gen   Text        Response
     │     │     │            │
     ▼     ▼     ▼            ▼
┌─────────────────────────────────┐
│ ⚠️ Human-in-the-Loop            │
│ Confirmation for file ops       │
└──────────────┬──────────────────┘
               │ confirmed
               ▼
┌─────────────────────────────────┐
│ output/ folder (sandboxed)      │
└──────────────┬──────────────────┘
               ▼
         UI Results Display
```

## 🛠️ Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| **STT** | Groq Whisper API | Free, fast, excellent accuracy. Local Whisper too slow on CPU. |
| **LLM** | Ollama + Phi-3 Mini (3.8B) | Runs locally on CPU, good structured JSON output |
| **UI** | Streamlit | Rapid prototyping, built-in audio support |
| **Language** | Python 3.9+ | Primary development language |

## ⚠️ Hardware Workarounds

This project is built for a **Lenovo ThinkBook (CPU-only, no GPU)**:

1. **STT**: Using Groq Whisper API instead of local Whisper because local inference on CPU is 10-20x slower than real-time, making it impractical for interactive use.
2. **LLM**: Using Phi-3 Mini (3.8B params) via Ollama — the smallest model that reliably produces structured JSON output. Larger models (7B+) are too slow on CPU.
3. **Temperature Settings**: Low temperature (0.1) for intent parsing to ensure consistent JSON output on smaller models.

## 📋 Prerequisites

- **Python 3.9+**
- **Ollama** installed and running
- **Groq API key** (free at https://console.groq.com/keys)

## 🚀 Setup Instructions

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd voice-agent
```

### 2. Create Virtual Environment (Recommended)

```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Linux/Mac
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install & Setup Ollama

Download from: https://ollama.ai/download

```bash
# Start Ollama server
ollama serve

# Pull Phi-3 model (in a new terminal)
ollama pull phi3
```

### 5. Configure Environment

Edit the `.env` file:
```
GROQ_API_KEY=your_actual_groq_key_here
OLLAMA_MODEL=phi3
OLLAMA_BASE_URL=http://localhost:11434
OUTPUT_DIR=output
```

Get your free Groq API key at: https://console.groq.com/keys

### 6. Run System Check

```bash
python setup_check.py
```

This verifies Python, packages, Ollama, API keys, and output directory.

### 7. Launch the App

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`

## 🎯 Supported Intents

| Intent | Description | Example Command |
|--------|------------|----------------|
| `create_file` | Creates an empty file | "Create a new text file called notes" |
| `write_code` | Generates code & saves to file | "Write a Python function for binary search" |
| `summarize` | Summarizes provided text | "Summarize the following paragraph about AI" |
| `general_chat` | General conversation | "What is machine learning?" |

## 🔐 Safety

- All file operations are **sandboxed** to the `output/` folder
- Path traversal is blocked
- Filenames are sanitized (no special characters, length-limited)
- **Human-in-the-Loop**: Confirmation prompt before any file write

## ✨ Bonus Features Implemented

- ✅ **Human-in-the-Loop**: UI confirmation before file creation/code saving
- ✅ **Session Memory**: Chat history maintained across interactions within a session
- ✅ **Graceful Degradation**: Error handling for disconnected Ollama, bad audio, unparseable intents
- ✅ **Text Input Fallback**: Type commands directly if mic is unavailable

## 📁 Project Structure

```
voice-agent/
├── app.py                  # Streamlit entry point
├── config.py               # Central configuration
├── requirements.txt        # Python dependencies
├── setup_check.py          # Pre-flight system check
├── .env                    # API keys (not committed)
├── README.md               # This file
│
├── modules/
│   ├── stt.py              # Groq Whisper STT
│   ├── intent_parser.py    # Ollama Phi-3 intent classifier
│   └── tool_router.py      # Intent → Tool dispatcher
│
├── tools/
│   ├── file_ops.py         # File creation (sandboxed)
│   ├── code_gen.py         # Code generation via Ollama
│   ├── summarizer.py       # Text summarization
│   └── chat.py             # General conversation
│
├── output/                 # Sandboxed output directory
│
└── logs/
    └── project.log         # Project change log
```

## 🧪 Example Usage

1. **Voice**: Click "Record Audio" → say "Create a Python file with a hello world function" → Process
2. **Upload**: Upload a .wav file with your command → Process
3. **Text**: Type "Summarize: Machine learning is a subset of AI..." → Process

## 📝 Models Chosen & Rationale

### Groq Whisper Large V3 Turbo (STT)
- Best accuracy among free STT APIs
- Whisper large-v3-turbo is optimized for speed
- Free tier sufficient for development and demo

### Phi-3 Mini 3.8B (Intent + Code + Chat)
- Smallest model with reliable JSON structured output
- ~4GB RAM — fits comfortably on ThinkBook
- Good code generation quality for its size
- Fast enough on CPU for interactive use (~5-15s per response)

## 📄 License

MIT License
