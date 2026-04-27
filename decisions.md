### Decision 1: History pruning uses naive slice deletion
**Verdict:** Disagree
**Why:** This can cut the history in the middle of a tool exchange and leave the next API call with a broken message sequence.
**Alternative:** Prune whole turns and keep each assistant tool-use message with its matching tool result.

### Decision 2: The regex parser extracts `FIELD: value` pairs from model output
**Verdict:** Disagree
**Why:** Regex parsing works for the happy path, but it is fragile when the model adds or changes text.
**Alternative:** Ask the model for strict JSON or another validated schema and parse that directly.

### Decision 3: The system prompt is stored as a Python constant in `prompts.py`
**Verdict:** Disagree
**Why:** A hardcoded prompt means every prompt change needs a code deploy, which slows down iteration.
**Alternative:** Load prompts from a config or prompt registry with a version name.

### Decision 4: No retry logic on `messages.create()` calls
**Verdict:** Disagree
**Why:** Provider calls can fail for normal temporary reasons, so one failed request should not fail the ticket right away.
**Alternative:** Wrap the call in a small exponential backoff retry and raise only after the last attempt.

### Decision 5: `response.content[0].text` is accessed without checking block type
**Verdict:** Disagree
**Why:** The first content block might not be text, so direct `.text` access is unsafe.
**Alternative:** Loop through the content blocks, use the first text block, and raise a clear error if there is none.

### Decision 6: The audit log uses a module-level mutable list (`_audit_log = []`)
**Verdict:** Disagree
**Why:** A module-level list can leak state across tests, batches, or concurrent runs.
**Alternative:** Pass in a batch-scoped audit logger or state object instead.
