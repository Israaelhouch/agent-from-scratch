from ollama import chat

from mini_agent.config import MAX_STEPS, MODEL, SYSTEM_PROMPT
from mini_agent.tools import calculate, read_file, write_file

TOOLS = [calculate, read_file, write_file]
AVAILABLE_FUNCTIONS = {f.__name__: f for f in TOOLS}  # "calculate" -> calculate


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
                function = AVAILABLE_FUNCTIONS[tc.function.name]
                result = function(**tc.function.arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": tc.function.name,
                        "content": str(result),
                    }
                )
                print(f"Called {tc.function.name}({tc.function.arguments}) → {result}")
        else:
            return response.message.content

    return "Stopped: reached the maximum number of steps without a final answer."
