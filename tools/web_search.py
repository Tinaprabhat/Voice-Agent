"""
Web Search Tool.
Uses DuckDuckGo Instant Answer API — free, no API key required.
Returns structured results: abstract, direct answer, definition, related topics.
"""

import requests


DDGO_URL = "https://api.duckduckgo.com/"


def web_search(query: str) -> dict:
    """
    Search the web using DuckDuckGo Instant Answers.

    Args:
        query: Search query string

    Returns:
        Standard tool result dict.
    """
    if not query or not query.strip():
        return _err("Web Search", "No search query provided.", "Empty query")

    query = query.strip()

    try:
        resp = requests.get(
            DDGO_URL,
            params={
                "q": query,
                "format": "json",
                "no_html": "1",
                "skip_disambig": "1",
            },
            headers={"User-Agent": "VoiceAgent/1.0"},
            timeout=15,
        )
    except requests.exceptions.Timeout:
        return _err("Web Search", "Search timed out. Check your internet connection.", "Timeout")
    except requests.exceptions.ConnectionError:
        return _err("Web Search", "Cannot connect to the internet.", "Connection error")
    except Exception as e:
        return _err("Web Search", f"Unexpected error: {e}", str(e))

    if resp.status_code not in (200, 202):
        return _err("Web Search", f"Search service returned HTTP {resp.status_code}.", f"HTTP {resp.status_code}")

    try:
        data = resp.json()
    except Exception:
        return _err("Web Search", "Could not parse search response.", "JSON parse error")

    parts = []

    # Direct factual answer (e.g. "capital of France" -> "Paris")
    answer = data.get("Answer", "").strip()
    if answer:
        parts.append(f"Answer: {answer}")

    # Wikipedia-style abstract
    abstract = data.get("AbstractText", "").strip()
    source   = data.get("AbstractSource", "")
    if abstract:
        parts.append(f"Summary ({source}):\n{abstract}")

    # Dictionary definition
    definition = data.get("Definition", "").strip()
    def_src    = data.get("DefinitionSource", "")
    if definition:
        parts.append(f"Definition ({def_src}):\n{definition}")

    # Related topics (up to 5)
    related = data.get("RelatedTopics", [])
    topic_lines = []
    for t in related[:5]:
        if isinstance(t, dict) and t.get("Text"):
            topic_lines.append(f"  - {t['Text'][:130]}")
    if topic_lines:
        parts.append("Related:\n" + "\n".join(topic_lines))

    if not parts:
        return {
            "success": True,
            "action": f"Web Search: {query}",
            "result": (
                f"No instant answer found for \"{query}\".\n"
                "DuckDuckGo has no structured data for this query. "
                "Try rephrasing or use a browser for full results."
            ),
            "file_path": None,
            "needs_confirmation": False,
            "error": None,
        }

    result_text = f'Search: "{query}"\n\n' + "\n\n".join(parts)
    return {
        "success": True,
        "action": f"Web Search: {query}",
        "result": result_text,
        "file_path": None,
        "needs_confirmation": False,
        "error": None,
    }


def _err(action, message, error):
    return {
        "success": False,
        "action": action,
        "result": message,
        "file_path": None,
        "needs_confirmation": False,
        "error": error,
    }
