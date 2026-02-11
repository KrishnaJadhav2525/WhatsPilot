"""
Configuration constants for the WhatsApp AI Bot backend.

All paths are relative to the project root. Adjust these if you change
the directory structure or want to use a different model.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# The project root is one level up from this file's directory (backend/)
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# SQLite database – stored in data/ so it survives code updates
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DATABASE_PATH = os.path.join(DATA_DIR, "bot.db")

# AI model directory and file
MODELS_DIR = os.path.join(PROJECT_ROOT, "models")
MODEL_FILENAME = "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
MODEL_PATH = os.path.join(MODELS_DIR, MODEL_FILENAME)

# ---------------------------------------------------------------------------
# AI Model Parameters
# ---------------------------------------------------------------------------
# Context window – how many tokens the model considers at once.
# 2048 is the max for TinyLlama; we use 1024 to save RAM.
MODEL_CONTEXT_SIZE = 1024

# Maximum tokens the model generates per reply.
MODEL_MAX_TOKENS = 256

# Temperature controls randomness.  0.7 = creative but coherent.
MODEL_TEMPERATURE = 0.7

# Number of CPU threads for inference.  Match your VM core count.
MODEL_THREADS = 2

# System prompt that shapes the AI's personality.
SYSTEM_PROMPT = (
    "You are a helpful, friendly, and concise WhatsApp assistant. "
    "Keep your replies short and to the point. "
    "Use emojis occasionally to be friendly. "
    "If you don't know something, say so honestly."
)

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
# Flask backend port – the WhatsApp layer calls this via HTTP.
BACKEND_PORT = 5050

# WhatsApp layer's HTTP port – the backend calls this to send messages.
WHATSAPP_SEND_URL = "http://127.0.0.1:5051/send"

# ---------------------------------------------------------------------------
# Auto-reply
# ---------------------------------------------------------------------------
# When True, every non-command message gets an AI reply automatically.
AUTO_REPLY_ENABLED = True
