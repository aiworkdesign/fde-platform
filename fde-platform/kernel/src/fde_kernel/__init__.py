"""Domain-agnostic Enterprise FDE Kernel (6 standardized plugin slots)."""

from __future__ import annotations

from fde_kernel.audit_logger import AuditLogger, new_trace_id
from fde_kernel.config import KernelConfig, load_dotenv
from fde_kernel.decision_gate import DecisionGateError, DecisionGateManager
from fde_kernel.eval.harness import calculate_dual_caliber_net_roi, run_4d_suite
from fde_kernel.orchestration.base import (
    ControlledAgentShell,
    SessionContext,
    ensure_fsm_tool_allowed,
)
from fde_kernel.rag.retriever import KnowledgeChunk, VersionedKnowledgeRetriever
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
from fde_kernel.security.guards import SecurityGuardSuite
from fde_kernel.storage import GovernanceStorage

__all__ = [
    "AuditLogger",
    "ControlledAgentShell",
    "DecisionGateError",
    "DecisionGateManager",
    "DeterministicRuleEngine",
    "FSMGateway",
    "FSMIllegalTransitionError",
    "FUZZY_WORDS",
    "GovernanceStorage",
    "KernelConfig",
    "KnowledgeChunk",
    "RuleEvalOutcome",
    "SecurityGuardSuite",
    "SessionContext",
    "VersionedKnowledgeRetriever",
    "calculate_dual_caliber_net_roi",
    "elapsed_seconds",
    "ensure_fsm_tool_allowed",
    "is_below_cents",
    "load_dotenv",
    "new_trace_id",
    "run_4d_suite",
    "validate_no_fuzzy_words",
    "within_seconds",
]
