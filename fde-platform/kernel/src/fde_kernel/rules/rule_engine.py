"""Slot 3: Generic YAML-driven Deterministic Rule Engine and precision helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from fde_kernel.config import load_spec_data

FUZZY_WORDS = ("视情况而定", "原则上", "大概", "左右", "酌情", "适当", "一般而言")


def elapsed_seconds(start_ts: datetime, end_ts: datetime) -> float:
    return (end_ts - start_ts).total_seconds()


def within_seconds(start_ts: datetime, end_ts: datetime, max_seconds: float) -> bool:
    return elapsed_seconds(start_ts, end_ts) <= max_seconds


def is_below_cents(amount_cents: int, threshold_cents: int) -> bool:
    return amount_cents < threshold_cents


def validate_no_fuzzy_words(expression: str) -> None:
    for word in FUZZY_WORDS:
        if word in expression:
            raise ValueError(f"Rule expression contains forbidden fuzzy phrase '{word}': {expression}")


@dataclass
class RuleEvalOutcome:
    rule_id: str
    rule_name: str
    passed: bool
    failure_action: str | None
    reason_code: str | None
    source_document: str
    explanation: str


RuleEvaluatorFn = Callable[[dict[str, Any], dict[str, Any]], tuple[bool, str]]


class DeterministicRuleEngine:
    """Zero-side-effect rule registry executing domain evaluators against loaded YAML specs."""

    def __init__(self, rules: list[dict[str, Any]], *, validate_expressions: bool = True) -> None:
        self.rules: dict[str, dict[str, Any]] = {}
        for r in rules:
            rid = str(r["rule_id"])
            if validate_expressions:
                validate_no_fuzzy_words(str(r.get("logic_expression", "")))
            self.rules[rid] = r
        self._evaluators: dict[str, RuleEvaluatorFn] = {}

    @classmethod
    def from_spec_file(cls, spec_path: Path, *, validate_expressions: bool = True) -> DeterministicRuleEngine:
        data = load_spec_data(spec_path)
        return cls(list(data.get("rules", [])), validate_expressions=validate_expressions)

    def register(self, rule_id: str, fn: RuleEvaluatorFn | None = None):
        """Register a deterministic evaluator for rule_id (usable directly or as decorator)."""
        def _attach(func: RuleEvaluatorFn) -> RuleEvaluatorFn:
            self._evaluators[rule_id] = func
            return func

        if fn is not None:
            return _attach(fn)
        return _attach

    def evaluate_all(self, context: dict[str, Any], *, strict: bool = True) -> list[RuleEvalOutcome]:
        outcomes: list[RuleEvalOutcome] = []
        for rid, spec in self.rules.items():
            fn = self._evaluators.get(rid)
            if fn is None:
                if strict:
                    raise KeyError(f"No deterministic evaluator registered for rule '{rid}'")
                continue
            passed, explanation = fn(context, spec)
            outcomes.append(
                RuleEvalOutcome(
                    rule_id=rid,
                    rule_name=str(spec.get("rule_name", rid)),
                    passed=bool(passed),
                    failure_action=None if passed else spec.get("failure_action"),
                    reason_code=None if passed else spec.get("reason_code"),
                    source_document=str(spec.get("source_document", "")),
                    explanation=explanation,
                )
            )
        return outcomes
