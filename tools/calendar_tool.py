"""
Calendar Tool.
Stores events and reminders in a local JSON file (calendar_events.json).
Uses Ollama to extract structured date/title/time from natural language,
with a regex fallback if Ollama is offline.
"""

import json
import re
import requests
from datetime import datetime, date
from pathlib import Path
from config import OLLAMA_MODEL, OLLAMA_BASE_URL

CALENDAR_FILE = Path(__file__).parent.parent / "calendar_events.json"

# Month name -> number for regex fallback
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}

_EXTRACT_PROMPT = """\
Extract calendar event details from this request. Return ONLY valid JSON.

Request: "{description}"
Today's date: {today}

Rules:
- If the user wants to view/list/show events, set action to "list".
- If the user wants to add/set/schedule/remind/create, set action to "add".
- Resolve relative dates (today, tomorrow, next Monday) using today's date.
- Date format must be YYYY-MM-DD or null.
- Time format must be HH:MM (24h) or null.

Return ONLY this JSON:
{{"action": "add" or "list", "title": "event title", "date": "YYYY-MM-DD or null", "time": "HH:MM or null", "notes": "extra notes or null"}}
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def calendar_action(description: str, params: dict = None) -> dict:
    """Route to add or list based on parsed intent."""
    desc_lower = description.lower()

    # Fast-path list check
    list_words = {"list", "show", "view", "upcoming", "today", "what", "schedule"}
    add_words  = {"add", "set", "create", "schedule", "remind", "new", "book"}
    has_list = any(w in desc_lower for w in list_words)
    has_add  = any(w in desc_lower for w in add_words)

    if has_list and not has_add:
        return _list_events()

    # Ask Ollama to parse structured data
    extracted = _extract_with_llm(description)

    if extracted:
        if extracted.get("action") == "list":
            return _list_events()
        return _add_event(
            title=extracted.get("title") or description[:60],
            date_str=extracted.get("date"),
            time_str=extracted.get("time"),
            notes=extracted.get("notes"),
            raw=description,
        )

    # Regex fallback — try to find a date pattern
    date_str = _regex_date(description)
    return _add_event(
        title=_strip_date_words(description)[:80],
        date_str=date_str,
        time_str=None,
        notes=None,
        raw=description,
    )


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

def _extract_with_llm(description: str):
    today = date.today().strftime("%Y-%m-%d")
    prompt = _EXTRACT_PROMPT.format(description=description, today=today)
    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.05, "num_predict": 150},
            },
            timeout=30,
        )
        if resp.status_code == 200:
            raw = resp.json().get("response", "")
            start, end = raw.find("{"), raw.rfind("}")
            if start != -1 and end > start:
                return json.loads(raw[start:end + 1])
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _load_events() -> list:
    if CALENDAR_FILE.exists():
        try:
            with open(CALENDAR_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save_events(events: list) -> None:
    with open(CALENDAR_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2)


# ---------------------------------------------------------------------------
# Add / List
# ---------------------------------------------------------------------------

def _add_event(title: str, date_str, time_str, notes, raw: str) -> dict:
    events = _load_events()

    event = {
        "id":         len(events) + 1,
        "title":      title,
        "date":       date_str,
        "time":       time_str,
        "notes":      notes,
        "raw":        raw,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    events.append(event)
    _save_events(events)

    date_display = date_str or "date not specified"
    time_display = f" at {time_str}" if time_str else ""
    notes_line   = f"\nNotes: {notes}" if notes else ""

    return {
        "success": True,
        "action": "Calendar: Add Event",
        "result": (
            f"Reminder Set\n\n"
            f"Title : {title}\n"
            f"Date  : {date_display}{time_display}"
            f"{notes_line}"
        ),
        "file_path": str(CALENDAR_FILE),
        "needs_confirmation": False,
        "error": None,
    }


def _list_events() -> dict:
    events = _load_events()

    if not events:
        return {
            "success": True,
            "action": "Calendar: List Events",
            "result": "No events scheduled yet.",
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }

    dated   = sorted([e for e in events if e.get("date")], key=lambda e: e["date"])
    undated = [e for e in events if not e.get("date")]
    all_events = dated + undated

    lines = [f"Scheduled Events ({len(events)} total)\n"]
    for e in all_events[-20:]:
        time_part = f" at {e['time']}" if e.get("time") else ""
        date_part = e.get("date", "No date")
        lines.append(f"  [{e['id']}] {e['title']}")
        lines.append(f"       {date_part}{time_part}")
        if e.get("notes"):
            lines.append(f"       Note: {e['notes']}")

    return {
        "success": True,
        "action": "Calendar: List Events",
        "result": "\n".join(lines),
        "file_path": None,
        "needs_confirmation": False,
        "error": None,
    }


# ---------------------------------------------------------------------------
# Regex fallback helpers
# ---------------------------------------------------------------------------

def _regex_date(text: str):
    """Try to parse a date from natural language text. Returns YYYY-MM-DD or None."""
    t = text.lower()
    today = date.today()

    if "today" in t:
        return today.strftime("%Y-%m-%d")
    if "tomorrow" in t:
        from datetime import timedelta
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")

    # "15 April" or "April 15" or "15th April"
    pat1 = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)", t)
    pat2 = re.search(r"([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?", t)

    for pat, day_idx, mon_idx in [(pat1, 1, 2), (pat2, 2, 1)]:
        if pat:
            try:
                day = int(pat.group(day_idx))
                mon = _MONTHS.get(pat.group(mon_idx)[:3])
                if mon and 1 <= day <= 31:
                    return date(today.year, mon, day).strftime("%Y-%m-%d")
            except (ValueError, KeyError):
                pass
    return None


def _strip_date_words(text: str) -> str:
    """Remove common scheduling words to get a cleaner event title."""
    noise = [
        "set reminder", "set a reminder", "remind me", "add event",
        "create event", "schedule", "add a", "set a", "for", "on", "at",
    ]
    result = text
    for w in noise:
        result = re.sub(re.escape(w), "", result, flags=re.IGNORECASE)
    return " ".join(result.split()).strip() or text[:60]
