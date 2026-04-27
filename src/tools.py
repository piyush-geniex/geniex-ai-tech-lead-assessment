"""Tool definitions and implementations for the triage agent.

Confidence note:
- Confidence depends on trusted retrieval evidence, so tool inputs must be
  validated before a runbook query is used.
- A tiny registry is used instead of an if/else dispatcher because it keeps tool
  lookup and validation in one place without adding new dependencies.
- The trade-off is a little more code, but bad tool calls fail clearly instead
  of quietly searching for an empty or malformed query.
"""

from retrieval import retrieve_chunks, format_results
from config import SIMILARITY_THRESHOLD, RETRIEVAL_TOP_K

_audit_log = []


class ToolNotFoundError(ValueError):
    """Raised when the model asks for an unknown tool."""


class ToolInputError(ValueError):
    """Raised when a tool call has invalid input."""


class SearchRunbooksInput:
    """Validated input for search_runbooks."""

    def __init__(self, raw_input):
        if not isinstance(raw_input, dict):
            raise ToolInputError("search_runbooks input must be an object")

        ticket_id = raw_input.get("ticket_id")
        query = raw_input.get("query")

        if not isinstance(ticket_id, str) or not ticket_id.strip():
            raise ToolInputError("search_runbooks.ticket_id must be a non-empty string")
        if not isinstance(query, str) or not query.strip():
            raise ToolInputError("search_runbooks.query must be a non-empty string")

        self.ticket_id = ticket_id.strip()
        self.query = query.strip()

SEARCH_RUNBOOKS_SCHEMA = {
    "type": "object",
    "properties": {
        "ticket_id": {
            "type": "string",
            "description": "The unique ID of the support ticket",
        },
        "query": {
            "type": "string",
            "description": "Search query describing the technical issue",
        },
    },
    "required": ["ticket_id", "query"],
}

TOOLS = [
    {
        "name": "search_runbooks",
        "description": (
            "Search the internal IT runbook database for troubleshooting "
            "steps relevant to a support ticket."
        ),
        "input_schema": SEARCH_RUNBOOKS_SCHEMA,
    }
]


class ToolRegistry:
    """Small registry for validated tool dispatch."""

    def __init__(self):
        self._tools = {}

    def register(self, name, handler, input_model):
        self._tools[name] = {"handler": handler, "input_model": input_model}

    def execute(self, name, raw_input):
        tool = self._tools.get(name)
        if not tool:
            raise ToolNotFoundError(f"Unknown tool: {name}")
        validated = tool["input_model"](raw_input)
        return tool["handler"](validated)


def execute_tool(tool_name, tool_input):
    """Dispatch a tool call by name."""
    return TOOL_REGISTRY.execute(tool_name, tool_input)


def search_runbooks(params):
    """Execute a runbook search and log the query for audit."""
    _audit_log.append({"ticket_id": params.ticket_id, "query": params.query})

    results = retrieve_chunks(
        query_text=params.query,
        top_k=RETRIEVAL_TOP_K,
        similarity_threshold=SIMILARITY_THRESHOLD,
    )
    return format_results(results)


def get_audit_log():
    """Return the audit log for the current batch session."""
    return list(_audit_log)


TOOL_REGISTRY = ToolRegistry()
TOOL_REGISTRY.register("search_runbooks", search_runbooks, SearchRunbooksInput)
