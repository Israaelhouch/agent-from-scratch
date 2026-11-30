"""Unit tests for the tools and the safe tool runner. No model needed: fast and deterministic."""

import pytest

from mini_agent import tools
from mini_agent.agent import _run_tool


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Use a fresh temporary folder as the workspace for each test."""
    monkeypatch.setattr(tools, "WORKSPACE_DIR", tmp_path)
    return tmp_path


# --- calculate ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 3 * 4", 14),
        ("(11434+12341)*412", 9795300),
        ("-5 + 2", -3),
        ("10 / 4", 2.5),
    ],
)
def test_calculate_correct_results(expression, expected):
    assert tools.calculate(expression)["result"] == expected


@pytest.mark.parametrize(
    "expression",
    ["10 / 0", "5 + * 3", "__import__('os').listdir('.')", "open('secret.txt')"],
)
def test_calculate_returns_error_never_crashes(expression):
    assert "error" in tools.calculate(expression)


# --- read_file / write_file --------------------------------------------------


def test_write_then_read(workspace):
    assert tools.write_file("a.txt", "hello")["bytes_written"] == 5
    assert tools.read_file("a.txt")["content"] == "hello"


def test_write_creates_subfolders(workspace):
    tools.write_file("data/notes.txt", "x")
    assert (workspace / "data" / "notes.txt").exists()


def test_overwrite_refused_by_default(workspace):
    tools.write_file("a.txt", "first")
    result = tools.write_file("a.txt", "second")
    assert "error" in result
    assert (workspace / "a.txt").read_text() == "first"


def test_overwrite_allowed_when_requested(workspace):
    tools.write_file("a.txt", "first")
    tools.write_file("a.txt", "second", overwrite=True)
    assert (workspace / "a.txt").read_text() == "second"


@pytest.mark.parametrize(
    "path",
    ["../outside.txt", "../../.ssh/id_rsa", "/etc/passwd", "data/../../escape.txt"],
)
def test_paths_outside_workspace_are_denied(workspace, path):
    assert "Access denied" in tools.read_file(path)["error"]
    assert "Access denied" in tools.write_file(path, "x")["error"]


def test_write_to_folder_returns_error(workspace):
    assert "error" in tools.write_file(".", "x", overwrite=True)


def test_read_missing_file(workspace):
    assert "not found" in tools.read_file("nope.txt")["error"]


# --- web_search (input checks only: no network in unit tests) ----------------


def test_web_search_empty_query():
    assert "error" in tools.web_search("   ")


# --- _run_tool: model mistakes never crash the loop --------------------------


def test_unknown_tool():
    result = _run_tool("search_web", {"query": "x"})
    assert "Unknown tool" in result["error"]
    assert "web_search" in result["error"]  # lists the real tools


def test_wrong_argument_name():
    assert "Wrong arguments" in _run_tool("calculate", {"expr": "2+2"})["error"]


def test_missing_argument():
    assert "Wrong arguments" in _run_tool("write_file", {"path": "a.txt"})["error"]


def test_tool_bug_becomes_error():
    result = _run_tool("web_search", {"query": "x", "max_results": "five"})
    assert "failed" in result["error"]
