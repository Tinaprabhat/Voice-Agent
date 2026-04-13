"""
General Chat Tool.
Handles general conversation using Ollama.
"""

import requests
from config import OLLAMA_MODEL, OLLAMA_BASE_URL


def general_chat(user_text: str, session_history: list = None) -> dict:
    """
    Handles general chat using Ollama.
    """
    if not user_text.strip():
        return {
            "success": True,
            "action": "General Chat",
            "result": "Hello! How can I help you today?",
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }

    # Build history context
    history_context = ""
    if session_history and len(session_history) > 0:
        recent = session_history[-5:]
        lines = []
        for h in recent:
            lines.append(f"User: {h.get('text', '')}")
            lines.append(f"Assistant action: {h.get('action', 'responded')}")
        history_context = "Recent conversation:\n" + "\n".join(lines)

    prompt = (
        "You are a helpful AI assistant in a voice-controlled agent system.\n"
        "Respond naturally and concisely.\n\n"
        f"{history_context}\n\n"
        f"User: {user_text}\n\n"
        "Assistant:"
    )

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 500,
                }
            },
            timeout=120,
        )

        if response.status_code != 200:
            return {
                "success": False,
                "action": "General Chat",
                "result": f"Ollama error: {response.text}",
                "file_path": None,
                "needs_confirmation": False,
                "error": f"Status {response.status_code}",
            }

        reply = response.json().get("response", "").strip()

        if not reply:
            reply = "I received your message but could not generate a response. Please try again."

        return {
            "success": True,
            "action": "General Chat",
            "result": reply,
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }

    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "action": "General Chat",
            "result": "Cannot connect to Ollama. Is it running? Start with: ollama serve",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Ollama connection failed",
        }
    except Exception as e:
        return {
            "success": False,
            "action": "General Chat",
            "result": f"Error: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e),
        }
