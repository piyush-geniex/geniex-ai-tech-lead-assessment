"""
Tool definitions and implementations for the triage agent.

Retrieval telemetry for confidence:
- Each search_runbooks call records max similarity and chunk count into triage_state
  so the agent can flag low-trust automation without parsing model prose.
- Alternative: return JSON blobs to the model—clearer for code, noisier for the LLM.
- Trade-off: requires threading state through execute_tool; avoids global mutable
  “last retrieval” hacks but couples tools to orchestration shape.
"""

from retrieval import retrieve_chunks, format_results
from config import SIMILARITY_THRESHOLD, RETRIEVAL_TOP_K

_audit_log = []

TOOLS = [
    {
        "name": "search_runbooks",
        "description": (
            "Search the internal IT runbook database for troubleshooting "
            "steps relevant to a support ticket."
        ),
        "input_schema": {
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
        },
    }
]


def execute_tool(tool_name, tool_input, triage_state=None):
    """Dispatch a tool call by name."""
    if tool_name == "search_runbooks":
        return search_runbooks(tool_input, triage_state)
    return f"Unknown tool: {tool_name}"


def search_runbooks(params, triage_state=None):
    """Execute a runbook search and log the query for audit."""
    ticket_id = params.get("ticket_id", "UNKNOWN")
    query = params.get("query", "")

    _audit_log.append({"ticket_id": ticket_id, "query": query})

    results = retrieve_chunks(
        query_text=query,
        top_k=RETRIEVAL_TOP_K,
        similarity_threshold=SIMILARITY_THRESHOLD,
    )

    if triage_state is not None:
        stats = triage_state.setdefault("retrieval_stats", [])
        scores = [score for _, score in results]
        stats.append(
            {
                "num_chunks": len(results),
                "max_score": max(scores) if scores else None,
            }
        )

    return format_results(results)


def get_audit_log():
    """Return the audit log for the current batch session."""
    return list(_audit_log)
