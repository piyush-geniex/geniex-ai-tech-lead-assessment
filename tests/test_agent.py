"""Tests for the IT helpdesk triage agent."""

import pytest
from parser import parse_triage_response
from confidence import evaluate_confidence
from retrieval import retrieve_chunks


class TestResponseParser:
    """Verify regex parser handles the expected output format."""

    def test_parses_standard_format(self):
        raw = (
            "CATEGORY: network\n"
            "PRIORITY: high\n"
            "ASSIGNED_TEAM: L2\n"
            "SUMMARY: Check VPN client version and firewall rules"
        )
        result = parse_triage_response(raw)
        assert result["category"] == "network"
        assert result["priority"] == "high"
        assert result["assigned_team"] == "L2"
        assert result["summary"] == "Check VPN client version and firewall rules"

    def test_handles_extra_whitespace(self):
        raw = "CATEGORY:   software  \nPRIORITY:  medium  "
        result = parse_triage_response(raw)
        assert result["category"] == "software"
        assert result["priority"] == "medium"

    def test_handles_model_preamble(self):
        """Model sometimes adds text before the structured output."""
        raw = (
            "Based on the runbook search results, here is my classification:\n\n"
            "CATEGORY: hardware\n"
            "PRIORITY: low\n"
            "ASSIGNED_TEAM: L1\n"
            "SUMMARY: Run hardware diagnostics via F12 on boot"
        )
        result = parse_triage_response(raw)
        assert result["category"] == "hardware"
        assert result["assigned_team"] == "L1"

    def test_missing_field_uses_default(self):
        raw = "CATEGORY: access\nPRIORITY: critical"
        result = parse_triage_response(raw)
        assert result["category"] == "access"
        assert result["assigned_team"] == "L1"  # default
        assert result["summary"] == "Unable to parse model response"  # default


class TestRetrieval:
    """Verify exact technical identifiers are preserved in retrieval."""

    def test_error_code_619_returns_specific_runbook_first(self):
        results = retrieve_chunks("vpn error 619")

        assert results
        assert results[0][0].chunk_id == "net-001-b"


class TestConfidence:
    """Verify deterministic confidence flags weak classifications."""

    def test_strong_parse_and_retrieval_does_not_need_review(self):
        classification = {
            "category": "network",
            "priority": "high",
            "assigned_team": "L2",
            "summary": "Check error 619 router port 1723",
        }
        metadata = {"missing_fields": []}
        evidence = retrieve_chunks("vpn error 619")

        result = evaluate_confidence(classification, metadata, evidence)

        assert result["needs_human_review"] is False
        assert result["confidence_score"] >= 0.8

    def test_missing_fields_need_review(self):
        classification = {
            "category": "network",
            "priority": "medium",
            "assigned_team": "L1",
            "summary": "Unable to parse model response",
        }
        metadata = {"missing_fields": ["assigned_team", "summary"]}
        evidence = retrieve_chunks("vpn error 619")

        result = evaluate_confidence(classification, metadata, evidence)

        assert result["needs_human_review"] is True
        assert any("missing parsed fields" in reason for reason in result["confidence_reasons"])

    def test_weak_retrieval_needs_review(self):
        classification = {
            "category": "hardware",
            "priority": "low",
            "assigned_team": "L1",
            "summary": "No clear evidence",
        }
        metadata = {"missing_fields": []}

        result = evaluate_confidence(classification, metadata, [])

        assert result["needs_human_review"] is True
        assert "no matching runbook evidence" in result["confidence_reasons"]

    def test_category_mismatch_needs_review(self):
        classification = {
            "category": "software",
            "priority": "high",
            "assigned_team": "L2",
            "summary": "Mismatched classification",
        }
        metadata = {"missing_fields": []}
        evidence = retrieve_chunks("vpn error 619")

        result = evaluate_confidence(classification, metadata, evidence)

        assert result["needs_human_review"] is True
        assert any("does not match" in reason for reason in result["confidence_reasons"])


class TestHistoryPruning:
    """Verify pruning does not leave invalid tool-result messages at the front."""

    def test_prune_history_removes_orphaned_tool_result(self):
        import agent

        original_max = agent.MAX_HISTORY_MESSAGES
        agent.MAX_HISTORY_MESSAGES = 2
        try:
            history = [
                {"role": "assistant", "content": [{"type": "tool_use"}]},
                {
                    "role": "user",
                    "content": [{"type": "tool_result", "content": "result"}],
                },
                {"role": "assistant", "content": "final"},
            ]

            pruned = agent._prune_history(history)

            assert pruned == [{"role": "assistant", "content": "final"}]
        finally:
            agent.MAX_HISTORY_MESSAGES = original_max


class TestToolDispatch:
    """Verify tool dispatch handles known and unknown tools."""

    def test_known_tool_executes(self):
        from tools import execute_tool
        # Executes without error (returns string result)
        result = execute_tool("search_runbooks", {"ticket_id": "T-1", "query": "vpn"})
        assert isinstance(result, str)

    def test_unknown_tool_raises_error(self):
        from tools import ToolNotFoundError, execute_tool
        with pytest.raises(ToolNotFoundError):
            execute_tool("nonexistent_tool", {})

    def test_invalid_tool_input_raises_error(self):
        from tools import ToolInputError, execute_tool
        with pytest.raises(ToolInputError):
            execute_tool("search_runbooks", {"ticket_id": "T-1", "query": ""})


class TestAuditLog:
    """Verify audit log captures tool calls within a batch session."""

    def test_audit_log_accumulates(self):
        from tools import _audit_log, search_runbooks
        initial_count = len(_audit_log)
        search_runbooks(type("Input", (), {"ticket_id": "T-99", "query": "test"})())
        assert len(_audit_log) == initial_count + 1
        assert _audit_log[-1]["ticket_id"] == "T-99"
