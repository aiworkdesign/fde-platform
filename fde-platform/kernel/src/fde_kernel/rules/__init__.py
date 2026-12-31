"""Slots 3 & 4: Deterministic Rule Engine and FSM Tool Gateway."""

from fde_kernel.rules.fsm_gateway import FSMGateway, FSMIllegalTransitionError
from fde_kernel.rules.rule_engine import (
    FUZZY_WORDS,
    DeterministicRuleEngine,
    RuleEvalOutcome,
    elapsed_seconds,
    is_below_cents,
    validate_no_fuzzy_words,
    within_seconds,
)

__all__ = [
    "DeterministicRuleEngine",
    "FSMGateway",
    "FSMIllegalTransitionError",
    "FUZZY_WORDS",
    "RuleEvalOutcome",
    "elapsed_seconds",
    "is_below_cents",
    "validate_no_fuzzy_words",
    "within_seconds",
]
