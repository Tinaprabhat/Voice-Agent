"""
Intent Classification module using Ollama (Phi-3 Mini).
Combines few-shot prompting with a hardcoded keyword scorer so the
model's irregular output is caught and corrected.

Classification strategy
-----------------------
1. keyword_classify() scores the text instantly using rule-based keywords.
2. The LLM (Phi-3) is called with few-shot examples to produce JSON.
3. Results are blended:
   - Both agree → confidence boosted.
   - LLM uncertain (< 0.55) → keyword result wins if its score is higher.
   - LLM fails to return valid JSON → keyword result is used directly.
"""

import json
import requests
from config import OLLAMA_MODEL, OLLAMA_BASE_URL, SUPPORTED_INTENTS


# ── Hardcoded keyword rules ────────────────────────────────────────────────────
# Each entry: ([trigger phrases], intent_string, base_confidence_score)
# Phrases are matched as substrings on lower-cased input.
# Rules are evaluated in order; the first match per rule wins for that rule.
# The rule with the highest score across all matches is returned.

KEYWORD_RULES: list[tuple[list[str], str, float]] = [
    # write_code — clear coding signals
    (
        [
            "write code", "generate code", "create code", "write a script",
            "create a script", "write a function", "make a function",
            "write a program", "create a program", "write me a", "make me a",
            "generate a function", "create a class", "implement a", "build a",
            "code for", "code that", "python script", "javascript function",
            "flask app", "django", "react component", "node.js", "nodejs",
            "sql query", "bash script", "shell script", "html page",
        ],
        "write_code",
        0.78,
    ),
    # create_file — file/folder creation without code
    (
        [
            "create a file", "make a file", "new file", "create file",
            "touch ", "create a folder", "new folder", "make folder",
            "create an empty", "make an empty",
        ],
        "create_file",
        0.82,
    ),
    # summarize
    (
        [
            "summarize", "summary", "condense", "shorten", "tldr", "tl;dr",
            "brief me", "in brief", "give me a summary", "sum up",
            "short version", "make it shorter",
        ],
        "summarize",
        0.85,
    ),
    # calendar — scheduling and reminders
    (
        [
            "set reminder", "set a reminder", "remind me", "add event",
            "create event", "schedule meeting", "schedule a", "book a",
            "calendar", "appointment", "upcoming events", "show events",
            "list events", "what's on", "what is on", "my schedule",
        ],
        "calendar",
        0.83,
    ),
    # web_search — explicit search requests
    (
        [
            "search for", "search the web", "google", "look up", "find online",
            "web search", "search online", "browse for", "find information about",
            "search about", "look online",
        ],
        "web_search",
        0.85,
    ),
    # system_commands — shell / terminal execution
    (
        [
            "run command", "execute command", "run this command", "terminal",
            "shell command", "run in terminal", "execute in shell", "open terminal",
            "run script", "execute script", "run the script", "bash ",
            "cmd ", "powershell", "list directory", "list files",
        ],
        "system_commands",
        0.82,
    ),
    # general_chat — weakest signal, acts as soft fallback
    (
        [
            "what is", "what are", "how do", "how does", "why does", "explain",
            "tell me", "can you", "hello", "hi ", "hey ", "thanks", "thank you",
            "help me understand", "what's", "who is", "where is", "when did",
            "is it", "are there", "difference between",
        ],
        "general_chat",
        0.60,
    ),
]


def keyword_classify(text: str) -> tuple[str, float]:
    """
    Fast, deterministic intent classifier based on keyword rules.

    Returns:
        (intent_string, confidence_score)  — score is 0.0 if nothing matched.
    """
    text_lower = text.lower()
    best_intent: str | None = None
    best_score: float = 0.0

    for keywords, intent, base_score in KEYWORD_RULES:
        for kw in keywords:
            if kw in text_lower:
                if base_score > best_score:
                    best_score = base_score
                    best_intent = intent
                break  # first match for this rule is enough

    return (best_intent or "general_chat"), best_score


# ── Few-shot examples embedded in the prompt ──────────────────────────────────
# Six diverse examples so Phi-3 understands the exact JSON schema expected.

FEW_SHOT_EXAMPLES = """\
Examples (output JSON only, nothing else):

User: "write code" → write a python script that reads a csv file
{"intent": "write_code", "params": {"filename": "csv_reader.py", "description": "Python script that reads a CSV file", "content": null}, "confidence": 0.95}

User: "create file" → create a new file called notes.txt
{"intent": "create_file", "params": {"filename": "notes.txt", "description": "Create a new empty notes file", "content": null}, "confidence": 0.92}

User: "summarize" → summarize this: The quick brown fox jumps over the lazy dog
{"intent": "summarize", "params": {"filename": null, "description": "Summarize given text", "content": "The quick brown fox jumps over the lazy dog"}, "confidence": 0.97}

User: "chat" → hey what is machine learning
{"intent": "general_chat", "params": {"filename": null, "description": "User asking about machine learning", "content": null}, "confidence": 0.90}

User: "write code" → make me a javascript debounce function
{"intent": "write_code", "params": {"filename": "debounce.js", "description": "JavaScript debounce utility function", "content": null}, "confidence": 0.93}

User: "write code" → build a REST API in python using flask
{"intent": "write_code", "params": {"filename": "api.py", "description": "REST API in Python using Flask", "content": null}, "confidence": 0.91}

User: "calendar" → set reminder for April 15 team meeting
{"intent": "calendar", "params": {"filename": null, "description": "Set reminder for April 15 team meeting", "content": null}, "confidence": 0.94}

User: "calendar" → show my upcoming events
{"intent": "calendar", "params": {"filename": null, "description": "List all upcoming events", "content": null}, "confidence": 0.92}

User: "web search" → search for latest python tutorials
{"intent": "web_search", "params": {"filename": null, "description": "latest python tutorials", "content": "latest python tutorials"}, "confidence": 0.95}

User: "run command" → run git status in terminal
{"intent": "system_commands", "params": {"filename": null, "description": "Run git status", "content": "git status"}, "confidence": 0.93}
"""


# ── Prompt template ────────────────────────────────────────────────────────────

INTENT_PROMPT_TEMPLATE = """\
You are an intent classifier for a voice-controlled AI agent.
Return ONLY a valid JSON object — no markdown fences, no explanation.

Supported intents:
- "create_file"     : user wants an empty file or folder created.
- "write_code"      : user wants code generated and saved to a file.
- "summarize"       : user wants text condensed or summarised.
- "general_chat"    : general questions, greetings, conversation.
- "calendar"        : user wants to add a reminder/event or list their schedule.
- "web_search"      : user explicitly wants to search the web for information.
- "system_commands" : user wants to run a shell/terminal command.

Classification rules:
1. Code generation + save → "write_code".
2. Empty file only (no code) → "create_file".
3. Any form of summarising/condensing → "summarize".
4. Reminder, event, schedule, appointment → "calendar".
5. "Search for / google / look up" → "web_search".
6. Run/execute a shell command → "system_commands".
7. Default fallback → "general_chat".
8. Always include a filename with extension for file/code intents; null otherwise.

{few_shot_examples}
{history_context}

Now classify this command:
User: "{user_text}"

Respond with ONLY this JSON structure:
{{
    "intent": "<create_file | write_code | summarize | general_chat>",
    "params": {{
        "filename": "<filename.ext or null>",
        "description": "<what the user wants>",
        "content": "<specific content mentioned, or null>"
    }},
    "confidence": <float from 0.0 to 1.0>
}}
"""


# ── Public API ─────────────────────────────────────────────────────────────────

def classify_intent(user_text: str, session_history: list = None) -> dict:
    """
    Classifies user intent using keyword scoring + Ollama Phi-3 (few-shot).

    Returns:
        {
            "success": bool,
            "intent": str,
            "params": dict,
            "confidence": float,
            "keyword_intent": str,    # what keyword rules suggested
            "keyword_score": float,
            "error": str | None,
        }
    """
    if not user_text.strip():
        return {
            "success": False,
            "intent": "general_chat",
            "params": {},
            "confidence": 0.0,
            "keyword_intent": "general_chat",
            "keyword_score": 0.0,
            "error": "Empty input text.",
        }

    # ── Stage 1: fast keyword classification ──────────────────────────────────
    kw_intent, kw_score = keyword_classify(user_text)

    # ── Stage 2: build LLM prompt ─────────────────────────────────────────────
    history_context = ""
    if session_history:
        recent = session_history[-5:]
        lines = [
            f'- "{h.get("text", "")}" -> {h.get("intent", "unknown")}'
            for h in recent
        ]
        history_context = "Recent history (for context only):\n" + "\n".join(lines)

    prompt = INTENT_PROMPT_TEMPLATE.format(
        few_shot_examples=FEW_SHOT_EXAMPLES,
        history_context=history_context,
        user_text=user_text,
    )

    # ── Stage 3: call Ollama ──────────────────────────────────────────────────
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.05,   # near-deterministic
                    "num_predict": 250,
                },
            },
            timeout=120,
        )
    except requests.exceptions.ConnectionError:
        # Ollama is offline — fall back to keyword only
        return {
            "success": False,
            "intent": kw_intent,
            "params": {"description": user_text},
            "confidence": kw_score * 0.85,   # slight penalty: no LLM confirmation
            "keyword_intent": kw_intent,
            "keyword_score": kw_score,
            "error": "Cannot connect to Ollama. Keyword fallback used. Start with: ollama serve",
        }
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "intent": kw_intent,
            "params": {"description": user_text},
            "confidence": kw_score * 0.85,
            "keyword_intent": kw_intent,
            "keyword_score": kw_score,
            "error": "Ollama timed out. Keyword fallback used.",
        }
    except Exception as e:
        return {
            "success": False,
            "intent": kw_intent,
            "params": {"description": user_text},
            "confidence": kw_score * 0.85,
            "keyword_intent": kw_intent,
            "keyword_score": kw_score,
            "error": f"Unexpected error: {e}",
        }

    if response.status_code != 200:
        return {
            "success": False,
            "intent": kw_intent,
            "params": {"description": user_text},
            "confidence": kw_score * 0.85,
            "keyword_intent": kw_intent,
            "keyword_score": kw_score,
            "error": f"Ollama HTTP {response.status_code}: {response.text[:200]}",
        }

    raw_response = response.json().get("response", "")
    parsed = _parse_llm_json(raw_response)

    # ── Stage 4: blend keyword + LLM ─────────────────────────────────────────
    if parsed:
        llm_intent = parsed.get("intent", "general_chat")
        if llm_intent not in SUPPORTED_INTENTS:
            llm_intent = "general_chat"

        llm_confidence = float(parsed.get("confidence", 0.5))
        llm_params = parsed.get("params", {"description": user_text})

        if kw_score > 0 and kw_intent == llm_intent:
            # Perfect agreement — blend scores, minor boost
            blended = min(1.0, llm_confidence * 0.70 + kw_score * 0.30 + 0.05)
            final_intent = llm_intent
            final_params = llm_params

        elif kw_score > 0 and llm_confidence < 0.55 and kw_score > llm_confidence:
            # LLM is uncertain and keyword is more confident → trust keyword
            final_intent = kw_intent
            final_params = llm_params  # keep LLM-extracted params (richer)
            blended = kw_score * 0.90  # slight discount for override

        else:
            # LLM wins; keyword just noted
            final_intent = llm_intent
            final_params = llm_params
            blended = llm_confidence

        return {
            "success": True,
            "intent": final_intent,
            "params": final_params,
            "confidence": round(blended, 3),
            "keyword_intent": kw_intent,
            "keyword_score": round(kw_score, 3),
            "error": None,
            "raw_response": raw_response,
        }

    # LLM returned unparseable output — keyword is our only signal
    return {
        "success": True,
        "intent": kw_intent,
        "params": {"description": user_text},
        "confidence": round(kw_score * 0.80, 3),   # discount: no structural params
        "keyword_intent": kw_intent,
        "keyword_score": round(kw_score, 3),
        "error": "LLM response unparseable — keyword classification used.",
        "raw_response": raw_response,
    }


# ── Internal helpers ───────────────────────────────────────────────────────────

def _parse_llm_json(raw: str) -> dict | None:
    """Extract valid JSON from a raw LLM response string."""
    text = raw.strip()

    # Strip markdown fences
    if "```json" in text:
        text = text.split("```json", 1)[1]
        text = text.split("```", 1)[0] if "```" in text else text
    elif "```" in text:
        text = text.split("```", 1)[1]
        text = text.split("```", 1)[0] if "```" in text else text

    # Try direct parse
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Find the outermost {...} block
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass

    return None
