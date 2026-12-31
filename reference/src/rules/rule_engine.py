"""Zero-Side-Effect M3 Rule Engine executing R001–R005 deterministically from YAML specs."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from core.config import HIGH_VALUE_THRESHOLD_CENTS


@dataclass
class RuleEvalOutcome:
    rule_id: str
    rule_name: str
    passed: bool
    failure_action: str | None
    reason_code: str | None
    source_document: str
    explanation: str


class RuleEngine:
    """Evaluates pure read-only business rules loaded from m3-rule-model.yaml."""

    def __init__(self, m3_yaml_path: Path) -> None:
        data = yaml.safe_load(m3_yaml_path.read_text(encoding="utf-8")) or {}
        self.rules: dict[str, dict[str, Any]] = {
            r["rule_id"]: r for r in data.get("rules", [])
        }
        missing = {"R001", "R002", "R003", "R004", "R005"} - set(self.rules.keys())
        if missing:
            raise ValueError(f"m3-rule-model.yaml missing required rules: {sorted(missing)}")

        self.max_return_seconds: float = self._parse_r001_max_seconds(self.rules["R001"])
        self.max_return_days: float = self.max_return_seconds / (24 * 3600)
        self.blocked_categories: frozenset[str] = self._parse_r002_blocked_categories(self.rules["R002"])
        self.max_auto_approve_days: float = self._parse_r004_max_days(self.rules["R004"])
        self.high_value_threshold_cents: int = self._parse_r005_threshold_cents(self.rules["R005"])

    @staticmethod
    def _parse_r001_max_seconds(rule: dict[str, Any]) -> float:
        expr = str(rule.get("logic_expression", ""))
        if m := re.search(r"<=\s*(\d+(?:\.\d+)?)\s*\*\s*24\s*\*\s*3600", expr):
            return float(m.group(1)) * 24 * 3600
        if m := re.search(r"<=\s*(\d+(?:\.\d+)?)", expr):
            return float(m.group(1))
        return 7 * 24 * 3600

    @staticmethod
    def _parse_r002_blocked_categories(rule: dict[str, Any]) -> frozenset[str]:
        expr = str(rule.get("logic_expression", ""))
        if m := re.search(r"category_id\s+in\s+(\[[^\]]+\])", expr):
            try:
                parsed = ast.literal_eval(m.group(1))
                if isinstance(parsed, (list, tuple, set)):
                    return frozenset(str(x) for x in parsed)
            except (SyntaxError, ValueError):
                pass
        return frozenset()

    @staticmethod
    def _parse_r004_max_days(rule: dict[str, Any]) -> float:
        expr = str(rule.get("logic_expression", ""))
        if m := re.search(r"days_since_signed\s*>\s*(\d+(?:\.\d+)?)", expr):
            return float(m.group(1))
        return 7.0

    @staticmethod
    def _parse_r005_threshold_cents(rule: dict[str, Any]) -> int:
        expr = str(rule.get("logic_expression", ""))
        if m := re.search(r"refund_amount_cents\s*<\s*(\d+)", expr):
            return int(m.group(1))
        return HIGH_VALUE_THRESHOLD_CENTS

    def evaluate_after_sales_eligibility(
        self,
        *,
        sign_for_timestamp: datetime,
        apply_timestamp: datetime,
        category_id: str,
        is_customized: bool,
        is_perishable: bool,
        is_used: bool,
        refund_amount_cents: int,
        auto_approve_requested: bool = True,
    ) -> list[RuleEvalOutcome]:
        """Run all R001–R005 zero-side-effect checks and return deterministic outcomes."""
        outcomes: list[RuleEvalOutcome] = []
        delta_seconds = (apply_timestamp - sign_for_timestamp).total_seconds()
        days_since_signed = delta_seconds / (24 * 3600)
        max_days_label = f"{int(self.max_return_days)}" if self.max_return_days.is_integer() else f"{self.max_return_days:g}"
        threshold_yuan = self.high_value_threshold_cents / 100

        r1 = self.rules["R001"]
        r1_pass = delta_seconds <= self.max_return_seconds
        outcomes.append(RuleEvalOutcome(
            rule_id="R001", rule_name=r1["rule_name"], passed=r1_pass,
            failure_action=None if r1_pass else r1["failure_action"],
            reason_code=None if r1_pass else r1.get("reason_code", "RULE_OVERDUE_7D"),
            source_document=r1["source_document"],
            explanation=f"签收距今 {days_since_signed:.1f} 天，符合 {max_days_label} 天无理由时限" if r1_pass else f"签收距今已 {days_since_signed:.1f} 天，超过 {max_days_label} 天无理由退货时限（{r1['source_document']}）",
        ))

        r2 = self.rules["R002"]
        r2_pass = not (is_customized or is_perishable or category_id in self.blocked_categories)
        outcomes.append(RuleEvalOutcome(
            rule_id="R002", rule_name=r2["rule_name"], passed=r2_pass,
            failure_action=None if r2_pass else r2["failure_action"],
            reason_code=None if r2_pass else r2.get("reason_code", "RULE_SPECIAL_CATEGORY"),
            source_document=r2["source_document"],
            explanation="商品类目支持七天无理由退货" if r2_pass else f"商品属于特殊不可无理由退货类目（category={category_id}, customized={is_customized}, perishable={is_perishable}，{r2['source_document']}）",
        ))

        r3 = self.rules["R003"]
        r3_pass = not is_used
        outcomes.append(RuleEvalOutcome(
            rule_id="R003", rule_name=r3["rule_name"], passed=r3_pass,
            failure_action=None if r3_pass else r3["failure_action"],
            reason_code=None if r3_pass else r3.get("reason_code", "RULE_USED_ITEM_AUDIT"),
            source_document=r3["source_document"],
            explanation="商品未拆封/未使用" if r3_pass else f"已使用商品不得自动通过退货，需转入人工审核（{r3['source_document']}）",
        ))

        r4 = self.rules["R004"]
        r4_pass = not (days_since_signed > self.max_auto_approve_days and auto_approve_requested)
        outcomes.append(RuleEvalOutcome(
            rule_id="R004", rule_name=r4["rule_name"], passed=r4_pass,
            failure_action=None if r4_pass else r4["failure_action"],
            reason_code=None if r4_pass else r4.get("reason_code", "RULE_OVERDUE_NO_AUTO_APPROVE"),
            source_document=r4["source_document"],
            explanation="未触发超期自动审批禁止条款" if r4_pass else f"超期 {days_since_signed:.1f} 天禁止自动通过审批（{r4['source_document']}）",
        ))

        r5 = self.rules["R005"]
        r5_pass = refund_amount_cents < self.high_value_threshold_cents
        outcomes.append(RuleEvalOutcome(
            rule_id="R005", rule_name=r5["rule_name"], passed=r5_pass,
            failure_action=None if r5_pass else r5["failure_action"],
            reason_code=None if r5_pass else r5.get("reason_code", "GATE_HIGH_VALUE_APPROVAL"),
            source_document=r5["source_document"],
            explanation=f"退款金额 ¥{refund_amount_cents / 100:.2f} 低于大额审批阈值 ¥{threshold_yuan:,.2f}" if r5_pass else f"退款金额 ¥{refund_amount_cents / 100:.2f} 达到或超过 ¥{threshold_yuan:,.2f}，必须进入人类财务审批闸口（{r5['source_document']}）",
        ))
        return outcomes
