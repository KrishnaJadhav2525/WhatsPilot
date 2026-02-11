"""
ai_engine.py – Local LLM inference using llama-cpp-python.

Architecture notes:
  - We use llama-cpp-python which wraps the C++ library llama.cpp.
  - The model is loaded lazily on the first request so the server starts fast.
  - TinyLlama uses the ChatML prompt format:
        <|im_start|>system\n{system}<|im_end|>
        <|im_start|>user\n{user}<|im_end|>
        <|im_start|>assistant\n
  - The model file (~670 MB Q4_K_M quantization) runs entirely on CPU.
  - Inference takes 2-8 seconds depending on reply length and CPU speed.
"""

import logging
import os

from config import (
    MODEL_CONTEXT_SIZE,
    MODEL_MAX_TOKENS,
    MODEL_PATH,
    MODEL_TEMPERATURE,
    MODEL_THREADS,
    SYSTEM_PROMPT,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Singleton model instance – loaded once, reused for every request.
# ---------------------------------------------------------------------------
_llm = None


def _load_model():
    """Load the GGUF model into memory.  Called once on first inference."""
    global _llm

    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(
            f"Model file not found at {MODEL_PATH}.\n"
            "Run the setup script to download TinyLlama, or place the "
            ".gguf file manually in the models/ directory."
        )

    logger.info("Loading AI model from %s …", MODEL_PATH)
    logger.info(
        "Parameters: ctx=%d, threads=%d, temp=%.1f, max_tokens=%d",
        MODEL_CONTEXT_SIZE,
        MODEL_THREADS,
        MODEL_TEMPERATURE,
        MODEL_MAX_TOKENS,
    )

    # Import here so the server can start even if llama_cpp is missing
    # (useful for testing other parts).
    from llama_cpp import Llama

    _llm = Llama(
        model_path=MODEL_PATH,
        n_ctx=MODEL_CONTEXT_SIZE,     # context window
        n_threads=MODEL_THREADS,      # CPU threads
        n_gpu_layers=0,               # 0 = pure CPU, no GPU
        verbose=False,                # suppress llama.cpp logs
    )

    logger.info("Model loaded successfully.")


def generate_reply(user_message: str) -> str:
    """
    Generate an AI reply to the user's message.

    Uses the ChatML prompt format that TinyLlama was fine-tuned on.
    Returns the model's text response as a plain string.
    """
    global _llm

    # Lazy-load the model on first call
    if _llm is None:
        _load_model()

    try:
        # Build the ChatML prompt
        response = _llm.create_chat_completion(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_tokens=MODEL_MAX_TOKENS,
            temperature=MODEL_TEMPERATURE,
            stop=["<|im_end|>"],  # ChatML stop token
        )

        # Extract the assistant's reply text
        reply = response["choices"][0]["message"]["content"].strip()

        if not reply:
            reply = "I'm not sure how to respond to that. Could you rephrase? 🤔"

        logger.info("AI reply generated (%d chars).", len(reply))
        return reply

    except Exception as e:
        logger.exception("AI inference failed: %s", e)
        return "Sorry, I had trouble thinking about that. Please try again! 🙁"


def is_model_loaded() -> bool:
    """Check whether the model is currently in memory."""
    return _llm is not None
