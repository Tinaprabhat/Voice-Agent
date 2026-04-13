"""
File Operations Tool.
Creates files and folders in the sandboxed output/ directory.
"""

import os
import re
from config import OUTPUT_DIR, MAX_FILENAME_LENGTH, ALLOWED_EXTENSIONS


def create_file(filename: str = None, description: str = "") -> dict:
    """
    Creates an empty file in the output/ directory.
    
    Args:
        filename: Desired filename (sanitized for safety)
        description: Description of what the file is for
    
    Returns:
        dict with action result
    """
    # Generate filename if not provided
    if not filename:
        filename = _generate_filename(description)

    # Sanitize filename
    filename = _sanitize_filename(filename)
    
    if not filename:
        return {
            "success": False,
            "action": "Create File",
            "result": "Could not determine a safe filename.",
            "file_path": None,
            "needs_confirmation": True,
            "error": "Invalid filename"
        }

    file_path = OUTPUT_DIR / filename

    # Safety: prevent path traversal
    try:
        file_path = file_path.resolve()
        output_resolved = OUTPUT_DIR.resolve()
        if not str(file_path).startswith(str(output_resolved)):
            return {
                "success": False,
                "action": "Create File",
                "result": "Security error: path traversal detected.",
                "file_path": None,
                "needs_confirmation": False,
                "error": "Path traversal attempt blocked"
            }
    except Exception:
        return {
            "success": False,
            "action": "Create File",
            "result": "Invalid file path.",
            "file_path": None,
            "needs_confirmation": False,
            "error": "Path resolution failed"
        }

    # Return confirmation request (Human-in-the-Loop)
    return {
        "success": True,
        "action": f"Create File: {filename}",
        "result": f"Ready to create file: {filename}\nLocation: output/{filename}",
        "file_path": str(file_path),
        "needs_confirmation": True,
        "error": None,
        "pending_operation": {
            "type": "create_file",
            "path": str(file_path),
            "filename": filename,
            "content": f"# {description}\n" if filename.endswith(".py") else f"# {description}\n",
        }
    }


def execute_file_creation(pending_op: dict) -> dict:
    """
    Actually creates the file after user confirmation.
    
    Args:
        pending_op: The pending operation dict from create_file()
    
    Returns:
        dict with execution result
    """
    try:
        file_path = pending_op["path"]
        content = pending_op.get("content", "")
        filename = pending_op["filename"]

        # Create parent dirs if needed
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "success": True,
            "action": f"Created File: {filename}",
            "result": f"File '{filename}' created successfully in output/ folder.",
            "file_path": file_path,
            "needs_confirmation": False,
            "error": None,
        }
    except Exception as e:
        return {
            "success": False,
            "action": "Create File",
            "result": f"Failed to create file: {str(e)}",
            "file_path": None,
            "needs_confirmation": False,
            "error": str(e),
        }


def _sanitize_filename(filename: str) -> str:
    """Sanitize filename: remove path separators, limit length, validate extension."""
    # Remove any directory components
    filename = os.path.basename(filename)
    
    # Remove dangerous characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    
    # Replace spaces with underscores
    filename = filename.replace(" ", "_")
    
    # Limit length
    if len(filename) > MAX_FILENAME_LENGTH:
        name, ext = os.path.splitext(filename)
        filename = name[:MAX_FILENAME_LENGTH - len(ext)] + ext

    # Validate extension
    _, ext = os.path.splitext(filename)
    if ext and ext.lower() not in ALLOWED_EXTENSIONS:
        filename = filename + ".txt"
    elif not ext:
        filename = filename + ".txt"

    return filename


def _generate_filename(description: str) -> str:
    """Generate a filename from description."""
    if not description:
        return "new_file.txt"
    
    # Take first few words, make them filename-safe
    words = re.sub(r'[^a-zA-Z0-9\s]', '', description).split()[:4]
    name = "_".join(words).lower()
    
    if not name:
        return "new_file.txt"
    
    # Guess extension from description
    desc_lower = description.lower()
    if any(w in desc_lower for w in ["python", ".py", "script"]):
        ext = ".py"
    elif any(w in desc_lower for w in ["javascript", ".js", "node"]):
        ext = ".js"
    elif any(w in desc_lower for w in ["html", "webpage"]):
        ext = ".html"
    elif any(w in desc_lower for w in ["markdown", ".md"]):
        ext = ".md"
    elif any(w in desc_lower for w in ["json"]):
        ext = ".json"
    else:
        ext = ".txt"
    
    return name + ext
