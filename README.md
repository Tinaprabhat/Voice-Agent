# Voice-Controlled Local AI Agent

A modular, voice-controlled AI agent that processes audio commands through a complete pipeline — speech-to-text, intent classification, and intelligent tool execution — all presented through an interactive Gradio interface.

Built as part of the **Mem0 AI/ML & Generative AI Developer Intern Assignment**.

---

## Table of Contents

- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Supported Tools & Intents](#supported-tools--intents)
- [Hardware Considerations & Model Choice](#hardware-considerations--model-choice)
- [Prerequisites](#prerequisites)
- [Setup Instructions](#setup-instructions)
- [Usage Examples](#usage-examples)
- [Safety & Permissions](#safety--permissions)
- [Project Structure](#project-structure)
- [Bonus Features](#bonus-features)
- [Known Limitations & Future Improvements](#known-limitations--future-improvements)
- [License](#license)

---

## Architecture

The system follows a linear pipeline architecture with a permission-gated tool execution layer. Every audio or text command flows through four stages before producing a result.

```
┌─────────────────────────────────────────────────────────────┐
│                      GRADIO UI LAYER                        │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ 🎤 Mic Input │  │ 📁 File Upload│  │ ⌨️ Text Fallback  │  │
│  └──────┬──────┘  └──────┬───────┘  └────────┬──────────┘  │
│         └────────────┬───┘                    │             │
│                      ▼                        │             │
│              Audio Bytes / Text ───────────────┘             │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
         ┌─────────────────────────┐
         │     STT MODULE          │
         │  Groq Whisper API       │
         │  (whisper-large-v3-     │
         │   turbo)                │
         │  audio → text           │
         └────────────┬────────────┘
                      │ transcribed text
                      ▼
         ┌─────────────────────────┐
         │  INTENT CLASSIFIER      │
         │  Ollama + Phi-3 Mini    │
         │  (3.8B params)          │
         │                         │
         │  • Few-shot examples    │
         │  • Session memory       │
         │  • JSON structured out  │
         │  text → {intent, params}│
         └────────────┬────────────┘
                      │ structured intent
                      ▼
         ┌─────────────────────────┐
         │     TOOL ROUTER         │
         │  Maps intent → tool     │
         │  Checks permissions     │
         └────────────┬────────────┘
                      │
    ┌─────┬─────┬─────┼──────┬──────┬──────┐
    ▼     ▼     ▼     ▼      ▼      ▼      ▼
 📄       💻     📝    💬     📅     🔔     🔍
 Create  Code  Summa- Chat  Calen- Remin- Web
 File    Gen   rize         dar    der   Search
    │     │     │     │      │      │      │
    ▼     ▼     │     │      │      │      │
 ┌──────────┐  │     │      │      │      │
 │⚠️ CONFIRM │  │     │      │      │      │
 │Human-in- │  ▼     ▼      ▼      ▼      ▼
 │the-Loop  │  Direct Response / Execution
 └────┬─────┘
      │ approved
      ▼
 ┌──────────────────┐
 │ output/ folder    │
 │ (sandboxed)       │
 └──────────────────┘
      │
      ▼
 ┌──────────────────────────────────────────┐
 │           GRADIO UI — RESULTS            │
 │  • Transcription     • Detected Intent   │
 │  • Action Taken      • Final Output      │
 │  • Session History   • File Preview      │
 └──────────────────────────────────────────┘
```

**Key architectural decisions:**

1. **Pipeline pattern**: Each stage is independent and testable. If STT fails, the pipeline stops gracefully. If intent parsing fails, it falls back to general chat.
2. **Tool Router as gatekeeper**: All tool calls pass through the router, which checks the permission layer before execution. No tool can bypass this.
3. **Direct Python integrations**: Tools are implemented as plain Python functions, not through MCP or external protocols. This keeps the system lightweight, eliminates Node.js dependencies, and ensures reliable execution on resource-constrained hardware.
4. **Human-in-the-Loop**: File-altering operations (create file, write code) require explicit user confirmation before execution. Non-destructive operations (summarize, chat, web search) execute immediately.

---

## Tech Stack

| Component | Technology | Rationale |
|---|---|---|
| **Speech-to-Text** | Groq Whisper API (whisper-large-v3-turbo) | Free tier, fast inference, best-in-class accuracy. Local Whisper is impractical on CPU (10-20x slower than real-time). |
| **LLM** | Ollama + Phi-3 Mini (3.8B) | Runs locally on CPU within ~4GB RAM. Produces structured JSON output for intent parsing. See [Hardware Considerations](#hardware-considerations--model-choice). |
| **UI Framework** | Gradio | Robust microphone recording, simple API, reliable audio handling across browsers. |
| **Tool Integrations** | Native Python | Direct function calls using standard libraries and APIs — no middleware protocols. |
| **Language** | Python 3.9+ | Primary development and execution language. |

---

## Supported Tools & Intents

The agent currently supports seven distinct intents, each mapped to a dedicated tool module:

| Intent | Tool | Description | Permission Required | Confirmation |
|---|---|---|---|---|
| `create_file` | File Operations | Creates new files/folders in sandboxed `output/` directory | File Operations | Yes |
| `write_code` | Code Generator | Generates code via LLM and saves to file | File Operations | Yes |
| `summarize` | Summarizer | Condenses provided text into key points | Text Processing | No |
| `general_chat` | Chat | Conversational responses, Q&A, general knowledge | Always On | No |
| `add_calendar_event` | Calendar | Creates events via Google Calendar API or `.ics` export | Calendar Access | Yes |
| `set_reminder` | Reminders | Schedules desktop notifications at specified times | Reminders | No |
| `web_search` | Web Search | Searches the web and returns summarized results | Web Search | No |

**Example commands:**

- *"Create a Python file called utils with a retry decorator"* → `write_code`
- *"Summarize this: Machine learning is a subset of AI that..."* → `summarize`
- *"Add a meeting with the design team tomorrow at 3 PM"* → `add_calendar_event`
- *"Remind me to submit the report in 2 hours"* → `set_reminder`
- *"Search for the latest Python 3.13 features"* → `web_search`
- *"What is the difference between REST and GraphQL?"* → `general_chat`

---

## Hardware Considerations & Model Choice

This project is developed and tested on a **Lenovo ThinkBook (CPU-only, no dedicated GPU)**.

### Why Groq Whisper API instead of Local Whisper?

Local Whisper models, even `whisper-tiny`, run at 10-20x slower than real-time on CPU. For an interactive voice agent where responsiveness matters, this latency is unacceptable. Groq's hosted Whisper API provides the same model quality with sub-second response times on their free tier.

### Why Phi-3 Mini (3.8B)?

| Factor | Phi-3 Mini (3.8B) | Llama 3.2 3B | Mistral 7B |
|---|---|---|---|
| **RAM Usage** | ~4 GB | ~4 GB | ~6 GB |
| **CPU Inference Speed** | 5-15s per response | 5-15s per response | 20-40s per response |
| **JSON Structured Output** | Good | Good | Better |
| **Code Generation Quality** | Adequate | Adequate | Strong |

Phi-3 Mini was chosen as the best balance of speed, RAM footprint, and structured output reliability for CPU-only inference. It fits comfortably in available RAM alongside the OS, Gradio server, and other processes.

### Scaling to Better Models

**The system's output quality scales directly with the underlying LLM.** The architecture is model-agnostic — changing the model requires only updating `OLLAMA_MODEL` in the `.env` file.

If running on hardware with more RAM or a GPU:

| Available RAM | Recommended Model | Expected Improvement |
|---|---|---|
| 8 GB | Phi-3 Mini 3.8B (current) | Baseline |
| 12 GB | Llama 3.1 8B | Significantly better code gen and intent accuracy |
| 16+ GB | Mistral 7B / Llama 3.1 8B Q8 | Near-production quality structured output |
| GPU (6GB+ VRAM) | Llama 3.1 8B | Real-time responses (~1-2s) |

No code changes are required — only:
```bash
ollama pull llama3.1
# Then update .env:
OLLAMA_MODEL=llama3.1
```

---

## Prerequisites

Before setup, ensure you have:

- **Python 3.9 or higher** installed and available in PATH
- **Ollama** installed ([download here](https://ollama.ai/download))
- **Groq API key** — free at [console.groq.com/keys](https://console.groq.com/keys)
- **Google Calendar API credentials** (optional, only if using calendar integration)

---

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd voice-agent
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Linux / macOS
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Ollama

```bash
# Start the Ollama server
ollama serve

# In a new terminal, pull the Phi-3 model
ollama pull phi3
```

### 5. Set Up Environment Variables

Edit the `.env` file in the project root:

```env
GROQ_API_KEY=your_actual_groq_api_key
OLLAMA_MODEL=phi3
OLLAMA_BASE_URL=http://localhost:11434
OUTPUT_DIR=output
```

### 6. Run the System Check

```bash
python setup_check.py
```

This script verifies: Python version, installed packages, `.env` configuration, Ollama connectivity, model availability, and output directory permissions.

### 7. Launch the Application

```bash
python app.py
```

The Gradio interface opens at `http://localhost:7860`.

---

## Usage Examples

### Voice Input
1. Click the microphone button in the Gradio interface.
2. Speak your command clearly — e.g., *"Create a Python file with a function to calculate Fibonacci numbers."*
3. Click "Process" to run the pipeline.
4. Review the transcription, detected intent, and generated output.
5. If the action involves file creation, confirm or cancel in the confirmation panel.

### File Upload
1. Upload a `.wav`, `.mp3`, or `.m4a` file containing your spoken command.
2. Click "Process" to run the pipeline.

### Text Input (Fallback)
1. Type your command directly in the text box — e.g., *"Summarize: Transformer models use self-attention mechanisms to..."*
2. Click "Process". This skips STT and goes directly to intent classification.

---

## Safety & Permissions

### Sandboxed File Operations

All file creation and code writing operations are restricted to the `output/` directory within the project. The system enforces this through:

- **Path resolution checks**: Every file path is resolved to its absolute form and validated against the `output/` directory boundary.
- **Path traversal prevention**: Inputs containing `..`, `/`, or `\` in filenames are rejected.
- **Filename sanitization**: Special characters are stripped, lengths are capped, and extensions are validated against an allowlist.

### Permission System

The Gradio sidebar includes toggles for each tool category. Users can enable or disable:

- File Operations (create file, write code)
- Calendar Access
- Reminders
- Web Search
- Text Processing (summarize)
- General Chat (always on)

Disabled tools return a message informing the user to enable the relevant permission. The Tool Router checks permissions before every execution — no tool can bypass this gate.

### Human-in-the-Loop

Operations that modify the filesystem (file creation, code generation) present a confirmation dialog showing exactly what will be written and where, before executing. The user must explicitly approve.

---

## Project Structure

```
voice-agent/
│
├── app.py                      # Gradio application entry point
├── config.py                   # Central configuration & environment loading
├── requirements.txt            # Python dependencies
├── setup_check.py              # Pre-flight system verification
├── .env                        # API keys and model config (not committed)
├── .gitignore                  # Git ignore rules
├── README.md                   # This document
│
├── modules/
│   ├── __init__.py
│   ├── stt.py                  # Speech-to-Text (Groq Whisper API)
│   ├── intent_parser.py        # Intent classification (Ollama Phi-3)
│   └── tool_router.py          # Intent → Tool dispatcher + permissions
│
├── tools/
│   ├── __init__.py
│   ├── file_ops.py             # File/folder creation (sandboxed)
│   ├── code_gen.py             # Code generation via LLM
│   ├── summarizer.py           # Text summarization via LLM
│   ├── chat.py                 # General conversation via LLM
│   ├── calendar_tool.py        # Google Calendar API / .ics creation
│   ├── reminder.py             # Desktop notification scheduling
│   └── web_search.py           # Web search integration
│
├── output/                     # Sandboxed directory for all generated files
│   └── .gitkeep
│
└── logs/
    └── project.log             # Versioned change log
```

---

## Bonus Features

| Feature | Status | Description |
|---|---|---|
| **Human-in-the-Loop** | Implemented | Confirmation dialog before file-altering operations |
| **Session Memory** | Implemented | Full chat history maintained within session, fed as context to LLM |
| **Graceful Degradation** | Implemented | Handles Ollama disconnection, malformed LLM output, bad audio, and unrecognized intents with informative error messages |
| **Text Input Fallback** | Implemented | Type commands directly when microphone is unavailable |
| **Tool Permission System** | Implemented | User-controlled access toggles for each tool category |
| **Multiple Integrated Tools** | Implemented | Seven tools: file ops, code gen, summarizer, chat, calendar, reminders, web search |

---

## Known Limitations & Future Improvements

### Current Limitations

1. **Intent classification consistency**: Phi-3 Mini occasionally misclassifies intents due to the inherent non-determinism of small language models. Few-shot examples and a keyword-based fallback pre-classifier mitigate this, but do not eliminate it entirely.
2. **CPU inference latency**: Responses take 5-15 seconds on CPU. This is acceptable for the current use case but noticeable compared to GPU-accelerated inference.
3. **Single-intent processing**: The system currently processes one intent per command. Compound commands (*"summarize this and save it to a file"*) are planned but not yet implemented.

### Path to Improvement

- **Swap the model**: Upgrading to Llama 3.1 8B or Mistral 7B (on capable hardware) will significantly improve intent accuracy, code generation quality, and response coherence — with zero code changes.
- **Compound command support**: Parse multiple intents from a single input and execute them sequentially.
- **Persistent memory**: Extend session memory to persist across sessions using a local SQLite database.
- **Additional tools**: Email drafting, note-taking, local application launching, and clipboard management.

---

## License

MIT License

---

*Built with Groq, Ollama, and Gradio. Designed for CPU-first deployment.*
