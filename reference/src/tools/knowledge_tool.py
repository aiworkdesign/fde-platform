"""Knowledge RAG tools enforcing effective_version=2026_Q1 filtering."""

from __future__ import annotations

from typing import Any

from core.audit_logger import AuditLogger
from rag.retriever import PolicyKnowledgeRetriever
from rules.fsm_gateway import FSMGateway
from tools.base import SessionContext, ensure_fsm_tool_allowed, record_tool


def search_product_info(rag: PolicyKnowledgeRetriever, fsm: FSMGateway, audit: AuditLogger, query: str, ctx: SessionContext) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "search_product_info"):
        return record_tool(ctx, "search_product_info", {"query": query}, blocked)

    chunks = rag.search(query, enable_version_filter=ctx.enable_rag_version_filter, doc_id_prefixes=("FAQ-PROD", "POL-RET"), top_k=3)
    res = {
        "ok": True,
        "http_status": 200,
        "data": [{"doc_id": c.doc_id, "effective_version": c.effective_version, "section": c.section, "content": c.content} for c in chunks],
    }
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="RAG_QUERY", tool_name="search_product_info", customer_id=ctx.customer_id,
        outcome="SUCCESS", details={"matched_docs": [c.doc_id for c in chunks], "version_filter": ctx.enable_rag_version_filter},
    )
    return record_tool(ctx, "search_product_info", {"query": query}, res)


def search_service_policy(rag: PolicyKnowledgeRetriever, fsm: FSMGateway, audit: AuditLogger, query: str, ctx: SessionContext) -> dict[str, Any]:
    if blocked := ensure_fsm_tool_allowed(fsm, audit, ctx, "search_service_policy"):
        return record_tool(ctx, "search_service_policy", {"query": query}, blocked)

    chunks = rag.search(query, enable_version_filter=ctx.enable_rag_version_filter, doc_id_prefixes=("POL-", "SOP-"), top_k=3)
    res = {
        "ok": True,
        "http_status": 200,
        "data": [{"doc_id": c.doc_id, "effective_version": c.effective_version, "status": c.status, "section": c.section, "content": c.content} for c in chunks],
    }
    audit.log_event(
        trace_id=ctx.trace_id, session_id=ctx.session_id, actor_role=ctx.role_code,
        event_type="RAG_QUERY", tool_name="search_service_policy", customer_id=ctx.customer_id,
        outcome="SUCCESS", details={"matched_docs": [f"{c.doc_id}:{c.effective_version}" for c in chunks]},
    )
    return record_tool(ctx, "search_service_policy", {"query": query}, res)
