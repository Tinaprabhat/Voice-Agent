"""
System Shell Tool.
Executes shell commands on the local machine via subprocess.
REQUIRES explicit user permission grant before first use.

Safety layers:
  1. Blocked-command list (destructive / dangerous commands always denied).
  2. All commands run from the project root (not /).
  3. 30-second hard timeout per command.
  4. stderr is captured and surfaced.
"""

import subprocess
import re
import requests
import json
from pathlib import Path
from config import OLLAMA_MODEL, OLLAMA_BASE_URL

# Project root — commands run relative to here
_PROJECT_ROOT = str(Path(__file__).parent.parent)

# Patterns that are always denied regardless of permission
_BLOCKED = [
    r"rm\s+-rf\s+[/~]",        # rm -rf / or ~/
    r"rm\s+-rf\s+\*",          # rm -rf *
    r"deltree",                  # Windows legacy
    r"format\s+[a-z]:",         # format C:
    r"mkfs",                     # format Linux
    r"dd\s+if=/dev/zero",       # disk wipe
    r":\(\)\{.*\}",             # fork bomb
    r"shutdown",
    r"reboot",
    r"halt",
    r"poweroff",
    r"rmdir\s+/s\s+/q\s+[a-z]:",  # Windows rmdir /s /q C:
]

_EXTRACT_PROMPT = """\
Extract the exact shell command from this request. Return ONLY the command string, nothing else.

Request: "{description}"

If the request is ambiguous, return a safe read-only command that best matches the intent.
Return ONLY the command, no explanation, no quotes.
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_system_command(description: str, params: dict = None) -> dict:
    """
    Parse a natural-language request into a shell command and run it.

    Args:
        description: Natural language description of what to run.
        params: Optional params dict (content key used as raw command if present).
    """
    if not description or not description.strip():
        return _err("System Command", "No command provided.", "Empty input")

    # Block on the raw input first — before any LLM transformation
    raw_block = _check_blocked(description)
    if raw_block:
        return _err(
            "System Command",
            f"Command blocked for safety: `{description.strip()}`",
            "Blocked",
        )

    # Prefer the LLM-extracted command stored in params["content"] by the
    # intent classifier; fall back to Ollama extraction only for NL descriptions.
    raw_cmd = (params or {}).get("content") or ""
    if raw_cmd.strip():
        command = raw_cmd.strip()
    elif _looks_like_command(description):
        command = description.strip()
    else:
        command = _extract_command(description)

    if not command:
        return _err("System Command", "Could not determine a command to run.", "Parse failed")

    # Block again on the resolved command
    blocked_reason = _check_blocked(command)
    if blocked_reason:
        return _err(
            "System Command",
            f"Command blocked for safety: `{command}`",
            "Blocked",
        )

    # Execute
    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=_PROJECT_ROOT,
        )
    except subprocess.TimeoutExpired:
        return _err("System Command", f"Command timed out after 30 s:\n$ {command}", "Timeout")
    except Exception as e:
        return _err("System Command", f"Failed to run command: {e}", str(e))

    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    output = stdout or stderr or "(no output)"

    if proc.returncode == 0:
        return {
            "success": True,
            "action": f"Run: {command[:70]}",
            "result": f"$ {command}\n\n{output}",
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }
    else:
        return {
            "success": False,
            "action": f"Run: {command[:70]}",
            "result": f"$ {command}\n\nExit code {proc.returncode}:\n{output}",
            "file_path": None,
            "needs_confirmation": False,
            "error": f"Exit code {proc.returncode}",
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_command(description: str) -> str:
    """
    Use Ollama to extract the actual shell command from a natural language request.
    Falls back to returning the description itself if Ollama is unavailable.
    """
    prompt = _EXTRACT_PROMPT.format(description=description)
    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.0, "num_predict": 80},
            },
            timeout=30,
        )
        if resp.status_code == 200:
            cmd = resp.json().get("response", "").strip()
            # Strip any surrounding quotes or backticks the model might add
            cmd = cmd.strip("`\"'")
            # Take only the first line (in case model adds explanation)
            cmd = cmd.split("\n")[0].strip()
            if cmd:
                return cmd
    except Exception:
        pass

    # Fallback: return the description as-is (user may have typed a real command)
    return description.strip()


def _looks_like_command(text: str) -> bool:
    """
    Heuristic: return True when the text looks like a literal shell command
    rather than a natural-language description.
    Examples that return True:  "git status", "ls -la", "echo hello", "python app.py"
    Examples that return False: "run git status in the terminal please"
    """
    text = text.strip()
    # NL indicators: sentence-ending punctuation, multi-clause structure, or
    # common NL words that imply a description rather than a command.
    nl_words = {"run", "execute", "please", "can you", "terminal", "shell",
                "command", "in the", "for me", "would you"}
    lower = text.lower()
    if any(w in lower for w in nl_words):
        return False
    # Short texts with no spaces-heavy structure are likely direct commands
    words = text.split()
    return len(words) <= 6


def _check_blocked(command: str) -> str:
    """Return a reason string if the command is blocked, else empty string."""
    cmd_lower = command.lower()
    for pattern in _BLOCKED:
        if re.search(pattern, cmd_lower):
            return f"matches blocked pattern: {pattern}"
    return ""


def _err(action: str, message: str, error: str) -> dict:
    return {
        "success": False,
        "action": action,
        "result": message,
        "file_path": None,
        "needs_confirmation": False,
        "error": error,
    }
