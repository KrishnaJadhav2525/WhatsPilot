"""
commands.py – Parses incoming messages and routes them to the right handler.

Command format:
    /ai <message>           – Ask the AI anything
    /remind <time> <msg>    – Set a reminder (e.g. /remind 30m Call mom)
    /note <text>            – Save a note
    /note list              – Show all notes
    /note delete <id>       – Delete a note
    /tasks add <text>       – Add a task
    /tasks list             – Show all tasks
    /tasks done <id>        – Mark a task complete
    /help                   – Show help text

Time suffixes for /remind:
    s = seconds,  m = minutes,  h = hours,  d = days
    Examples: 30m, 2h, 1d, 90s
"""

import logging
import re
from datetime import datetime, timedelta

import ai_engine
import database as db

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Time parsing for reminders
# ---------------------------------------------------------------------------

_TIME_PATTERN = re.compile(r"^(\d+)([smhd])$", re.IGNORECASE)

_TIME_MULTIPLIERS = {
    "s": 1,
    "m": 60,
    "h": 3600,
    "d": 86400,
}


def _parse_time(time_str: str) -> timedelta | None:
    """Convert a shorthand like '30m' into a timedelta, or None if invalid."""
    match = _TIME_PATTERN.match(time_str.strip())
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    return timedelta(seconds=amount * _TIME_MULTIPLIERS[unit])


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def _handle_ai(phone: str, args: str) -> str:
    """Send <args> to the AI model and return the response."""
    if not args.strip():
        return "Usage: `/ai <your message>`\nExample: `/ai What is Python?`"
    return ai_engine.generate_reply(args.strip())


def _handle_remind(phone: str, args: str) -> str:
    """Parse a reminder command and store it in the database."""
    parts = args.strip().split(None, 1)  # split into [time, message]
    if len(parts) < 2:
        return (
            "Usage: `/remind <time> <message>`\n"
            "Time examples: `30s`, `5m`, `2h`, `1d`\n"
            "Example: `/remind 30m Call the dentist`"
        )

    delta = _parse_time(parts[0])
    if delta is None:
        return (
            f"Invalid time format: `{parts[0]}`\n"
            "Use a number + suffix: `s` (seconds), `m` (minutes), `h` (hours), `d` (days)\n"
            "Examples: `30m`, `2h`, `1d`"
        )

    remind_at = (datetime.now() + delta).isoformat()
    message = parts[1]
    reminder_id = db.add_reminder(phone, message, remind_at)

    friendly_time = _format_delta(delta)
    return f"⏰ Reminder #{reminder_id} set!\nI'll remind you in {friendly_time}:\n_{message}_"


def _format_delta(delta: timedelta) -> str:
    """Convert a timedelta to a friendly string like '30 minutes'."""
    total_seconds = int(delta.total_seconds())
    if total_seconds < 60:
        return f"{total_seconds} second{'s' if total_seconds != 1 else ''}"
    elif total_seconds < 3600:
        mins = total_seconds // 60
        return f"{mins} minute{'s' if mins != 1 else ''}"
    elif total_seconds < 86400:
        hours = total_seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''}"
    else:
        days = total_seconds // 86400
        return f"{days} day{'s' if days != 1 else ''}"


def _handle_note(phone: str, args: str) -> str:
    """Handle /note commands: save, list, or delete notes."""
    args = args.strip()

    if not args or args.lower() == "help":
        return (
            "📝 *Note Commands*\n"
            "`/note <text>` – Save a new note\n"
            "`/note list` – Show all notes\n"
            "`/note delete <id>` – Delete a note"
        )

    if args.lower() == "list":
        notes = db.list_notes(phone)
        if not notes:
            return "📝 You have no notes yet.\nSave one with `/note <text>`"
        lines = ["📝 *Your Notes:*\n"]
        for n in notes:
            lines.append(f"  *#{n['id']}* — {n['content']}")
        return "\n".join(lines)

    if args.lower().startswith("delete "):
        try:
            note_id = int(args.split(None, 1)[1])
        except (ValueError, IndexError):
            return "Usage: `/note delete <id>`"
        if db.delete_note(phone, note_id):
            return f"🗑️ Note #{note_id} deleted."
        return f"Note #{note_id} not found."

    # Otherwise, save as a new note
    note_id = db.add_note(phone, args)
    return f"📝 Note #{note_id} saved!\n_{args}_"


def _handle_tasks(phone: str, args: str) -> str:
    """Handle /tasks commands: add, list, or complete tasks."""
    args = args.strip()

    if not args or args.lower() == "help":
        return (
            "✅ *Task Commands*\n"
            "`/tasks add <text>` – Add a new task\n"
            "`/tasks list` – Show all tasks\n"
            "`/tasks done <id>` – Mark a task as complete"
        )

    if args.lower().startswith("add "):
        content = args[4:].strip()
        if not content:
            return "Usage: `/tasks add <task description>`"
        task_id = db.add_task(phone, content)
        return f"✅ Task #{task_id} added!\n_{content}_"

    if args.lower() == "list":
        tasks = db.list_tasks(phone)
        if not tasks:
            return "✅ You have no tasks.\nAdd one with `/tasks add <text>`"
        lines = ["✅ *Your Tasks:*\n"]
        for t in tasks:
            status = "✔️" if t["done"] else "⬜"
            lines.append(f"  {status} *#{t['id']}* — {t['content']}")
        return "\n".join(lines)

    if args.lower().startswith("done "):
        try:
            task_id = int(args.split(None, 1)[1])
        except (ValueError, IndexError):
            return "Usage: `/tasks done <id>`"
        if db.complete_task(phone, task_id):
            return f"🎉 Task #{task_id} marked as complete!"
        return f"Task #{task_id} not found."

    return (
        "Unknown tasks command.\n"
        "Try `/tasks add`, `/tasks list`, or `/tasks done`."
    )


def _handle_help(phone: str, args: str) -> str:
    """Return the help text listing all commands."""
    return (
        "🤖 *WhatsApp AI Bot — Commands*\n\n"
        "`/ai <message>` — Ask the AI anything\n"
        "`/remind <time> <msg>` — Set a reminder\n"
        "    _Time: 30s, 5m, 2h, 1d_\n"
        "`/note <text>` — Save a note\n"
        "`/note list` — View your notes\n"
        "`/note delete <id>` — Delete a note\n"
        "`/tasks add <text>` — Add a task\n"
        "`/tasks list` — View your tasks\n"
        "`/tasks done <id>` — Complete a task\n"
        "`/help` — Show this help\n\n"
        "_Send any message without a command for an AI auto-reply!_"
    )


# ---------------------------------------------------------------------------
# Command router
# ---------------------------------------------------------------------------

# Map of command name -> handler function
_COMMANDS = {
    "/ai":     _handle_ai,
    "/remind": _handle_remind,
    "/note":   _handle_note,
    "/notes":  _handle_note,       # alias
    "/tasks":  _handle_tasks,
    "/task":   _handle_tasks,      # alias
    "/help":   _handle_help,
}


def process_message(phone: str, message: str) -> str | None:
    """
    Process an incoming message and return a reply string.

    Returns:
        str  – the reply to send back
        None – if the message should be ignored (empty, etc.)
    """
    message = message.strip()
    if not message:
        return None

    # Check if the message starts with a known command
    lower = message.lower()
    for cmd, handler in _COMMANDS.items():
        if lower.startswith(cmd):
            # Extract the arguments after the command keyword
            args = message[len(cmd):]
            logger.info("Command: %s | Phone: %s", cmd, phone[-4:])
            return handler(phone, args)

    # No command matched – use auto-reply if enabled
    from config import AUTO_REPLY_ENABLED
    if AUTO_REPLY_ENABLED:
        logger.info("Auto-reply for phone: ...%s", phone[-4:])
        return ai_engine.generate_reply(message)

    return None
