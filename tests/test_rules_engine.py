import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from unittest.mock import MagicMock
from services.rules_engine import evaluate_rules


def make_rule(name, department, max_amount, require_approval=True, active=True):
    r = MagicMock()
    r.name = name
    r.department = department
    r.max_amount = max_amount
    r.require_approval = require_approval
    r.active = active
    return r


def test_amount_below_threshold_approved():
    rules = [make_rule("Standard", None, 5000.0)]
    result = evaluate_rules(3000.0, "Engineering", rules)
    assert result["approved"] is True
    assert result["triggered_rules"] == []
    assert result["confidence_score"] == 1.0


def test_amount_above_threshold_blocked():
    rules = [make_rule("Standard", None, 5000.0)]
    result = evaluate_rules(7500.0, "Engineering", rules)
    assert result["approved"] is False
    assert "Standard" in result["triggered_rules"]
    assert result["confidence_score"] == 0.0


def test_amount_at_threshold_approved():
    """Exact threshold amount should be approved (rule triggers on strictly greater)."""
    rules = [make_rule("Standard", None, 5000.0)]
    result = evaluate_rules(5000.0, "Engineering", rules)
    assert result["approved"] is True


def test_department_filter_ignores_other_depts():
    """Rule scoped to Finance should not block Engineering POs."""
    rules = [make_rule("Finance Only", "Finance", 1000.0)]
    result = evaluate_rules(9999.0, "Engineering", rules)
    assert result["approved"] is True


def test_department_filter_blocks_matching_dept():
    rules = [make_rule("Finance Only", "Finance", 1000.0)]
    result = evaluate_rules(2000.0, "Finance", rules)
    assert result["approved"] is False
    assert "Finance Only" in result["triggered_rules"]


def test_department_case_insensitive():
    rules = [make_rule("Finance Rule", "finance", 1000.0)]
    result = evaluate_rules(2000.0, "FINANCE", rules)
    assert result["approved"] is False


def test_no_rules_auto_approved():
    result = evaluate_rules(99999.0, "IT", [])
    assert result["approved"] is True
    assert result["triggered_rules"] == []


def test_inactive_rule_ignored():
    rules = [make_rule("Inactive", None, 100.0, active=False)]
    result = evaluate_rules(999.0, "HR", rules)
    assert result["approved"] is True


def test_multiple_rules_one_triggered():
    rules = [
        make_rule("Low Limit", None, 1000.0),
        make_rule("High Limit", None, 10000.0),
    ]
    result = evaluate_rules(5000.0, "Ops", rules)
    assert result["approved"] is False
    assert "Low Limit" in result["triggered_rules"]
    assert "High Limit" not in result["triggered_rules"]


def test_require_approval_false_never_blocks():
    """Rule with require_approval=False should never block."""
    rules = [make_rule("Advisory", None, 100.0, require_approval=False)]
    result = evaluate_rules(99999.0, "IT", rules)
    assert result["approved"] is True
