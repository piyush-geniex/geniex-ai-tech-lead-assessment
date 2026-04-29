"""Tests for the IT helpdesk triage agent."""

import pytest
from parser import parse_triage_response


class TestResponseParser:
    """Verify regex parser handles the expected output format."""

    def test_parses_standard_format(self):
        raw = (
            "CATEGORY: network\n"
            "PRIORITY: high\n"
            "ASSIGNED_TEAM: L2\n"
            "CONFIDENCE: high\n"
            "SUMMARY: Check VPN client version and firewall rules"
        )
        result = parse_triage_response(raw)
        assert result["category"] == "network"
        assert result["priority"] == "high"
        assert result["assigned_team"] == "L2"
        assert result["confidence"] == "high"
        assert result["summary"] == "Check VPN client version and firewall rules"

    def test_handles_extra_whitespace(self):
        raw = "CATEGORY:   software  \nPRIORITY:  medium  "
        result = parse_triage_response(raw)
        assert result["category"] == "software"
        assert result["priority"] == "medium"
        assert result["confidence"] == "medium"  # default

    def test_handles_model_preamble(self):
        """Model sometimes adds text before the structured output."""
        raw = (
            "Based on the runbook search results, here is my classification:\n\n"
            "CATEGORY: hardware\n"
            "PRIORITY: low\n"
            "ASSIGNED_TEAM: L1\n"
            "CONFIDENCE: medium\n"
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


class TestHumanReview:
    """Confidence gating rules."""

    def test_low_model_confidence_flags_review(self):
        pytest.importorskip("anthropic")
        from agent import _needs_human_review

        assert _needs_human_review(
            {"confidence": "low"},
            {"retrieval_stats": [{"num_chunks": 3, "max_score": 0.99}]},
        )

    def test_missing_retrieval_stats_flags_review(self):
        pytest.importorskip("anthropic")
        from agent import _needs_human_review

        assert _needs_human_review({"confidence": "high"}, {})

    def test_empty_chunks_flags_review(self):
        pytest.importorskip("anthropic")
        from agent import _needs_human_review

        assert _needs_human_review(
            {"confidence": "high"},
            {"retrieval_stats": [{"num_chunks": 0, "max_score": None}]},
        )

    def test_weak_max_score_flags_review(self):
        pytest.importorskip("anthropic")
        from agent import _needs_human_review

        assert _needs_human_review(
            {"confidence": "high"},
            {"retrieval_stats": [{"num_chunks": 2, "max_score": 0.5}]},
        )

    def test_strong_retrieval_and_high_confidence_no_review(self):
        pytest.importorskip("anthropic")
        from agent import _needs_human_review

        assert not _needs_human_review(
            {"confidence": "high"},
            {"retrieval_stats": [{"num_chunks": 2, "max_score": 0.95}]},
        )


class TestToolDispatch:
    """Verify tool dispatch handles known and unknown tools."""

    def test_known_tool_executes(self):
        pytest.importorskip("anthropic")
        from tools import execute_tool
        # Executes without error (returns string result)
        result = execute_tool("search_runbooks", {"ticket_id": "T-1", "query": "vpn"})
        assert isinstance(result, str)

    def test_unknown_tool_returns_error(self):
        pytest.importorskip("anthropic")
        from tools import execute_tool
        result = execute_tool("nonexistent_tool", {})
        assert "Unknown tool" in result


class TestAuditLog:
    """Verify audit log captures tool calls within a batch session."""

    def test_audit_log_accumulates(self):
        pytest.importorskip("anthropic")
        from tools import _audit_log, search_runbooks
        initial_count = len(_audit_log)
        search_runbooks({"ticket_id": "T-99", "query": "test"})
        assert len(_audit_log) == initial_count + 1
        assert _audit_log[-1]["ticket_id"] == "T-99"
