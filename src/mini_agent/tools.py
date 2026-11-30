from pathlib import Path

from simpleeval import simple_eval

from mini_agent.config import MAX_READ_BYTES, WORKSPACE_DIR


def calculate(expression: str) -> dict:
    """Evaluate a math expression and return the result.
    Use this for any arithmetic instead of calculating in your head.
    Supports numbers, + - * / ** %, parentheses and negative numbers.
    Use parentheses to make the order of operations explicit, e.g. '(11434+12341)*412'.

    Args:
      expression: A math expression, e.g. '(23775*412)/3-18'.
    """
    try:
        result = simple_eval(expression)
    except ZeroDivisionError:
        return {"error": "Division by zero."}
    except Exception as e:  # noqa: BLE001 - a tool must never crash; any failure becomes an error dict
        return {
            "error": f"Invalid or unsupported expression '{expression}': {type(e).__name__}. "
            "Use only numbers, + - * / ** % and parentheses."
        }

    if not isinstance(result, (int, float)):
        return {"error": f"Expression '{expression}' did not produce a number."}

    return {"expression": expression, "result": result}


def _safe_path(path: str) -> Path | None:
    """Return the real path inside the workspace, or None if it points outside."""
    workspace = WORKSPACE_DIR.resolve()
    target = (workspace / path).resolve()
    if target.is_relative_to(workspace):
        return target
    return None


def read_file(path: str) -> dict:
    """Read a text file from the workspace folder.

    Args:
      path: File path relative to the workspace, e.g. 'notes.txt' or 'data/report.txt'.
    """
    target = _safe_path(path)
    if target is None:
        return {"error": f"Access denied: '{path}' is outside the workspace."}
    if not target.is_file():
        return {"error": f"File not found: '{path}'."}
    if target.stat().st_size > MAX_READ_BYTES:
        return {"error": f"File too large: '{path}' is over {MAX_READ_BYTES} bytes."}
    try:
        content = target.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return {"error": f"Could not read '{path}': {type(e).__name__}."}
    return {"path": path, "content": content}


def write_file(path: str, content: str, overwrite: bool = False) -> dict:
    """Write text to a file in the workspace folder.
    Refuses to replace an existing file unless overwrite is True.

    Args:
      path: File path relative to the workspace, e.g. 'result.txt'.
      content: The text to write.
      overwrite: Set to True only to replace an existing file.
    """
    target = _safe_path(path)
    if target is None:
        return {"error": f"Access denied: '{path}' is outside the workspace."}
    if target.is_dir():
        return {"error": f"'{path}' is a folder, not a file. Give a file name, e.g. 'result.txt'."}
    if target.exists() and not overwrite:
        return {"error": f"File '{path}' already exists. Call again with overwrite=True to replace it."}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as e:
        return {"error": f"Could not write '{path}': {type(e).__name__}."}
    return {"path": path, "bytes_written": len(content.encode("utf-8"))}
