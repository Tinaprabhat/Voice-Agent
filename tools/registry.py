# -*- coding: utf-8 -*-
"""
Tool Registry
Defines every tool the agent can access, its metadata, and the permission
key that must be granted before it is allowed to run.

Adding a new tool:
  1. Add an entry to TOOL_REGISTRY with a unique intent key.
  2. If it needs explicit user approval, add its permission_key to
     REQUIRES_EXPLICIT_GRANT.
  3. Implement the actual logic in the corresponding tools/ module.
  4. Register the intent in config.py SUPPORTED_INTENTS.
  5. Wire it in modules/tool_router.py.
"""

# ---------------------------------------------------------------------------
# Tool definitions
# Key = the intent string produced by the classifier.
# ---------------------------------------------------------------------------
TOOL_REGISTRY = {
    "write_code": {
        "name": "Code Generator",
        "description": "Generates code (Python, JS, etc.) and saves it to the output folder.",
        "icon": "[CODE]",
        "permission_key": "code",
        "permission_label": "Write code files to disk",
    },
    "create_file": {
        "name": "File Creator",
        "description": "Creates new empty files in the output folder.",
        "icon": "[FILE]",
        "permission_key": "files",
        "permission_label": "Create and write files to disk",
    },
    "summarize": {
        "name": "Text Summarizer",
        "description": "Summarises text using the local LLM.",
        "icon": "[SUMMARY]",
        "permission_key": "summarize",
        "permission_label": "Use the local LLM to summarise text",
    },
    "general_chat": {
        "name": "Chat Assistant",
        "description": "General Q&A and conversation via the local LLM.",
        "icon": "[CHAT]",
        "permission_key": "chat",
        "permission_label": "Use the local LLM for general conversation",
    },
    # -- Future / placeholder tools ------------------------------------------
    "calendar": {
        "name": "Calendar",
        "description": "Read and create calendar events.",
        "icon": "[CAL]",
        "permission_key": "calendar",
        "permission_label": "Access and modify your calendar",
    },
    "web_search": {
        "name": "Web Search",
        "description": "Search the web for up-to-date information.",
        "icon": "[WEB]",
        "permission_key": "web",
        "permission_label": "Make outbound web requests and search the internet",
    },
    "system_commands": {
        "name": "System Shell",
        "description": "Execute shell / terminal commands on the local machine.",
        "icon": "[SYS]",
        "permission_key": "system",
        "permission_label": "Run commands directly on your operating system",
    },
}

# ---------------------------------------------------------------------------
# Permission tiers
# ---------------------------------------------------------------------------
# These keys start granted -- low-risk, read-only or purely conversational.
DEFAULT_GRANTED: set = {"chat", "summarize"}

# These keys must be explicitly approved by the user before first use.
REQUIRES_EXPLICIT_GRANT: set = {"code", "files", "calendar", "web", "system"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_tool_info(intent: str):
    """Return the registry entry for a given intent, or None."""
    return TOOL_REGISTRY.get(intent)


def needs_permission(intent: str, permissions: dict) -> bool:
    """
    Returns True when the tool for *intent* requires explicit grant AND
    has not been granted yet in the current *permissions* dict.
    """
    tool = TOOL_REGISTRY.get(intent)
    if not tool:
        return False
    pkey = tool.get("permission_key", "")
    return pkey in REQUIRES_EXPLICIT_GRANT and not permissions.get(pkey, False)


def build_default_permissions() -> dict:
    """Return the starting permissions dict for a new session."""
    perms = {}
    for tool in TOOL_REGISTRY.values():
        pkey = tool["permission_key"]
        perms[pkey] = pkey in DEFAULT_GRANTED
    return perms


def get_permission_prompt(intent: str) -> str:
    """Return a human-readable markdown permission request string."""
    tool = TOOL_REGISTRY.get(intent)
    if not tool:
        return "This action requires your permission."
    return (
        f"**{tool['icon']} {tool['name']}** wants to:\n\n"
        f"> {tool['permission_label']}\n\n"
        f"_{tool['description']}_\n\n"
        "Do you want to allow this?"
    )
