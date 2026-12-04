import inspect
from collections.abc import Callable

from ollama import chat

from mini_agent.config import DEBUG_CONTEXT, MAX_STEPS, MODEL, SYSTEM_PROMPT
from mini_agent.logging_utils import RunLogger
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


def _print_context(step: int, messages: list) -> None:
    """Debug view: what the model receives at this step (tool schemas are sent separately)."""
    print(f"=== CONTEXT at step {step}: {len(messages)} messages (+ {len(TOOLS)} tool schemas) ===")
    for m in messages:
        role = m["role"] if isinstance(m, dict) else m.role
        content = (m["content"] if isinstance(m, dict) else m.content) or ""
        calls = getattr(m, "tool_calls", None) or []
        thinking = getattr(m, "thinking", None) or ""
        calls_text = " ".join(f"{c.function.name}({c.function.arguments})" for c in calls)
        print(
            f"  [{role}] content={len(content)} chars, tool_calls={len(calls_text)} chars, "
            f"thinking={len(thinking)} chars: {content[:60]!r}"
        )


def run_agent(
    task: str,
    approve: Callable[[str, dict], bool] = _ask_user,
    logger: RunLogger | None = None,
) -> str:
    """Run the agent loop on a task and return the final answer.

    approve: decides risky tool calls (default: ask the human in the terminal).
    logger: where to log the run (default: a new log file in logs/).
    """
    logger = logger or RunLogger()
    logger.log("task", task=task, model=MODEL)
    print(f"(log: {logger.path})")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n--- Step {step} ---")
        if DEBUG_CONTEXT:
            _print_context(step, messages)

        response = chat(model=MODEL, messages=messages, tools=TOOLS)
        print(f"(tokens: prompt={response.prompt_eval_count}, output={response.eval_count})")
        logger.log(
            "model_call",
            step=step,
            messages=len(messages),
            prompt_tokens=response.prompt_eval_count,
            output_tokens=response.eval_count,
        )
        messages.append(response.message)

        if response.message.tool_calls:
            for tc in response.message.tool_calls:
                name = tc.function.name
                args = tc.function.arguments

                if _needs_approval(name, args) and not approve(name, args):
                    result = {
                        "error": f"The user declined to overwrite '{args.get('path')}'. "
                        "The file was NOT changed. Do not retry; tell the user the existing file was kept."
                    }
                    print(f"Blocked {name}({args}) → {result}")
                    blocked = True
                else:
                    result = _run_tool(name, args)
                    print(f"Called {name}({args}) → {result}")
                    blocked = False

                logger.log("tool_call", step=step, tool=name, args=args, result=result, blocked=blocked)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": str(result),
                    }
                )
        else:
            logger.log("final", step=step, answer=response.message.content)
            return response.message.content

    logger.log("max_steps", step=MAX_STEPS)
    return "Stopped: reached the maximum number of steps without a final answer."



