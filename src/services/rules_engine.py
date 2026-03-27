from typing import List
from models.rule import ApprovalRuleDB
from utils.logger import get_logger

logger = get_logger(__name__)


def evaluate_rules(
    amount: float,
    department: str,
    rules: List[ApprovalRuleDB],
) -> dict:
    """
    Evaluate a PO against active approval rules.

    Returns:
        approved (bool): Whether PO is approved.
        triggered_rules (list[str]): Names of rules that blocked the PO.
        confidence_score (float): 1.0 if approved, 0.0 if blocked.
    """
    triggered = []
    blocked = False

    active_rules = [r for r in rules if r.active]
    applicable = [
        r for r in active_rules
        if r.department is None or r.department.lower() == department.lower()
    ]

    if not applicable:
        logger.info(f"No applicable rules for dept={department}, amount={amount} — auto-approved")
        return {"approved": True, "triggered_rules": [], "confidence_score": 1.0}

    for rule in applicable:
        if rule.require_approval and amount > rule.max_amount:
            triggered.append(rule.name)
            blocked = True
            logger.info(f"Rule '{rule.name}' triggered: {amount} > {rule.max_amount}")

    approved = not blocked
    return {
        "approved": approved,
        "triggered_rules": triggered,
        "confidence_score": 1.0 if approved else 0.0,
    }
