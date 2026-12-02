import os
from datetime import date
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parents[2] / "workspace"
LOGS_DIR = Path(__file__).resolve().parents[2] / "logs"
MAX_READ_BYTES = 100_000

MODEL = os.getenv("MODEL", "qwen3:8b")
MAX_STEPS = int(os.getenv("MAX_STEPS", "10"))
DEBUG_CONTEXT = os.getenv("DEBUG_CONTEXT") == "1"  # print the context before each model call
SYSTEM_PROMPT = (
    f"Today's date is {date.today().isoformat()}. "
    "You are a helpful agent. Use the available tools when needed. "
    "Call one tool at a time and wait for its result before using it. "
    "Always use the calculate tool for arithmetic; never compute in your head. "
    "When you use facts from web_search, say which source (URL) you used, "
    "and mention it if sources disagree. "
    "When you have the final answer, reply with text and no tool call."
)
