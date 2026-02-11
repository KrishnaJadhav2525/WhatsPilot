"""
scheduler.py – Background reminder delivery system.

How it works:
  1. APScheduler runs a job every 30 seconds.
  2. The job queries SQLite for reminders whose remind_at time has passed.
  3. For each due reminder, it sends an HTTP POST to the WhatsApp layer
     asking it to deliver the message to that phone number.
  4. Once sent, the reminder is marked as 'sent' so it won't repeat.

Why APScheduler?
  - Lightweight, pure Python, no external service needed.
  - Supports persistent job stores (we don't need it here since
    the check interval is only 30s and reminders live in SQLite).
  - Works well inside a Flask app.
"""

import logging

import requests
from apscheduler.schedulers.background import BackgroundScheduler

import database as db
from config import WHATSAPP_SEND_URL

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def _check_reminders():
    """Called every 30 seconds.  Sends due reminders via WhatsApp."""
    due = db.get_due_reminders()
    if not due:
        return

    logger.info("Found %d due reminder(s).", len(due))

    for reminder in due:
        phone = reminder["phone"]
        message = f"⏰ *Reminder!*\n\n{reminder['message']}"

        try:
            resp = requests.post(
                WHATSAPP_SEND_URL,
                json={"phone": phone, "message": message},
                timeout=15,
            )
            if resp.status_code == 200:
                db.mark_reminder_sent(reminder["id"])
                logger.info(
                    "Reminder #%d sent to ...%s", reminder["id"], phone[-4:]
                )
            else:
                logger.warning(
                    "Failed to send reminder #%d: HTTP %d",
                    reminder["id"],
                    resp.status_code,
                )
        except requests.RequestException as e:
            logger.warning(
                "Failed to send reminder #%d: %s", reminder["id"], e
            )


def start_scheduler():
    """Start the background scheduler.  Safe to call multiple times."""
    if scheduler.running:
        logger.info("Scheduler already running.")
        return

    # Check for due reminders every 30 seconds
    scheduler.add_job(
        _check_reminders,
        "interval",
        seconds=30,
        id="reminder_checker",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Reminder scheduler started (30s interval).")


def stop_scheduler():
    """Gracefully shut down the scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")
