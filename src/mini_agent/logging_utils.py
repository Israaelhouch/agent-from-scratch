import json
from datetime import datetime
from pathlib import Path

from mini_agent.config import LOGS_DIR


class RunLogger:
    """Write every event of one agent run to its own JSONL file in logs/."""

    def __init__(self) -> None:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.path: Path = LOGS_DIR / f"{timestamp}.jsonl"

    def log(self, event: str, **data) -> None:
        """Append one event as a single JSON line."""
        record = {"time": datetime.now().isoformat(timespec="seconds"), "event": event, **data}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
