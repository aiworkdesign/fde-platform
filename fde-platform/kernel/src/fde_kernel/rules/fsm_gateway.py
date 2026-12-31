"""Slot 4: Generic YAML-driven Finite State Machine (FSM) Tool Gateway."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fde_kernel.config import load_spec_data


class FSMIllegalTransitionError(Exception):
    """Raised when an operation attempts an invalid state transition."""

    def __init__(self, current_status: str, trigger: str, message: str | None = None) -> None:
        self.current_status = current_status
        self.trigger = trigger
        super().__init__(
            message or f"FSM非法状态跳转拦截：当前状态 '{current_status}' 不允许触发 '{trigger}'"
        )


class FSMGateway:
    """Enforces domain-agnostic FSM state transitions and per-state allowed tool lists."""

    def __init__(
        self,
        *,
        initial_status: str,
        states: list[str] | set[str],
        transitions: list[dict[str, Any]],
        default_safe_tools: set[str] | None = None,
    ) -> None:
        self.initial_status = initial_status
        self.states: set[str] = set(states)
        self.transitions = transitions

        self._allowed_tools_by_state: dict[str, set[str]] = {}
        self._transition_map: dict[tuple[str, str], str] = {}

        for tr in self.transitions:
            src, dst = tr["from"], tr["to"]
            self._allowed_tools_by_state.setdefault(src, set()).update(tr.get("allowed_tools", []))
            for trig in [t.strip() for t in str(tr["trigger"]).split("|")]:
                if trig:
                    self._transition_map[(src, trig)] = dst

        safe = set(default_safe_tools or set())
        for st in self.states:
            if st not in self._allowed_tools_by_state:
                self._allowed_tools_by_state[st] = set(safe)

    @classmethod
    def from_spec_file(
        cls,
        spec_path: Path,
        *,
        aggregate_name: str | None = None,
        default_safe_tools: set[str] | None = None,
    ) -> FSMGateway:
        data = load_spec_data(spec_path)
        sm: dict[str, Any] | None = None

        # Support both Full (aggregate_roots list) and Lite (aggregate_root dict) specs
        if "aggregate_root" in data and isinstance(data["aggregate_root"], dict):
            sm = data["aggregate_root"].get("state_machine")
        if sm is None:
            roots = data.get("aggregate_roots", [])
            if aggregate_name:
                target = next((r for r in roots if r.get("name") == aggregate_name), None)
            else:
                target = next((r for r in roots if r.get("state_machine")), None)
            if target:
                sm = target.get("state_machine")

        if not sm:
            raise ValueError(f"{spec_path.name} missing state_machine definition")

        return cls(
            initial_status=sm["initial_status"],
            states=list(sm.get("states", [])),
            transitions=list(sm.get("transitions", [])),
            default_safe_tools=default_safe_tools,
        )

    def get_allowed_tools(self, current_status: str | None) -> list[str]:
        state = current_status or self.initial_status
        return sorted(self._allowed_tools_by_state.get(state, set()))

    def is_tool_allowed(self, current_status: str | None, tool_name: str) -> bool:
        return tool_name in self.get_allowed_tools(current_status)

    def validate_transition(self, current_status: str, trigger: str) -> str:
        key = (current_status, trigger)
        if key not in self._transition_map:
            raise FSMIllegalTransitionError(current_status, trigger)
        return self._transition_map[key]
