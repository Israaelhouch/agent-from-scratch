# Failure log

Every failure found while building the Mini Agent: what happened, why, how it was found, and what was done.
Model: `qwen3:8b` via Ollama unless stated otherwise.

## Summary

| # | Date | Failure | Category | Status |
| --- | --- | --- | --- | --- |
| 1 | 2026-11-30 | Tool calls returned as plain text | Model choice | Fixed (switched model) |
| 2 | 2026-11-30 | Loop returned after the first tool call | Code bug | Fixed |
| 3 | 2026-11-30 | Writing to a folder crashed `write_file` | Tool robustness | Fixed |
| 4 | 2026-11-30 | Model bypassed overwrite protection | Safety design | Fixed (human approval) |
| 5 | 2026-11-30 | Vague refusal message, misleading log | Tool messages | Fixed |
| 6 | 2026-11-30 | "Current" data searched as 2023 | Model knowledge | Fixed (date in prompt) |
| 7 | 2026-11-30 | Only 1 search result requested | Tool guidance | Fixed (docstring) |
| 8 | 2026-11-30 | Arithmetic done without the calculator | Tool use | Fixed (system rule) |
| 9 | 2026-11-30 | "No results" treated as a failure | Tool messages | Fixed |
| 10 | 2026-11-30 | Bad tool name / arguments crashed the loop | Loop robustness | Fixed |
| 11 | 2026-11-30 | Wrong source cited (misattribution) | Research quality | Open (Phase 2) |
| 12 | 2026-11-30 | Disagreeing sources not mentioned | Research quality | Open (Phase 2) |
| 13 | 2026-11-30 | Fell back to "2023" after a failed search | Model knowledge | Open (watch in tests) |

---

## 1. Tool calls returned as plain text
- **Models:** qwen2.5-coder:7b, qwen2.5:7b
- **Symptom:** `tool_calls=None`; the tool call JSON was written inside `content`, so no tool ran. With qwen2.5:7b and add/multiply, it also put an expression in the arguments (`"a": 11434 + 12341`, invalid JSON) and the loop printed "Done." with no answer.
- **Cause:** these models don't reliably use the native tool-call format. A system message fixed the *reasoning* (call add first, plain numbers, 3/3) but not the *format* (0/3).
- **Fix:** switched to `qwen3:8b` → correct 3/3.
- **Lesson:** when an agent fails, check the model before rewriting the code. Prompts can fix reasoning; output format comes from training.

## 2. Loop returned after the first tool call
- **Symptom (code review):** the `else: return content` was indented under the `for tc in tool_calls` loop instead of the `if`.
- **Cause:** Python `for ... else` — the `else` ran after every completed `for`, returning an empty answer before the model saw the tool result.
- **Fix:** aligned `else` with the `if`.
- **Lesson:** in Python, indentation is logic. No error was raised.

## 3. Writing to a folder crashed `write_file`
- **Found by:** attack/edge-case script (`write_file(".", "x", overwrite=True)`).
- **Symptom:** `IsADirectoryError` crash.
- **Cause:** the path check verified *where* the path points (inside workspace) but not *what* it is (file vs folder).
- **Fix:** `is_dir()` check with a clear error + `try/except OSError` safety net around disk operations.
- **Lesson:** handle known cases with specific messages; catch unknown ones safely.

## 4. Model bypassed overwrite protection
- **Symptom:** the model passed `overwrite=True` on its first call, every time — the "file exists" check never triggered. `result.txt` was silently replaced.
- **Cause:** the safety switch was a tool parameter, so the model controlled it.
- **Fix:** human approval in the loop (`_needs_approval` / `_ask_user`) for any overwrite.
- **Lesson:** a safety check the model can turn off itself is not a safety check. Risky decisions belong to code or a human.

## 5. Vague refusal message, misleading log
- **Symptom:** after the user declined an overwrite, the model told the user to "check permissions or the path". The log printed `Called write_file` although the tool never ran.
- **Cause:** error said only "The user refused this action" — the model guessed the rest.
- **Fix:** specific message (which file, NOT changed, what to tell the user); log prints `Blocked` vs `Called`.
- **Lesson:** tool messages are instructions to the model; logs must say what really happened.

## 6. "Current" data searched as 2023
- **Task:** "Search the current population of Tunisia…"
- **Symptom:** searched "Tunisia population 2023" and used a 2023 figure.
- **Cause:** the model doesn't know today's date; it assumes its training period.
- **Fix:** today's date injected into the system prompt by code (`date.today()`).
- **Lesson:** facts the model cannot know must be provided by the code.

## 7. Only 1 search result requested
- **Symptom:** `max_results=1`; the single result was irrelevant, forcing a second search, with nothing to cross-check.
- **Fix:** docstring: "Use 3-5 to compare sources" → model used 5.

## 8. Arithmetic done without the calculator
- **Symptom:** after a search, the model divided by 24 in its head (`517297.42`). Correct by luck, unverifiable in logs.
- **Cause:** docstring advice ("use this for any arithmetic") is weaker than a system rule.
- **Fix:** system prompt: "Always use the calculate tool for arithmetic."

## 9. "No results" treated as a failure
- **Symptom:** `DDGSException: No results found` → tool retried (wasted call) and told the model "Search failed, try again later" — wrong advice.
- **Fix:** "no results" now returns "No results… Try different keywords"; retry only on real failures.
- **Verified in log:** model rephrased and succeeded on the next step.

## 10. Bad tool name / arguments crashed the loop
- **Found by:** simulating model mistakes (`scratch/robust.py`).
- **Symptom:** unknown tool → `KeyError`; wrong/missing argument → `TypeError`; bad value → `ValueError`. All crashed the program.
- **Fix:** `_run_tool`: unknown tool (lists available tools), argument check with `inspect.signature().bind()` (lists expected parameters), and a catch-all for tool bugs.
- **Lesson:** the loop must never trust model output; every mistake becomes an observation the model can correct.

## 11. Wrong source cited (misattribution) — OPEN
- **Task:** "Search the current population of Tunisia and divide it by 24"
- **Symptom:** answer said "12,441,388 … per Worldometer". In the search results, Worldometer's snippet had no number; 12,441,388 came from worldpopulationreview.com.
- **Found by:** reading the JSONL log, not the final answer.
- **Plan:** Phase 2 — verify each claim against the source it cites.

## 12. Disagreeing sources not mentioned — OPEN
- **Same run:** results gave 12,441,388 · 12.4M · 12M · 12,325,544. The system prompt asks to mention disagreements; the model did not.
- **Plan:** Phase 2 — compare sources explicitly.

## 13. Fell back to "2023" after a failed search — OPEN
- **Symptom:** when "Tunisia population 2026" returned nothing, the next query was "Tunisia population 2023". It recovered on the third query, but could have returned outdated data.
- **Plan:** add a test case in Module 5 to measure how often this happens.
