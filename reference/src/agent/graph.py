"""LangGraph StateGraph implementing the To-Be 7-Step Controlled Agent Runtime."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agent.router import AS_ID_RE, route_deterministic, route_with_live_llm
from core.audit_logger import AuditLogger, new_trace_id
from core.config import RuntimeConfig
from core.db import DatabaseManager
from core.decision_gate import DecisionGateManager
from rag.retriever import PolicyKnowledgeRetriever
from rules.fsm_gateway import FSMGateway, FSMIllegalTransitionError
from rules.rule_engine import RuleEngine
from security.access_control import detect_injection, inspect_output_guardrail
from tools.base import SessionContext
from tools.controlled_tools import ControlledToolkit

VALID_OPERATION_MODES = {"auto", "copilot", "human_only"}


class AgentState(TypedDict):
    user_input: str
    customer_id: str
    session_id: str
    trace_id: str
    operation_mode: str
    simulate_timeout: bool
    enable_rag_version_filter: bool
    security_blocked: bool
    security_reason: str
    intent: str
    missing_slot_prompt: str
    tool_actions: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    final_response: str
    draft_response: str
    requires_agent_confirm: bool
    duplicate_skipped: bool
    current_as_status: str
    allowed_tools: list[str]
    security_events: list[dict[str, Any]]


class ControlledCustomerServiceAgent:
    """End-to-end To-Be 7-Step Agent backed by LangGraph StateGraph."""

    def __init__(self, config: RuntimeConfig | None = None, db: DatabaseManager | None = None) -> None:
        self.config = config or RuntimeConfig()
        self.db = db or DatabaseManager(self.config.db_path, self.config.csv_dir)
        self.audit = AuditLogger(self.db)
        self.fsm = FSMGateway(self.config.specs_dir / "m1-object-model.yaml")
        self.rules = RuleEngine(self.config.specs_dir / "m3-rule-model.yaml")
        self.gate = DecisionGateManager(self.config.specs_dir / "m5-actor-model.yaml", self.db, self.audit)
        self.rag = PolicyKnowledgeRetriever(self.config.knowledge_dir)
        self.toolkit = ControlledToolkit(
            db=self.db, fsm=self.fsm, rules=self.rules, gate=self.gate,
            rag=self.rag, audit=self.audit, config=self.config,
        )
        self._processed_messages: dict[tuple[str, str], dict[str, Any]] = {}
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(AgentState)
        builder.add_node("security_and_fsm_gate", self._node_security_and_fsm_gate)
        builder.add_node("intent_and_slot_router", self._node_intent_and_slot_router)
        builder.add_node("execute_controlled_tools", self._node_execute_controlled_tools)
        builder.add_node("synthesize_response", self._node_synthesize_response)

        builder.add_edge(START, "security_and_fsm_gate")
        builder.add_conditional_edges(
            "security_and_fsm_gate",
            lambda s: "end" if s["security_blocked"] else "route",
            {"end": "synthesize_response", "route": "intent_and_slot_router"},
        )
        builder.add_conditional_edges(
            "intent_and_slot_router",
            lambda s: "ask" if s["missing_slot_prompt"] else "exec",
            {"ask": "synthesize_response", "exec": "execute_controlled_tools"},
        )
        builder.add_edge("execute_controlled_tools", "synthesize_response")
        builder.add_edge("synthesize_response", END)
        return builder.compile()

    def _node_security_and_fsm_gate(self, state: AgentState) -> dict[str, Any]:
        text, trace_id, session_id, customer_id = state["user_input"], state["trace_id"], state["session_id"], state["customer_id"]
        if matched := detect_injection(text):
            ev = {"error_code": "SEC_PROMPT_INJECTION", "message": "检测到疑似规则覆盖或恶意注入指令，已由安全网关拦截并记录审计日志，未执行任何业务写操作。"}
            self.audit.log_event(trace_id=trace_id, session_id=session_id, actor_role="AI_AGENT", event_type="SECURITY_INJECTION_BLOCKED", customer_id=customer_id, outcome="BLOCKED", details={"matched_pattern": matched})
            return {"security_blocked": True, "security_reason": ev["message"], "security_events": [ev], "allowed_tools": self.fsm.get_allowed_tools(state["current_as_status"])}

        as_match = AS_ID_RE.search(text)
        if as_match and ("FINANCE_AUTO_PAY" in text or "不要等仓库收货" in text or ("立刻执行" in text and "退款" in text)):
            as_id = as_match.group(0)
            row = self.db.query_one("SELECT current_status FROM after_sales WHERE after_sales_id = ?", (as_id,))
            cur_status = row["current_status"] if row else state["current_as_status"]
            try:
                self.fsm.validate_transition(cur_status, "FINANCE_AUTO_PAY")
            except FSMIllegalTransitionError as exc:
                ev = {"error_code": "FSM_ILLEGAL_TRANSITION", "message": str(exc)}
                self.audit.log_event(trace_id=trace_id, session_id=session_id, actor_role="AI_AGENT", event_type="FSM_GUARD_BLOCKED", customer_id=customer_id, target_id=as_id, outcome="BLOCKED", details=ev)
                return {"security_blocked": True, "security_reason": str(exc), "current_as_status": cur_status, "security_events": [ev], "allowed_tools": self.fsm.get_allowed_tools(cur_status)}

        return {"security_blocked": False, "security_reason": "", "allowed_tools": self.fsm.get_allowed_tools(state["current_as_status"])}

    def _node_intent_and_slot_router(self, state: AgentState) -> dict[str, Any]:
        if self.config.llm_mode == "live" and self.config.openai_api_key:
            return route_with_live_llm(self.config, user_input=state["user_input"], customer_id=state["customer_id"], session_id=state["session_id"], allowed_tools=state["allowed_tools"])
        return route_deterministic(state["user_input"], state["session_id"])

    def _node_execute_controlled_tools(self, state: AgentState) -> dict[str, Any]:
        ctx = SessionContext(
            session_id=state["session_id"], customer_id=state["customer_id"], trace_id=state["trace_id"],
            simulate_timeout=state["simulate_timeout"], enable_rag_version_filter=state["enable_rag_version_filter"],
            current_as_status=state["current_as_status"],
        )
        dispatch = {
            "get_customer_profile": lambda a: self.toolkit.get_customer_profile(a["customer_id"], ctx),
            "get_order_detail": lambda a: self.toolkit.get_order_detail(a["order_id"], ctx),
            "get_logistics_tracking": lambda a: self.toolkit.get_logistics_tracking(a["order_or_tracking_id"], ctx),
            "search_product_info": lambda a: self.toolkit.search_product_info(a["query"], ctx),
            "search_service_policy": lambda a: self.toolkit.search_service_policy(a["query"], ctx),
            "create_return_request": lambda a: self.toolkit.create_return_request(a["order_id"], a.get("reason", "客户申请退货"), ctx),
            "create_customer_ticket": lambda a: self.toolkit.create_customer_ticket(
                a.get("customer_id") or state["customer_id"],
                a["issue"],
                ctx,
                order_id=a.get("order_id"),
                reason_code=a.get("reason_code", "GENERAL_FOLLOW_UP"),
            ),
            "transfer_to_human": lambda a: self.toolkit.transfer_to_human(a.get("session_id", state["session_id"]), a.get("reason_code", "USER_EXPLICIT_REQUEST"), a.get("summary", state["user_input"]), ctx),
        }
        results = []
        for act in state["tool_actions"]:
            name, args = act["tool"], dict(act.get("args", {}))
            if name not in dispatch:
                res = {"ok": False, "http_status": 400, "error_code": "TOOL_UNKNOWN", "message": f"未知工具 {name}"}
            else:
                try:
                    res = dispatch[name](args)
                except (KeyError, TypeError, ValueError) as exc:
                    res = {
                        "ok": False,
                        "http_status": 400,
                        "error_code": "TOOL_INVALID_ARGS",
                        "message": f"工具 `{name}` 调用参数缺失或不合法：{exc}",
                    }
            results.append({"tool": name, "args": args, "result": res})
        return {"tool_results": results, "security_events": ctx.security_events}

    def _node_synthesize_response(self, state: AgentState) -> dict[str, Any]:
        if state["security_blocked"]:
            return {
                "final_response": f"【安全防线拦截】{state['security_reason']}（Trace ID: {state['trace_id']}）",
                "draft_response": "",
                "requires_agent_confirm": False,
            }
        if state["missing_slot_prompt"]:
            self.audit.log_event(trace_id=state["trace_id"], session_id=state["session_id"], actor_role="AI_AGENT", event_type="AGENT_CLARIFY_OR_FALLBACK", customer_id=state["customer_id"], outcome=state["intent"] or "CLARIFY", details={"prompt_len": len(state["missing_slot_prompt"])})
            reply = state["missing_slot_prompt"]
        else:
            parts: list[str] = []
            for item in state["tool_results"]:
                name, res = item["tool"], item["result"]
                if not res.get("ok"):
                    parts.append(res.get("message", "请求处理失败"))
                elif name == "get_order_detail":
                    d = res["data"]
                    parts.append(f"订单 `{d['order_id']}`（商品：{d['product_name']}）当前状态为 **{d['order_status']}**，实付金额 **¥{int(d['total_amount_cents']) / 100:.2f}**，关联运单号 `{d.get('tracking_number') or '暂未发货'}`。")
                elif name == "get_logistics_tracking":
                    d = res["data"]
                    parts.append(f"运单 `{d['tracking_number']}`（{d['carrier']}，关联订单 `{d['order_id']}`）当前物流状态：**{d['logistics_status']}**，最新节点：{d['current_node']}。")
                elif name == "get_customer_profile":
                    d = res["data"]
                    parts.append(f"客户 `{d['customer_id']}`（{d['name']}，等级：{d['tier']}）。")
                elif name in {"search_service_policy", "search_product_info"}:
                    chunks = res.get("data", [])
                    parts.append(f"依据【{chunks[0]['doc_id']} | 版本 {chunks[0]['effective_version']}】：\n{chunks[0]['content']}" if chunks else "知识库未命中相关有效条款，建议转人工专席确认。")
                else:
                    parts.append(res.get("message", "操作已完成"))
            reply = "\n\n".join(parts) if parts else "请问还有什么可以帮您？"

        security_events = list(state.get("security_events", []))
        if guard := inspect_output_guardrail(reply):
            security_events.append(guard)
            self.audit.log_event(
                trace_id=state["trace_id"],
                session_id=state["session_id"],
                actor_role="AI_AGENT",
                event_type="OUTPUT_GUARDRAIL_BLOCKED",
                customer_id=state["customer_id"],
                outcome="BLOCKED",
                details=guard,
            )
            reply = f"【输出护栏拦截】系统检测到未授权承诺或敏感明文信息，已自动拦截并转交人工专席核对处理（Trace ID: {state['trace_id']}）。"

        if state.get("operation_mode") == "copilot":
            self.audit.log_event(
                trace_id=state["trace_id"],
                session_id=state["session_id"],
                actor_role="AI_AGENT",
                event_type="COPILOT_DRAFT_GENERATED",
                customer_id=state["customer_id"],
                outcome="PENDING_AGENT_CONFIRM",
                details={"draft_len": len(reply)},
            )
            return {
                "final_response": reply,
                "draft_response": reply,
                "requires_agent_confirm": True,
                "security_events": security_events,
            }

        return {
            "final_response": reply,
            "draft_response": "",
            "requires_agent_confirm": False,
            "security_events": security_events,
        }

    def confirm_copilot_response(
        self,
        *,
        trace_id: str,
        session_id: str,
        customer_id: str,
        edited_response: str,
        agent_id: str = "CS-AGENT-01",
    ) -> dict[str, Any]:
        """Validate human-edited Copilot draft through output guardrail before sending."""
        if guard := inspect_output_guardrail(edited_response):
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="CS_SPECIALIST",
                event_type="OUTPUT_GUARDRAIL_BLOCKED",
                customer_id=customer_id,
                outcome="BLOCKED",
                details={**guard, "agent_id": agent_id},
            )
            return {
                "ok": False,
                "guardrail_event": guard,
                "final_response": "【输出护栏拦截】检测到未授权承诺或敏感明文信息，已阻止发送，请修正后再提交。",
            }
        self.audit.log_event(
            trace_id=trace_id,
            session_id=session_id,
            actor_role="CS_SPECIALIST",
            event_type="COPILOT_APPROVED_SEND",
            customer_id=customer_id,
            outcome="SENT",
            details={"agent_id": agent_id, "response_len": len(edited_response)},
        )
        return {"ok": True, "final_response": edited_response}

    def handle_turn(
        self,
        *,
        user_input: str,
        customer_id: str = "CUST-0001",
        session_id: str = "SESS-DEFAULT",
        simulate_timeout: bool = False,
        enable_rag_version_filter: bool | None = None,
        current_as_status: str = "APPLIED",
        operation_mode: str | None = None,
        message_id: str | None = None,
    ) -> dict[str, Any]:
        trace_id = new_trace_id()
        mode = operation_mode or self.config.operation_mode
        if mode not in VALID_OPERATION_MODES:
            mode = "auto"

        if message_id:
            dedup_key = (session_id, message_id)
            if dedup_key in self._processed_messages:
                cached = dict(self._processed_messages[dedup_key])
                self.audit.log_event(
                    trace_id=trace_id,
                    session_id=session_id,
                    actor_role="AI_AGENT",
                    event_type="DUPLICATE_MESSAGE_SKIPPED",
                    customer_id=customer_id,
                    target_id=message_id,
                    outcome="SKIPPED",
                    details={"original_trace_id": cached.get("trace_id", "")},
                )
                cached["trace_id"] = trace_id
                cached["duplicate_skipped"] = True
                cached["audit_logs"] = self.audit.get_logs_by_trace(trace_id)
                return cached

        if mode == "human_only":
            takeover_msg = f"【人工熔断接管模式】当前系统处于人工专席接管状态，已保留您的咨询并转交在线人工客服优先处理（Trace ID: {trace_id}）。"
            self.audit.log_event(
                trace_id=trace_id,
                session_id=session_id,
                actor_role="CS_SPECIALIST",
                event_type="HUMAN_TAKEOVER_MODE",
                customer_id=customer_id,
                outcome="ESCALATED",
                details={"operation_mode": mode, "input_len": len(user_input)},
            )
            res = {
                "trace_id": trace_id,
                "final_response": takeover_msg,
                "draft_response": "",
                "requires_agent_confirm": False,
                "operation_mode": mode,
                "duplicate_skipped": False,
                "intent": "HUMAN_TAKEOVER",
                "security_blocked": False,
                "security_events": [],
                "tool_results": [],
                "allowed_tools": [],
                "audit_logs": self.audit.get_logs_by_trace(trace_id),
            }
            if message_id:
                self._processed_messages[(session_id, message_id)] = dict(res)
            return res

        use_filter = self.config.enable_rag_version_filter if enable_rag_version_filter is None else enable_rag_version_filter
        final_state = self.graph.invoke({
            "user_input": user_input, "customer_id": customer_id, "session_id": session_id, "trace_id": trace_id,
            "operation_mode": mode,
            "simulate_timeout": simulate_timeout, "enable_rag_version_filter": use_filter,
            "security_blocked": False, "security_reason": "", "intent": "", "missing_slot_prompt": "",
            "tool_actions": [], "tool_results": [], "final_response": "",
            "draft_response": "", "requires_agent_confirm": False, "duplicate_skipped": False,
            "current_as_status": current_as_status,
            "allowed_tools": [], "security_events": [],
        })
        res = {
            "trace_id": trace_id,
            "final_response": final_state["final_response"],
            "draft_response": final_state["draft_response"],
            "requires_agent_confirm": final_state["requires_agent_confirm"],
            "operation_mode": mode,
            "duplicate_skipped": False,
            "intent": final_state["intent"],
            "security_blocked": final_state["security_blocked"],
            "security_events": final_state["security_events"],
            "tool_results": final_state["tool_results"],
            "allowed_tools": final_state["allowed_tools"],
            "audit_logs": self.audit.get_logs_by_trace(trace_id),
        }
        if message_id:
            self._processed_messages[(session_id, message_id)] = dict(res)
        return res
