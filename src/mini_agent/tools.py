from pathlib import Path

from ddgs import DDGS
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


MAX_SEARCH_RESULTS = 10
MAX_SNIPPET_CHARS = 300
MAX_TITLE_CHARS = 120


def _shorten(text: str, limit: int) -> str:
    """Cut text to `limit` characters, adding '...' if it was cut."""
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def web_search(query: str, max_results: int = 5) -> dict:
    """Search the web and return the top results (title, url, snippet).
    Use this for current facts, recent events or anything you are not sure about.
    Snippets are short extracts and may be incomplete or outdated; check the url and date when it matters.

    Args:
      query: The search query, e.g. 'Tunisia population 2026'.
      max_results: Number of results, from 1 to 10. Use 3-5 to compare sources; default 5.
    """
    if not query.strip():
        return {"error": "Empty query. Provide search keywords."}
    max_results = max(1, min(int(max_results), MAX_SEARCH_RESULTS))

    raw, last_error = None, None
    for _attempt in range(2):  # try twice: search services fail randomly sometimes
        try:
            raw = DDGS().text(query, max_results=max_results)
            break
        except Exception as e:  # noqa: BLE001 - a tool must never crash; any failure becomes an error dict
            if "no results" in str(e).lower():
                raw = []  # not a failure: the search worked but found nothing
                break
            last_error = e

    if raw is None:
        detail = _shorten(str(last_error), 150)
        return {"error": f"Search failed ({type(last_error).__name__}: {detail}). Try again later or rephrase."}
    if not raw:
        return {"error": f"No results for '{query}'. Try different keywords."}

    results = [
        {
            "title": _shorten(r.get("title", ""), MAX_TITLE_CHARS),
            "url": r.get("href", ""),
            "snippet": _shorten(r.get("body", ""), MAX_SNIPPET_CHARS),
        }
        for r in raw
    ]
    return {"query": query, "results": results}
