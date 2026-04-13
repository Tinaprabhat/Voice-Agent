"""
Code Generation Tool.
Uses Ollama to generate code and saves it to output/ folder.
"""

import requests
from config import OLLAMA_MODEL, OLLAMA_BASE_URL, OUTPUT_DIR
from tools.file_ops import _sanitize_filename, _generate_filename


CODE_GEN_PROMPT = """You are a code generator. Write clean, well-commented, production-quality code.

Task: {description}

Rules:
1. Write ONLY the code. No explanations, no markdown fences, no preamble.
2. Include appropriate comments and docstrings.
3. Use best practices for the language.
4. Make the code complete and runnable.
5. Include necessary imports at the top.

Write the code now:
"""


def generate_code(filename: str = None, description: str = "", session_history: list = None) -> dict:
    """
    Generates code using Ollama and prepares to save it.
    
    Args:
        filename: Target filename
        description: What the code should do
        session_history: Previous interactions for context
    
    Returns:
        dict with generated code and confirmation request
    """
    if not description:
        return {
            "success": False,
            "action": "Generate Code",
            "result": "No description provided for code generation.",
            "file_path": None,
            "needs_confirmation": True,
            "error": "Missing description"
        }

    # Generate filename if not provided
    if not filename:
        filename = _generate_filename(description)
    filename = _sanitize_filename(filename)

    # Call Ollama for code generation
    prompt = CODE_GEN_PROMPT.format(description=description)
    
    # Add context from history if available
    if session_history:
        recent_context = []
        for h in session_history[-3:]:
            if h.get("intent") == "write_code":
                recent_context.append(f"Previously generated: {h.get('text', '')}")
        if recent_context:
            prompt = "Context from recent actions:\n" + "\n".join(recent_context) + "\n\n" + prompt

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 1500,
                }
            },
            timeout=120,  # Code gen can take longer on CPU
        )

        if response.status_code != 200:
            return {
                "success": False,
                "action": "Generate Code",
                "result": f"Ollama error: {response.text}",
                "file_path": None,
                "needs_confirmation": False,
                "error": f"Ollama returned status {response.status_code}"
            }

        generated_code = response.json().get("response", "")
        
        # Clean up code: remove markdown fences if LLM added them
        generated_code = _clean_code_output(generated_code)

        if not generated_code.strip():
            return {
                "success": False,
                "action": "Generate Code",
                "result": "LLM returned empty code.",
                "file_path": None,
                "needs_confirmation": False,
                "error": "Empty code generation"
            }

        file_path = OUTPUT_DIR / filename

        # Return with confirmation needed (Human-in-the-Loop)
        return {
            "success": True,
            "action": f"Generate Code: {filename}",
            "result": generated_code,
            "file_path": str(file_path),
            "needs_confirmation": True,
            "error": None,
            "pending_operation": {
                "type": "write_code",
                "path": str(file_path),
                "filename": filename,
                "content": generated_code,
            }
        }

    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "action": "Generate Code",
            "result": "Cannot connect to Ollama. Is it running?",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Ollama connection failed"
        }
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "action": "Generate Code",
            "result": "Code generation timed out. Try a simpler request.",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Timeout"
        }
    except Exception as e:
        return {
            "success": False,
            "action": "Generate Code",
            "result": f"Error: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e)
        }


def execute_code_save(pending_op: dict) -> dict:
    """
    Saves generated code to file after user confirmation.
    """
    try:
        file_path = pending_op["path"]
        content = pending_op["content"]
        filename = pending_op["filename"]

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "success": True,
            "action": f"Saved Code: {filename}",
            "result": f"Code saved to output/{filename}",
            "file_path": file_path,
            "needs_confirmation": False,
            "error": None,
        }
    except Exception as e:
        return {
            "success": False,
            "action": "Save Code",
            "result": f"Failed to save: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e),
        }


def _clean_code_output(code: str) -> str:
    """Remove markdown code fences and extra whitespace from LLM output."""
    code = code.strip()
    
    # Remove ```python or ```language blocks
    if code.startswith("```"):
        lines = code.split("\n")
        # Remove first line (```python)
        lines = lines[1:]
        # Remove last line if it's ```
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        code = "\n".join(lines)
    
    return code.strip()
