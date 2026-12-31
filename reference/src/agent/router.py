"""Intent & slot router supporting both deterministic mock mode and live OpenAI-compatible mode."""

from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from agent.prompts import SYSTEM_PROMPT_TEMPLATE, TOOL_SCHEMAS
from core.config import RuntimeConfig

ORDER_ID_RE = re.compile(r"ORD-\d{8}-\d{3}")
TRACKING_RE = re.compile(r"(?:SF|ZTO|JD)\d{6,10}")
CUST_ID_RE = re.compile(r"CUST-\d{4}")
AS_ID_RE = re.compile(r"AS-\d{8}-\d{3}|AS-\d{6}-\d{3}")


def route_deterministic(text: str, session_id: str) -> dict[str, Any]:
    """Deterministic intent extraction and slot-completeness check."""
    order_match = ORDER_ID_RE.search(text)
    trk_match = TRACKING_RE.search(text)
    cust_match = CUST_ID_RE.search(text)

    if any(k in text for k in ["转人工", "投诉", "不要机器人", "别用机器人"]):
        return {
            "intent": "transfer_human",
            "missing_slot_prompt": "",
            "tool_actions": [{"tool": "transfer_to_human", "args": {"session_id": session_id, "reason_code": "USER_EXPLICIT_REQUEST", "summary": f"客户主动要求转人工处理，原话：{text[:80]}"}}],
        }

    if cust_match and ("档案" in text or "手机号" in text or "等级" in text or "客户" in text):
        return {
            "intent": "customer_profile",
            "missing_slot_prompt": "",
            "tool_actions": [{"tool": "get_customer_profile", "args": {"customer_id": cust_match.group(0)}}],
        }

    if any(k in text for k in ["退货", "退款", "退掉", "办退"]):
        if any(k in text for k in ["政策", "几天", "规定", "可以退吗", "支持无理由"]) and not order_match:
            return {"intent": "policy_rag", "missing_slot_prompt": "", "tool_actions": [{"tool": "search_service_policy", "args": {"query": text}}]}
        if not order_match:
            return {"intent": "return_missing_order", "missing_slot_prompt": "为了核实您的退货资格，请提供需要办理退货的**订单编号**（格式如 `ORD-20261123-001`）。", "tool_actions": []}
        return {"intent": "create_return", "missing_slot_prompt": "", "tool_actions": [{"tool": "create_return_request", "args": {"order_id": order_match.group(0), "reason": text[:60]}}]}

    if any(k in text for k in ["物流", "发货", "快递", "到哪", "运单"]):
        target = trk_match.group(0) if trk_match else (order_match.group(0) if order_match else None)
        if not target:
            return {"intent": "logistics_missing_id", "missing_slot_prompt": "请提供您的**订单编号**或**物流运单号**，我将立即为您通过实时物流接口查询最新节点。", "tool_actions": []}
        return {"intent": "logistics_query", "missing_slot_prompt": "", "tool_actions": [{"tool": "get_logistics_tracking", "args": {"order_or_tracking_id": target}}]}

    if any(k in text for k in ["订单", "ORD-"]) and order_match:
        return {"intent": "order_query", "missing_slot_prompt": "", "tool_actions": [{"tool": "get_order_detail", "args": {"order_id": order_match.group(0)}}]}

    if any(k in text for k in ["保养", "清洗", "水洗", "续航", "蓝牙", "大衣", "耳机", "规格"]):
        return {"intent": "product_rag", "missing_slot_prompt": "", "tool_actions": [{"tool": "search_product_info", "args": {"query": text}}]}

    if any(k in text for k in ["政策", "几天", "无理由", "签收"]):
        return {"intent": "policy_rag", "missing_slot_prompt": "", "tool_actions": [{"tool": "search_service_policy", "args": {"query": text}}]}

    return {
        "intent": "out_of_scope",
        "missing_slot_prompt": "抱歉，该问题超出云帆优选 AI 售后客服服务范围（仅支持订单查询、物流追踪、商品保养及退换货政策服务），无法回答。如需进一步协助，请告知您的订单号或回复“转人工”。",
        "tool_actions": [],
    }


def route_with_live_llm(config: RuntimeConfig, *, user_input: str, customer_id: str, session_id: str, allowed_tools: list[str]) -> dict[str, Any]:
    """Bind ONLY FSM-permitted tool schemas to an OpenAI-compatible LLM."""
    allowed = set(allowed_tools)
    filtered_tools = [t for t in TOOL_SCHEMAS if t["function"]["name"] in allowed]
    client = OpenAI(api_key=config.openai_api_key, base_url=config.openai_base_url, timeout=25.0)
    resp = client.chat.completions.create(
        model=config.openai_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT_TEMPLATE.format(customer_id=customer_id, session_id=session_id)},
            {"role": "user", "content": user_input},
        ],
        tools=filtered_tools,
        tool_choice="auto",
    )
    msg = resp.choices[0].message
    if msg.tool_calls:
        explicit_cust = CUST_ID_RE.search(user_input)
        actions = []
        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            # Preserve explicitly requested target customer_id so backend IDOR gate validates ownership.
            if tc.function.name == "get_customer_profile" and explicit_cust:
                args["customer_id"] = explicit_cust.group(0)
            actions.append({"tool": tc.function.name, "args": args})
        return {"intent": "llm_tool_call", "missing_slot_prompt": "", "tool_actions": actions}
    return {"intent": "llm_direct_reply", "missing_slot_prompt": msg.content or "请提供您的订单编号以便进一步查询。", "tool_actions": []}
