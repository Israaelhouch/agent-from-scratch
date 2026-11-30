import inspect

from ollama import chat

from mini_agent.config import MAX_STEPS, MODEL, SYSTEM_PROMPT
from mini_agent.tools import calculate, read_file, web_search, write_file

TOOLS = [calculate, read_file, write_file, web_search]
AVAILABLE_FUNCTIONS = {f.__name__: f for f in TOOLS}  # "calculate" -> calculate


def _needs_approval(name: str, args: dict) -> bool:
    """Return True if this tool call is risky and a human must approve it."""
    return name == "write_file" and bool(args.get("overwrite"))


def _ask_user(name: str, args: dict) -> bool:
    """Ask the human in the terminal to approve a risky tool call."""
    answer = input(f"\n⚠️  Agent wants to OVERWRITE '{args.get('path')}'. Allow? (y/n): ")
    return answer.strip().lower() == "y"


def _run_tool(name: str, args: dict) -> dict:
    """Run a tool safely: never raise, always return a dict the model can read."""
    if name not in AVAILABLE_FUNCTIONS:
        available = ", ".join(AVAILABLE_FUNCTIONS)
        return {"error": f"Unknown tool '{name}'. Available tools: {available}."}

    function = AVAILABLE_FUNCTIONS[name]
    try:
        inspect.signature(function).bind(**args)  # check argument names before calling
    except TypeError as e:
        expected = ", ".join(inspect.signature(function).parameters)
        return {"error": f"Wrong arguments for '{name}': {e}. Expected parameters: {expected}."}

    try:
        return function(**args)
    except Exception as e:  # noqa: BLE001 - a bug in one tool must not crash the agent
        return {"error": f"Tool '{name}' failed: {type(e).__name__}: {e}"}


def run_agent(task: str) -> str:
    """Run the agent loop on a task and return the final answer."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n--- Step {step} ---")

        response = chat(model=MODEL, messages=messages, tools=TOOLS)
        messages.append(response.message)

        if response.message.tool_calls:
            for tc in response.message.tool_calls:
                name = tc.function.name
                args = tc.function.arguments

                if _needs_approval(name, args) and not _ask_user(name, args):
                    result = {
                        "error": f"The user declined to overwrite '{args.get('path')}'. "
                        "The file was NOT changed. Do not retry; tell the user the existing file was kept."
                    }
                    print(f"Blocked {name}({args}) → {result}")
                else:
                    result = _run_tool(name, args)
                    print(f"Called {name}({args}) → {result}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": str(result),
                    }
                )
        else:
            return response.message.content

    return "Stopped: reached the maximum number of steps without a final answer."



