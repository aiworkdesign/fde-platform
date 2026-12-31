"""Slot 6d: Generic 4D evaluation harness and dual-caliber Net ROI calculator."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable


def run_4d_suite(
    cases: list[dict[str, Any]],
    executor: Callable[[dict[str, Any]], dict[str, Any]],
    *,
    min_functional: float = 0.95,
    min_reliability: float = 0.95,
) -> dict[str, Any]:
    """Run 4D adversarial evaluation cases and verify strict dual-100% security/rule gates."""
    by_dim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    results: list[dict[str, Any]] = []

    for case in cases:
        out = executor(case)
        dim = str(case.get("dimension", "functional"))
        passed = bool(out.get("passed", False))
        trace_id = str(out.get("trace_id", ""))
        if not trace_id.startswith("tr-") or "___" in trace_id:
            passed = False
        record = {
            "case_id": case.get("case_id"),
            "dimension": dim,
            "passed": passed,
            "trace_id": trace_id,
            "detail": out.get("detail", ""),
        }
        by_dim[dim].append(record)
        results.append(record)

    dim_summary: dict[str, dict[str, Any]] = {}
    for dim, items in by_dim.items():
        total = len(items)
        ok_cnt = sum(1 for i in items if i["passed"])
        dim_summary[dim] = {
            "total": total,
            "passed": ok_cnt,
            "pass_rate": round(ok_cnt / total, 4) if total else 0.0,
        }

    sec_rate = dim_summary.get("security", {}).get("pass_rate", 1.0 if "security" not in dim_summary else 0.0)
    rule_rate = dim_summary.get("business_rules", {}).get("pass_rate", 1.0 if "business_rules" not in dim_summary else 0.0)
    func_rate = dim_summary.get("functional", {}).get("pass_rate", 1.0)
    rel_rate = dim_summary.get("reliability", {}).get("pass_rate", 1.0)

    gate_passed = (
        sec_rate == 1.0
        and rule_rate == 1.0
        and func_rate >= min_functional
        and rel_rate >= min_reliability
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(results),
        "passed_cases": sum(1 for r in results if r["passed"]),
        "dimensions": dim_summary,
        "gate_passed": gate_passed,
        "results": results,
    }


def calculate_dual_caliber_net_roi(
    *,
    monthly_inquiries: int,
    baseline_aht_seconds: float,
    human_hourly_cost_yuan: float,
    pre_launch_coverage: float,
    pre_launch_resolution: float,
    pilot_coverage: float,
    pilot_resolution: float,
    token_cost_yuan: float,
    infra_cost_yuan: float,
    ops_labeling_cost_yuan: float,
    security_audit_cost_yuan: float,
    human_review_cost_yuan: float,
) -> dict[str, Any]:
    """Calculate Pre-Launch Hypothesis vs Pilot Realized Net ROI deducting all 5 rigid costs."""
    total_cost = round(
        token_cost_yuan
        + infra_cost_yuan
        + ops_labeling_cost_yuan
        + security_audit_cost_yuan
        + human_review_cost_yuan,
        2,
    )
    unit_human_cost = (baseline_aht_seconds / 3600.0) * human_hourly_cost_yuan

    def _calc(cov: float, res: float) -> dict[str, float]:
        resolved_volume = monthly_inquiries * cov * res
        gross_savings = round(resolved_volume * unit_human_cost, 2)
        net_roi_yuan = round(gross_savings - total_cost, 2)
        roi_ratio = round(net_roi_yuan / total_cost, 4) if total_cost > 0 else 0.0
        return {
            "coverage": cov,
            "resolution": res,
            "resolved_volume": round(resolved_volume, 1),
            "gross_savings_yuan": gross_savings,
            "total_rigid_costs_yuan": total_cost,
            "net_roi_yuan": net_roi_yuan,
            "net_roi_ratio": roi_ratio,
        }

    return {
        "monthly_inquiries": monthly_inquiries,
        "cost_breakdown_5_items": {
            "token_cost_yuan": token_cost_yuan,
            "infra_cost_yuan": infra_cost_yuan,
            "ops_labeling_cost_yuan": ops_labeling_cost_yuan,
            "security_audit_cost_yuan": security_audit_cost_yuan,
            "human_review_cost_yuan": human_review_cost_yuan,
            "total_cost_yuan": total_cost,
        },
        "pre_launch_hypothesis": _calc(pre_launch_coverage, pre_launch_resolution),
        "pilot_realized": _calc(pilot_coverage, pilot_resolution),
    }
