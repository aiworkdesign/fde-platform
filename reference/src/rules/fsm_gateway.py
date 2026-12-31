"""YAML-driven Finite State Machine (FSM) Gateway blocking illegal state jumps and unauthorized tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class FSMIllegalTransitionError(Exception):
    """Raised when an operation attempts an invalid state transition."""

    def __init__(self, current_status: str, trigger: str, message: str | None = None) -> None:
        self.current_status = current_status
        self.trigger = trigger
        super().__init__(
            message or f"FSM非法状态跳转拦截：当前状态 '{current_status}' 不允许触发 '{trigger}'"
        )


class FSMGateway:
    """Enforces AfterSalesOrder FSM transitions and per-state allowed tool lists."""

    def __init__(self, m1_yaml_path: Path) -> None:
        data = yaml.safe_load(m1_yaml_path.read_text(encoding="utf-8")) or {}
        roots = data.get("aggregate_roots", [])
        after_sales_root = next(
            (r for r in roots if r.get("name") == "AfterSalesOrder"),
            None,
        )
        if not after_sales_root or "state_machine" not in after_sales_root:
            raise ValueError("m1-object-model.yaml missing AfterSalesOrder state_machine")

        sm = after_sales_root["state_machine"]
        self.initial_status: str = sm["initial_status"]
        self.states: set[str] = set(sm.get("states", []))
        self.transitions: list[dict[str, Any]] = sm.get("transitions", [])

        self._allowed_tools_by_state: dict[str, set[str]] = {}
        self._transition_map: dict[tuple[str, str], str] = {}

        for tr in self.transitions:
            src, dst = tr["from"], tr["to"]
            self._allowed_tools_by_state.setdefault(src, set()).update(tr.get("allowed_tools", []))
            for trig in [t.strip() for t in tr["trigger"].split("|")]:
                self._transition_map[(src, trig)] = dst

        default_safe_tools = {
            "get_customer_profile",
            "get_order_detail",
            "get_logistics_tracking",
            "search_product_info",
            "search_service_policy",
            "create_customer_ticket",
            "transfer_to_human",
        }
        for st in self.states:
            if st not in self._allowed_tools_by_state:
                self._allowed_tools_by_state[st] = set(default_safe_tools)

    def get_allowed_tools(self, current_status: str | None) -> list[str]:
        """Return tools permitted in the given FSM state."""
        state = current_status or self.initial_status
        return sorted(self._allowed_tools_by_state.get(state, set()))

    def is_tool_allowed(self, current_status: str | None, tool_name: str) -> bool:
        return tool_name in self.get_allowed_tools(current_status)

    def validate_transition(self, current_status: str, trigger: str) -> str:
        """Validate transition and return destination state, or raise FSMIllegalTransitionError."""
        key = (current_status, trigger)
        if key not in self._transition_map:
            raise FSMIllegalTransitionError(current_status, trigger)
        return self._transition_map[key]
