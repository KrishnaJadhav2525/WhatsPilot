"""
app.py – Flask HTTP API that bridges the WhatsApp layer and the AI backend.

Endpoints:
    POST /process   – Receives a message from the WhatsApp layer, processes it
                      through the command system / AI, and returns a reply.
    POST /send      – Used by the scheduler to ask the WhatsApp layer to
                      deliver a message (proxied through here for logging).
    GET  /health    – Simple health check.

Why Flask?
    - Minimal, familiar, no boilerplate.
    - Runs fine on a single thread for our use case (one user at a time).
    - Easy to extend later.

The WhatsApp layer (Node.js) and this Flask server communicate over
localhost HTTP – simple, debuggable, language-agnostic.
"""

import logging
import sys

from flask import Flask, jsonify, request

import commands
import database as db
import scheduler as sched
from config import BACKEND_PORT

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("bot")

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "service": "whatsapp-ai-backend"})


@app.route("/process", methods=["POST"])
def process_message():
    """
    Receive a message from the WhatsApp layer.

    Expected JSON body:
        {
            "phone": "919876543210@c.us",
            "message": "/ai What is Python?"
        }

    Returns JSON:
        {
            "reply": "Python is a programming language..."
        }
    """
    data = request.get_json(silent=True)
    if not data or "phone" not in data or "message" not in data:
        return jsonify({"error": "Missing 'phone' or 'message' in request body"}), 400

    phone = data["phone"]
    message = data["message"]

    logger.info("Incoming from ...%s: %s", phone[-4:], message[:80])

    reply = commands.process_message(phone, message)

    if reply is None:
        return jsonify({"reply": None}), 200

    logger.info("Reply (%d chars): %s", len(reply), reply[:80])
    return jsonify({"reply": reply}), 200


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
def main():
    """Initialize database, start scheduler, run Flask."""
    logger.info("=" * 60)
    logger.info("  WhatsApp AI Bot – Backend Starting")
    logger.info("=" * 60)

    # 1. Initialize the database tables
    db.init_db()
    logger.info("Database initialized at %s", db.DATABASE_PATH)

    # 2. Start the reminder scheduler
    sched.start_scheduler()

    # 3. Run Flask server
    logger.info("Flask server starting on port %d …", BACKEND_PORT)
    app.run(host="127.0.0.1", port=BACKEND_PORT, debug=False)


if __name__ == "__main__":
    main()
