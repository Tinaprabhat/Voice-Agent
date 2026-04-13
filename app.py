"""
Voice-Controlled Local AI Agent - Gradio UI
Main entry point for the application.
"""

import gradio as gr
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.stt import transcribe_audio
from modules.intent_parser import classify_intent
from modules.tool_router import route_and_execute
from tools.file_ops import execute_file_creation
from tools.code_gen import execute_code_save
from tools.registry import (
    needs_permission,
    get_permission_prompt,
    get_tool_info,
    build_default_permissions,
)
from config import OUTPUT_DIR


# ============================================================
# STEP 1 — AUTO-TRANSCRIBE
# ============================================================

def auto_transcribe(audio_path):
    """Fires when audio is ready. Runs STT, surfaces transcription for confirmation."""
    if not audio_path:
        return gr.update(visible=False), "", ""

    filename = os.path.basename(audio_path)
    try:
        with open(audio_path, "rb") as f:
            audio_bytes = f.read()
    except Exception as e:
        return gr.update(visible=True), f"Error reading audio: {e}", ""

    stt_result = transcribe_audio(audio_bytes, filename)
    if stt_result["success"]:
        text = stt_result["text"]
        return gr.update(visible=True), text, text
    else:
        return gr.update(visible=True), f"Transcription failed: {stt_result['error']}", ""


def reset_recording():
    """'No, re-record' — wipe everything back to the start."""
    return (
        None,                      # audio_input
        gr.update(visible=False),  # transcription_group
        "",                        # transcription_display
        "",                        # transcribed_text_state
        "",                        # intent_output
        "",                        # action_output
        "",                        # result_output
    )


# ============================================================
# INSTANT UI TRANSITIONS
# ============================================================

def on_yes_clicked():
    """Fires immediately on 'Yes' click: hides panel, shows placeholders."""
    return (
        gr.update(visible=False),      # transcription_group
        "Classifying intent...",       # intent_output
        "Waiting...",                  # action_output
        "Processing your command...", # result_output
    )


def on_text_submitted():
    """Same instant feedback for the text-command button."""
    return (
        "Classifying intent...",
        "Waiting...",
        "Processing your command...",
    )


# ============================================================
# CORE PIPELINE  (Steps 2 + 3)
# ============================================================

# Outputs produced by run_pipeline / process_text_command — 12 items:
#   intent_output, action_output, result_output,
#   op_confirm_group, confirm_preview, pending_op_state,
#   session_history_state, history_table, files_output,
#   permission_group, permission_msg, pending_execution_state

_PIPELINE_OUTPUTS_COUNT = 12


def _empty_pipeline_return(pending_op, session_history, message=""):
    """Convenience: return a no-op pipeline tuple."""
    return (
        message, "", "",
        gr.update(visible=False), "",
        pending_op, session_history,
        _build_history_rows(session_history), _list_output_files(),
        gr.update(visible=False), "",
        None,
    )


def run_pipeline(transcribed_text, session_history, pending_op, permissions):
    """
    Steps 2 + 3: intent classification → permission check → tool execution.
    If a required permission has not been granted the tool is NOT run;
    instead the permission panel is shown and execution details are stashed
    in pending_execution_state for later.
    """
    if not transcribed_text or not transcribed_text.strip():
        return _empty_pipeline_return(pending_op, session_history, "No command text to process.")

    text = transcribed_text.strip()

    # ── Step 2: Intent Classification ─────────────────────────────────────────
    intent_result = classify_intent(text, session_history=session_history)
    intent        = intent_result["intent"]
    confidence    = intent_result.get("confidence", 0)
    kw_intent     = intent_result.get("keyword_intent", "")
    kw_score      = intent_result.get("keyword_score", 0)

    intent_display = (
        f"Intent: {intent}  |  Confidence: {confidence * 100:.0f}%\n"
        f"Keyword hint: {kw_intent} ({kw_score * 100:.0f}%)"
        + (f"\n[Note: {intent_result['error']}]" if intent_result.get("error") else "")
    )

    # ── Permission check ──────────────────────────────────────────────────────
    if needs_permission(intent, permissions):
        tool_info   = get_tool_info(intent)
        perm_prompt = get_permission_prompt(intent)
        pending_exec = {
            "text":       text,
            "intent":     intent,
            "params":     intent_result.get("params", {"description": text}),
            "confidence": confidence,   # carry through for history entry
        }
        return (
            intent_display,
            f"Waiting for permission: {tool_info['name'] if tool_info else intent}",
            "",
            gr.update(visible=False), "",
            pending_op, session_history,
            _build_history_rows(session_history), _list_output_files(),
            gr.update(visible=True), perm_prompt,
            pending_exec,
        )

    # ── Step 3: Tool Execution ────────────────────────────────────────────────
    return _execute_tool(
        text, intent, intent_result.get("params", {"description": text}),
        intent_display, confidence, session_history, pending_op,
    )


def _execute_tool(text, intent, params, intent_display, confidence, session_history, pending_op):
    """Runs route_and_execute and assembles the 12-item return tuple."""
    tool_result = route_and_execute(
        intent=intent,
        params=params,
        user_text=text,
        session_history=session_history,
    )

    action_icon    = "OK" if tool_result.get("success") else "ERROR"
    action_display = f"[{action_icon}] {tool_result.get('action', 'N/A')}"
    result_text    = tool_result.get("result", "")
    if tool_result.get("error"):
        result_text += f"\n\nError: {tool_result['error']}"

    updated_history = session_history + [{
        "text":       text,
        "intent":     intent,
        "confidence": confidence,
        "action":     tool_result.get("action", ""),
        "success":    tool_result.get("success", False),
        "timestamp":  datetime.now().strftime("%H:%M:%S"),
    }]

    new_pending       = None
    op_confirm_visible = False
    preview_content   = ""

    if tool_result.get("needs_confirmation") and tool_result.get("pending_operation"):
        new_pending        = tool_result["pending_operation"]
        op_confirm_visible = True
        op_type            = new_pending.get("type", "")
        preview_content    = (
            new_pending.get("content", "")
            if op_type == "write_code"
            else f"Operation: {op_type}\nFile: {new_pending.get('filename', 'unknown')}"
        )

    return (
        intent_display,
        action_display,
        result_text,
        gr.update(visible=op_confirm_visible), preview_content,
        new_pending, updated_history,
        _build_history_rows(updated_history), _list_output_files(),
        gr.update(visible=False), "",   # hide permission panel
        None,                           # clear pending_execution
    )


def process_text_command(text_input, session_history, pending_op, permissions):
    """Text input path: validates then delegates to run_pipeline."""
    if not text_input or not text_input.strip():
        return _empty_pipeline_return(pending_op, session_history, "Please type a command first.")
    return run_pipeline(text_input, session_history, pending_op, permissions)


# ============================================================
# PERMISSION GRANT / DENY
# ============================================================

def grant_and_execute(pending_exec, session_history, pending_op, permissions):
    """
    Called when the user clicks 'Allow'.
    Updates the permissions dict, then runs the stashed tool.
    Returns 13 items: (permission_group, permissions_state, + 11 pipeline outputs).
    """
    if not pending_exec:
        return (
            gr.update(visible=False),
            permissions,
            *_empty_pipeline_return(pending_op, session_history, "No pending execution."),
        )

    intent = pending_exec["intent"]
    tool   = get_tool_info(intent)

    # Persist the grant
    new_permissions = dict(permissions)
    if tool:
        new_permissions[tool["permission_key"]] = True

    # Now execute
    stored_confidence = pending_exec.get("confidence", 0.0)
    pipeline_outputs = _execute_tool(
        pending_exec["text"],
        intent,
        pending_exec["params"],
        f"Intent: {intent}  |  Confidence: {stored_confidence * 100:.0f}%  |  Permission granted",
        stored_confidence,
        session_history,
        pending_op,
    )

    return (
        gr.update(visible=False),   # hide permission panel
        new_permissions,            # updated permissions state
        *pipeline_outputs,          # all 12 pipeline outputs
    )


def deny_permission(pending_exec):
    """Called when the user clicks 'Deny'. Clears stash, hides panel."""
    intent = pending_exec.get("intent", "unknown") if pending_exec else "unknown"
    return (
        gr.update(visible=False),                    # permission_group
        None,                                        # pending_execution_state
        f"Permission denied for: {intent}",          # action_output
    )


# ============================================================
# FILE/CODE OPERATION CONFIRMATION  (second-stage confirm)
# ============================================================

def confirm_execution(pending_op, session_history):
    if not pending_op:
        return "No pending operation.", gr.update(visible=False), None, session_history, \
               _build_history_rows(session_history), _list_output_files()

    op_type = pending_op.get("type")
    if op_type == "create_file":
        result = execute_file_creation(pending_op)
    elif op_type == "write_code":
        result = execute_code_save(pending_op)
    else:
        result = {"success": False, "result": "Unknown operation type"}

    status = "Done" if result["success"] else "Failed"
    return (
        f"[{status}] {result['result']}",
        gr.update(visible=False), None,
        session_history,
        _build_history_rows(session_history), _list_output_files(),
    )


def cancel_execution():
    return "Operation cancelled.", gr.update(visible=False), None


# ============================================================
# CLEAR ALL
# ============================================================

def clear_all():
    return (
        None,                        # audio_input
        gr.update(visible=False),    # transcription_group
        "", "",                      # transcription_display, transcribed_text_state
        [], None,                    # session_history_state, pending_op_state
        "", "", "",                  # intent_output, action_output, result_output
        gr.update(visible=False),    # op_confirm_group
        "",                          # exec_result_output
        _build_history_rows([]),     # history_table
        _list_output_files(),        # files_output
        gr.update(visible=False),    # permission_group
        None,                        # pending_execution_state
    )


# ============================================================
# HELPERS
# ============================================================

def _build_history_rows(history: list) -> list:
    if not history:
        return []
    rows = []
    for i, h in enumerate(reversed(history)):
        rows.append([
            len(history) - i,
            h.get("timestamp", ""),
            h.get("intent", ""),
            h.get("text", "")[:55] + ("..." if len(h.get("text", "")) > 55 else ""),
            "OK" if h.get("success") else "FAIL",
        ])
    return rows


def _list_output_files() -> str:
    try:
        files = sorted(OUTPUT_DIR.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True)
        if not files:
            return "No files created yet."
        lines = [f"Output folder: {OUTPUT_DIR}/", ""]
        for f in files[:20]:
            lines.append(f"  {f.name}  ({f.stat().st_size:,} bytes)")
        return "\n".join(lines)
    except Exception as e:
        return f"Could not list files: {e}"


# ============================================================
# GRADIO UI
# ============================================================

with gr.Blocks(title="Voice AI Agent") as demo:

    # ── State ─────────────────────────────────────────────────────────────────
    session_history_state   = gr.State([])
    pending_op_state        = gr.State(None)
    transcribed_text_state  = gr.State("")
    permissions_state       = gr.State(build_default_permissions())
    pending_execution_state = gr.State(None)   # stashed when permission is needed

    # ── Header ────────────────────────────────────────────────────────────────
    gr.Markdown(
        "# Voice AI Agent\n"
        "Record — auto-transcribe — confirm — execute"
    )

    # ── Input + Pipeline ──────────────────────────────────────────────────────
    with gr.Row():

        with gr.Column(scale=3):
            audio_input = gr.Audio(
                sources=["microphone", "upload"],
                type="filepath",
                label="Record Audio or Upload File",
            )

            # Transcription confirmation panel
            with gr.Group(visible=False) as transcription_group:
                gr.Markdown("**Did you say this?**")
                transcription_display = gr.Textbox(
                    label="Transcription",
                    interactive=False,
                    lines=2,
                )
                with gr.Row():
                    yes_btn = gr.Button("Yes, proceed", variant="primary", scale=2)
                    no_btn  = gr.Button("No, re-record", variant="stop", scale=1)

            gr.Markdown("---")
            gr.Markdown("**Or type a command directly:**")
            text_input = gr.Textbox(
                label="Text Command (skips recording)",
                placeholder="e.g., Write a Python function that sorts a list",
                lines=2,
            )
            text_btn = gr.Button("Process Text Command", variant="secondary")

        with gr.Column(scale=2):
            gr.Markdown("**Pipeline Status**")
            intent_output = gr.Textbox(
                label="Step 2 — Intent Detection",
                interactive=False,
                lines=3,
            )
            action_output = gr.Textbox(
                label="Step 3 — Action",
                interactive=False,
                lines=1,
            )

    # ── Result ────────────────────────────────────────────────────────────────
    result_output = gr.Textbox(label="Result", interactive=False, lines=8)

    # ── Execution result ──────────────────────────────────────────────────────
    exec_result_output = gr.Textbox(label="Execution Result", interactive=False, lines=1)

    # ── Permission request panel ──────────────────────────────────────────────
    with gr.Group(visible=False) as permission_group:
        gr.Markdown("### Permission Required")
        permission_msg = gr.Markdown("")   # populated dynamically
        with gr.Row():
            grant_btn = gr.Button("Allow", variant="primary", scale=2)
            deny_btn  = gr.Button("Deny",  variant="stop",    scale=1)

    # ── File/code operation confirmation ──────────────────────────────────────
    with gr.Group(visible=False) as op_confirm_group:
        gr.Markdown("### Review before saving")
        confirm_preview = gr.Code(
            label="Preview", interactive=False, language="python", lines=15
        )
        with gr.Row():
            confirm_btn = gr.Button("Confirm and Save", variant="primary", scale=1)
            cancel_btn  = gr.Button("Cancel",           variant="stop",    scale=1)

    gr.Markdown("---")

    # ── History + Files ───────────────────────────────────────────────────────
    with gr.Row():
        with gr.Column(scale=3):
            history_table = gr.Dataframe(
                headers=["#", "Time", "Intent", "Command", "Status"],
                label="Session History",
                interactive=False,
                row_count=(5, "dynamic"),
            )
        with gr.Column(scale=2):
            files_output = gr.Textbox(
                label="Output Files",
                value=_list_output_files(),
                interactive=False,
                lines=7,
            )
            clear_btn = gr.Button("Clear All", variant="secondary")

    gr.Markdown(
        "<div style='text-align:center; color:#888; font-size:0.85rem; margin-top:1rem;'>"
        "Voice AI Agent v2.0  |  Groq Whisper + Ollama Phi-3 + Gradio"
        "</div>"
    )

    # ── Shared pipeline output list ───────────────────────────────────────────
    # run_pipeline / process_text_command return 12 values in this order:
    _pipeline_outs = [
        intent_output, action_output, result_output,
        op_confirm_group, confirm_preview,
        pending_op_state, session_history_state,
        history_table, files_output,
        permission_group, permission_msg,
        pending_execution_state,
    ]

    # ── Event wiring ─────────────────────────────────────────────────────────

    audio_input.change(
        fn=auto_transcribe,
        inputs=[audio_input],
        outputs=[transcription_group, transcription_display, transcribed_text_state],
    )

    yes_btn.click(
        fn=on_yes_clicked,
        outputs=[transcription_group, intent_output, action_output, result_output],
    ).then(
        fn=run_pipeline,
        inputs=[transcribed_text_state, session_history_state, pending_op_state, permissions_state],
        outputs=_pipeline_outs,
    )

    no_btn.click(
        fn=reset_recording,
        outputs=[
            audio_input, transcription_group, transcription_display,
            transcribed_text_state, intent_output, action_output, result_output,
        ],
    )

    text_btn.click(
        fn=on_text_submitted,
        outputs=[intent_output, action_output, result_output],
    ).then(
        fn=process_text_command,
        inputs=[text_input, session_history_state, pending_op_state, permissions_state],
        outputs=_pipeline_outs,
    )

    # grant_and_execute returns: permission_group + permissions_state + 12 pipeline outs = 14
    grant_btn.click(
        fn=grant_and_execute,
        inputs=[pending_execution_state, session_history_state, pending_op_state, permissions_state],
        outputs=[
            permission_group,
            permissions_state,
            *_pipeline_outs,
        ],
    )

    deny_btn.click(
        fn=deny_permission,
        inputs=[pending_execution_state],
        outputs=[permission_group, pending_execution_state, action_output],
    )

    confirm_btn.click(
        fn=confirm_execution,
        inputs=[pending_op_state, session_history_state],
        outputs=[
            exec_result_output, op_confirm_group, pending_op_state,
            session_history_state, history_table, files_output,
        ],
    )

    cancel_btn.click(
        fn=cancel_execution,
        outputs=[exec_result_output, op_confirm_group, pending_op_state],
    )

    clear_btn.click(
        fn=clear_all,
        outputs=[
            audio_input, transcription_group,
            transcription_display, transcribed_text_state,
            session_history_state, pending_op_state,
            intent_output, action_output, result_output,
            op_confirm_group, exec_result_output,
            history_table, files_output,
            permission_group, pending_execution_state,
        ],
    )


# ============================================================
# LAUNCH
# ============================================================
if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        inbrowser=True,
        share=False,
        theme=gr.themes.Soft(primary_hue="violet", neutral_hue="slate"),
    )
