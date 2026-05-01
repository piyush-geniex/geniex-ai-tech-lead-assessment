### Decision 1: History pruning uses naive slice deletion
**Verdict:** Agree
**Why:** This is a simple and efficient way to cap in-memory conversation history, and for a lightweight helpdesk workflow the complexity of a more advanced pruning strategy is not justified.

### Decision 2: The regex parser extracts `FIELD: value` pairs from model output
**Verdict:** Partially Agree
**Why:** Regex parsing is lightweight and works well for tightly controlled prompt formats, but it can become brittle if the model output slightly changes or formatting drifts over time.
**Alternative:** I would eventually move to structured JSON output with schema validation for more reliable parsing in production.

### Decision 3: The system prompt is stored as a Python constant in `prompts.py`
**Verdict:** Partially Agree
**Why:** Keeping the system prompt centralized in a dedicated file improves maintainability and avoids prompt logic being scattered across the codebase.
**Alternative:** For a larger production system, I would consider storing prompts in external text/template files for easier versioning and prompt iteration.

### Decision 4: No retry logic on `messages.create()` calls
**Verdict:** Partially Agree
**Why:** The current flow is simple and can work fine for a small internal tool, but transient API or network failures could still interrupt ticket processing.
**Alternative:** I would eventually add lightweight retries or basic exception handling to make the workflow more reliable in production.

### Decision 5: `response.content[0].text` is accessed without checking block type
**Verdict:** Disagree
**Why:** This assumes the response always contains a text block, and unexpected API responses could cause the application to fail.
**Alternative:** I would first check that content exists and confirm the block type is `text` before accessing `.text`.

### Decision 6: The audit log uses a module-level mutable list (`_audit_log = []`)
**Verdict:** Disagree
**Why:** A shared mutable audit log can mix data across requests/users and is not safe for concurrent or long-running production systems.
**Alternative:** I would store audit events in structured logs or a persistent database-backed logging system instead of shared in-memory state.