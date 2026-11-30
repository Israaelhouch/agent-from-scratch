import sys

import ollama

from mini_agent.agent import run_agent
from mini_agent.config import MODEL

task = sys.argv[1] if len(sys.argv) > 1 else "What is 11434 + 12341?"

try:
    print("\nFINAL:", run_agent(task))
except ConnectionError:
    sys.exit("❌ Cannot reach Ollama. Start it with: ollama serve")
except ollama.ResponseError as e:
    sys.exit(f"❌ Ollama error: {e.error}\n   If the model is missing, run: ollama pull {MODEL}")
except KeyboardInterrupt:
    sys.exit("\n⏹  Stopped by user.")