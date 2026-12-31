"""Backward-compatible re-export; canonical implementation lives in rules/rule_engine.py."""

from rules.rule_engine import RuleEngine, RuleEvalOutcome

__all__ = ["RuleEngine", "RuleEvalOutcome"]
