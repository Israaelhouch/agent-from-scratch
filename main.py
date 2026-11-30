from ollama import chat

MODEL = "qwen3:8b"

response = chat(
    model=MODEL,
    messages=[{"role": "user", "content": "Say hello in one sentence."}],
)
print(response.message.content)