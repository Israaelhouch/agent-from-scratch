from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parents[2] / "workspace"
MAX_READ_BYTES = 100_000


MODEL = "qwen3:8b"
MAX_STEPS = 10
SYSTEM_PROMPT = (
    "You are a helpful agent. Use the available tools when needed. "
    "Call one tool at a time and wait for its result before using it. "
    "When you have the final answer, reply with text and no tool call."
)
