### Decision 1: History pruning uses naive slice deletion
**Verdict:** Partially Agree
**Why:** It keeps context bounded and works, but in-place deletion of everything except the tail is easy to misuse if callers hold references to the same list.
**Alternative:** Prefer trimming by building a new list of the last N messages, or use a bounded queue, so pruning is explicit and side-effect boundaries are clear.

### Decision 2: The regex parser extracts `FIELD: value` pairs from model output
**Verdict:** Disagree
**Why:** Regex over free-form text is fragile when the model adds preamble, wraps fields, or changes formatting slightly.
**Alternative:** Require JSON Schema / tool-based structured output (or API-native structured responses) and validate with Pydantic before any downstream use.

### Decision 3: The system prompt is stored as a Python constant in `prompts.py`
**Verdict:** Disagree
**Why:** Prompts change often in production and should be versioned and updated without a full deploy.
**Alternative:** Load prompts from configuration or a prompt store keyed by agent name and version, with fallbacks for local development.

### Decision 4: No retry logic on `messages.create()` calls
**Verdict:** Disagree
**Why:** LLM API calls fail transiently; a single attempt drops work on recoverable errors.
**Alternative:** Wrap calls with bounded retries and exponential backoff, classifying non-retryable errors separately.

### Decision 5: `response.content[0].text` is accessed without checking block type
**Verdict:** Disagree
**Why:** The first content block may be `tool_use` or another non-text type, causing runtime errors or silent mis-parsing.
**Alternative:** Iterate `response.content`, select the first `text` block, and fail loudly if the final assistant message has no text.

### Decision 6: The audit log uses a module-level mutable list (`_audit_log = []`)
**Verdict:** Disagree
**Why:** Shared mutable module state breaks concurrency, hides dependencies, and makes tests order-dependent.
**Alternative:** Pass an `AuditLogger` (or list) into `execute_tool` / `triage_ticket` so storage is explicit and per-session.
