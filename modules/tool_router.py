"""
Tool Router module.
Maps classified intents to the correct tool function and executes them.
"""

from tools.file_ops import create_file
from tools.code_gen import generate_code
from tools.summarizer import summarize_text
from tools.chat import general_chat
from tools.calendar_tool import calendar_action
from tools.web_search import web_search
from tools.system_commands import run_system_command


def route_and_execute(intent: str, params: dict, user_text: str, session_history: list = None) -> dict:
    """
    Routes the classified intent to the appropriate tool and executes it.

    Returns:
        dict: {
            "success": bool,
            "action": str,
            "result": str,
            "file_path": str | None,
            "needs_confirmation": bool,
            "error": str | None,
        }
    """
    description = params.get("description", user_text)
    filename    = params.get("filename")
    content     = params.get("content")

    try:
        if intent == "create_file":
            return create_file(filename=filename, description=description)

        elif intent == "write_code":
            return generate_code(
                filename=filename,
                description=description,
                session_history=session_history,
            )

        elif intent == "summarize":
            return summarize_text(text=content or description or user_text)

        elif intent == "general_chat":
            return general_chat(user_text=user_text, session_history=session_history)

        elif intent == "calendar":
            return calendar_action(description=user_text, params=params)

        elif intent == "web_search":
            # Use the raw user text as the search query for best results;
            # fall back to the LLM-extracted description if content is set.
            query = content or description or user_text
            return web_search(query=query)

        elif intent == "system_commands":
            return run_system_command(description=user_text, params=params)

        else:
            return {
                "success": False,
                "action": "Unknown Intent",
                "result": f"Intent '{intent}' is not supported.",
                "file_path": None,
                "needs_confirmation": False,
                "error": f"Unmapped intent: {intent}",
            }

    except Exception as e:
        return {
            "success": False,
            "action": "Error",
            "result": f"An error occurred while executing the tool: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e),
        }
