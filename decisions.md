# Design Review

### Decision 1: History pruning uses naive slice deletion
**Verdict:** Disagree
**Why:** Slicing mid-conversation can split a tool call from its result, producing an invalid message sequence the Anthropic API will reject.
**Alternative:** Walk backward through history and only cut at clean turn boundaries (user/assistant pairs).

---

### Decision 2: The regex parser extracts `FIELD: value` pairs from model output
**Verdict:** Disagree
**Why:** Regex breaks the moment the model adds a preamble, changes capitalisation, or puts a colon inside the summary field.
**Alternative:** Instruct the model to return JSON and parse with `json.loads()` — structured output is unambiguous and immune to text formatting variation.

---

### Decision 3: The system prompt is stored as a Python constant in `prompts.py`
**Verdict:** Disagree
**Why:** Updating the prompt requires a full code deploy, which is too slow for the iteration speed production agents need.
**Alternative:** Load the prompt from a config service or environment variable so it can be updated without redeploying.

---

### Decision 4: No retry logic on `messages.create()` calls
**Verdict:** Disagree
**Why:** Any transient network error or rate limit silently drops a ticket with no recovery.
**Alternative:** Wrap each `messages.create()` call with exponential backoff retry using `tenacity` as shown in `AGENTS.md §6`.

---

### Decision 5: `response.content[0].text` is accessed without checking block type
**Verdict:** Disagree
**Why:** If the first content block is not a `TextBlock`, accessing `.text` raises `AttributeError` and crashes the agent.
**Alternative:** Iterate `response.content` and return the first block where `block.type == "text"`, raising a clear error if none is found.

---

### Decision 6: The audit log uses a module-level mutable list (`_audit_log = []`)
**Verdict:** Disagree
**Why:** Module-level state is shared across all tests and concurrent requests, causing unpredictable cross-contamination.
**Alternative:** Inject an `AuditLogger` instance into `search_runbooks` so each session and test owns its own isolated log.
