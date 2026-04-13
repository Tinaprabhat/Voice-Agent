"""
Text Summarization Tool.
Uses Ollama to summarize text content.
"""

import requests
from config import OLLAMA_MODEL, OLLAMA_BASE_URL


SUMMARIZE_PROMPT = """Summarize the following text concisely. Keep the key points and main ideas.
If the text is very short, provide a brief restatement.

Text to summarize:
\"\"\"
{text}
\"\"\"

Summary:"""


def summarize_text(text: str) -> dict:
    """
    Summarizes given text using Ollama.
    
    Args:
        text: Text content to summarize
    
    Returns:
        dict with summary result
    """
    if not text or not text.strip():
        return {
            "success": False,
            "action": "Summarize Text",
            "result": "No text provided to summarize.",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Empty input"
        }

    prompt = SUMMARIZE_PROMPT.format(text=text)

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 500,
                }
            },
            timeout=120,
        )

        if response.status_code != 200:
            return {
                "success": False,
                "action": "Summarize Text",
                "result": f"Ollama error: {response.text}",
                "file_path": None,
                "needs_confirmation": False,
                "error": f"Status {response.status_code}"
            }

        summary = response.json().get("response", "").strip()

        if not summary:
            return {
                "success": False,
                "action": "Summarize Text",
                "result": "LLM returned an empty summary.",
                "file_path": None,
                "needs_confirmation": False,
                "error": "Empty summary"
            }

        return {
            "success": True,
            "action": "Summarize Text",
            "result": summary,
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }

    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "action": "Summarize Text",
            "result": "Cannot connect to Ollama.",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Ollama connection failed"
        }
    except Exception as e:
        return {
            "success": False,
            "action": "Summarize Text",
            "result": f"Error: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e)
        }
