import sys

from mini_agent.agent import run_agent

task = sys.argv[1] if len(sys.argv) > 1 else "What is 11434 + 12341?"
print("\nFINAL:", run_agent(task))
