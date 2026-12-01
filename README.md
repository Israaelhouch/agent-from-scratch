# Agent from Scratch

A small AI agent written from scratch in Python — no agent framework. It runs a local model through
[Ollama](https://ollama.com) and uses native tool calling to search the web, do exact math, and read and write files
in a sandboxed folder.

The goal of the project is to show how an agent works under the hood, and what it takes to make one **safe,
robust and measurable**: a sandbox for file access, human approval for risky actions, model mistakes turned into
recoverable errors, structured logs, unit tests and agent evals.

```text
$ python main.py "Search the current population of Tunisia and divide it by 24."

--- Step 1 ---
Called web_search({'query': 'Tunisia population 2026', 'max_results': 5}) → {'query': ..., 'results': [...]}

--- Step 2 ---
Called calculate({'expression': '12415138 / 24'}) → {'expression': '12415138 / 24', 'result': 517297.4166666667}

--- Step 3 ---

FINAL: The current population of Tunisia in 2026 is estimated at 12,415,138 (source: Worldometers).
Dividing this by 24 gives 517,297.42.
```

## How it works

The agent is a loop. Each step, the model sees the conversation so far and either asks for tools or answers.

```mermaid
flowchart TD
    A[User task] --> B[Send messages + tool schemas to the model]
    B --> C{Tool calls in the response?}
    C -- yes --> D{Risky? e.g. overwrite a file}
    D -- yes --> E[Ask the human y/n]
    D -- no --> F[Run the tool safely]
    E -- approved --> F
    E -- declined --> G[Error: user declined]
    F --> H[Add the result to the messages as role 'tool']
    G --> H
    H --> I{Step limit reached?}
    I -- no --> B
    I -- yes --> J[Stop: no final answer]
    C -- no --> K[Final answer]
```

- **Native tool calling:** tools are plain Python functions. The `ollama` library turns each function's type hints
  and docstring into a JSON schema; the model replies with structured `tool_calls`.
- **Step cap:** at most `MAX_STEPS` model calls (default 10), so a confused agent can never loop forever.
- **Everything is logged:** every run writes a JSONL file to `logs/` (task, each tool call with arguments and result,
  final answer).

## Tools

| Tool | What it does | Safety |
| --- | --- | --- |
| `calculate(expression)` | Evaluates math like `(23775*412)/3-18` | Uses `simpleeval`, never `eval()`: model output is untrusted, so only arithmetic is allowed |
| `read_file(path)` | Reads a text file | Only inside `workspace/`; paths are resolved and checked, so `../` and absolute paths are refused; 100 KB limit |
| `write_file(path, content, overwrite)` | Writes a text file | Same sandbox; replacing an existing file needs **human approval** in the terminal |
| `web_search(query, max_results)` | Returns titles, URLs and short snippets | Max 10 results, snippets trimmed to 300 characters, one retry on failure |

Every tool returns a dict and never raises: failures come back as `{"error": "..."}` with a message written for the
model (what failed and what to do next).

## Safety and robustness

- **Sandboxed files.** File tools can only touch `workspace/`. Tested against path traversal
  (`../../.ssh/id_rsa`, `/etc/passwd`, `data/../../x`).
- **Human-in-the-loop.** The model almost always asked for `overwrite=True` on its own, which made a parameter-based
  safeguard useless, so overwrites are approved by a human in the loop, not by the model.
- **Model mistakes don't crash the agent.** Unknown tool names, wrong or missing arguments and tool bugs are turned
  into error messages the model can read and correct (`_run_tool` in `agent.py`).
- **Clear setup errors.** If Ollama isn't running or the model isn't downloaded, the program says how to fix it.
- **Grounding.** The system prompt gives the model today's date (it can't know it otherwise), requires the
  calculator for arithmetic, and asks it to cite its sources.

## Quickstart

Requirements: Python 3.10+ and [Ollama](https://ollama.com).

```bash
ollama pull qwen3:8b

git clone https://github.com/Israaelhouch/agent-from-scratch.git
cd agent-from-scratch
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -e ".[dev]"

python main.py "What is (11434+12341)*412?"
```

Files written by the agent appear in `workspace/`; run logs in `logs/`.

**Settings** (optional, environment variables — see `.env.example`):

```bash
MODEL=qwen3:14b MAX_STEPS=15 python main.py "your task"
```

**Choosing a model.** The model must support native tool calling reliably. During development, `qwen2.5-coder:7b` and
`qwen2.5:7b` often wrote tool calls as plain text instead of real tool calls; `qwen3:8b` worked consistently.

## Testing

**Unit tests** — the tools and the safe tool runner, without a model (about a second):

```bash
python -m pytest -v
```

23 test cases: correct math and refused code, file read/write, overwrite protection, path-traversal attacks,
and model mistakes (unknown tool, wrong arguments, tool bugs).

**Agent evals** — the whole agent on 6 fixed tasks, several runs each, graded automatically:

```bash
python evals/run_evals.py            # 3 runs per task (~15 min on a laptop)
python evals/run_evals.py --runs 1   # quick check
```

Baseline with `qwen3:8b`: **18/18**. The web-search task is the least reliable (it also failed in a separate run the
same day). Details and caveats in [`evals/RESULTS.md`](evals/RESULTS.md).

## Project structure

```text
agent-from-scratch/
├── main.py                  # command-line entry point
├── src/mini_agent/
│   ├── agent.py             # the loop, safe tool runner, human approval
│   ├── tools.py             # calculate, read_file, write_file, web_search
│   ├── config.py            # model, step limit, paths, system prompt
│   └── logging_utils.py     # one JSONL log file per run
├── tests/test_tools.py      # unit tests (pytest)
├── evals/
│   ├── run_evals.py         # agent evals
│   └── RESULTS.md           # recorded results
└── docs/failure-log.md      # every failure found, its cause and fix
```

## Known limitations

- **Web search is unofficial and flaky.** It uses the `ddgs` metasearch library, so results vary and searches
  sometimes return nothing. Swapping in an official API (e.g. Tavily) only requires changing `web_search`.
- **Citations aren't verified.** The agent once credited a number to the wrong website (failure #11), and it doesn't
  reliably mention when sources disagree.
- **"Current" data can slip to old years.** After an empty search, the model sometimes falls back to data from its
  training period (e.g. 2023).
- **Small eval sample.** 3 runs per task can miss rare failures.
- Snippets only: the agent doesn't open and read full web pages.

All failures found during development are documented in [`docs/failure-log.md`](docs/failure-log.md) — 13 so far,
10 fixed.

## What I learned

- An agent is a loop around a model: the model only writes text; my code runs the tools and decides when to stop.
- Tool docstrings and error messages are prompts — their wording directly changed the agent's behaviour.
- A safety check the model can turn off itself isn't a safety check.
- Reading the logs found bugs that the final answers hid (e.g. a wrong citation).
- When something fails, check the model before rewriting the code.

## Next steps

- Read full web pages and verify each claim against its source (research agent)
- Replace `ddgs` with an official search API
- Larger eval set with more runs per task

## License

[MIT](LICENSE) © 2026 Israa Elhouch
