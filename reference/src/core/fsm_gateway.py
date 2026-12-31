"""Backward-compatible re-export; canonical implementation lives in rules/fsm_gateway.py."""

from rules.fsm_gateway import FSMGateway, FSMIllegalTransitionError

__all__ = ["FSMGateway", "FSMIllegalTransitionError"]
