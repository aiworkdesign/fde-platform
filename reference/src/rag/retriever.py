"""Local deterministic RAG retriever with mandatory metadata version filtering."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class KnowledgeChunk:
    doc_id: str
    title: str
    effective_version: str
    status: str
    section: str
    content: str
    source_file: str


def _parse_frontmatter(raw_text: str) -> tuple[dict, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, re.DOTALL)
    if not match:
        return {}, raw_text
    meta = yaml.safe_load(match.group(1)) or {}
    return meta, match.group(2)


def _bigrams(text: str) -> set[str]:
    cleaned = re.sub(r"[\s\W_]+", "", text.lower())
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


class PolicyKnowledgeRetriever:
    """Chunks markdown knowledge docs and enforces physical metadata filtering."""

    def __init__(self, knowledge_dir: Path) -> None:
        self.knowledge_dir = knowledge_dir
        self.chunks: list[KnowledgeChunk] = []
        self._load_chunks()

    def _load_chunks(self) -> None:
        self.chunks.clear()
        for md_path in sorted(self.knowledge_dir.glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            doc_id = str(meta.get("doc_id", md_path.stem))
            title = str(meta.get("title", md_path.stem))
            eff_ver = str(meta.get("effective_version", "unknown"))
            status = str(meta.get("status", "unknown"))

            sections = re.split(r"(?=^##\s+)", body, flags=re.MULTILINE)
            for sec in sections:
                sec_text = sec.strip()
                if not sec_text:
                    continue
                first_line = sec_text.splitlines()[0].lstrip("#").strip()
                self.chunks.append(
                    KnowledgeChunk(
                        doc_id=doc_id,
                        title=title,
                        effective_version=eff_ver,
                        status=status,
                        section=first_line,
                        content=sec_text,
                        source_file=md_path.name,
                    )
                )

    def search(
        self,
        query: str,
        *,
        enable_version_filter: bool = True,
        doc_id_prefixes: tuple[str, ...] | None = None,
        top_k: int = 3,
    ) -> list[KnowledgeChunk]:
        """Retrieve top_k chunks, enforcing effective_version=2026_Q1 & active status when enabled."""
        candidates = self.chunks
        if doc_id_prefixes:
            candidates = [c for c in candidates if c.doc_id.startswith(doc_id_prefixes)]

        if enable_version_filter:
            candidates = [
                c
                for c in candidates
                if c.effective_version == "2026_Q1" and c.status == "active"
            ]

        q_lower = query.lower()
        q_bigrams = _bigrams(query)
        keywords = [w for w in re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]{2,}", q_lower) if len(w) >= 2]

        scored: list[tuple[float, KnowledgeChunk]] = []
        for chunk in candidates:
            haystack = f"{chunk.title}\n{chunk.section}\n{chunk.content}".lower()
            c_bigrams = _bigrams(haystack)
            overlap = len(q_bigrams & c_bigrams)
            kw_hits = sum(3 for kw in keywords if kw in haystack)
            # Slight boost if query asks about return policy days and chunk contains 天
            bonus = 2.0 if ("天" in query and ("7 天" in haystack or "7天" in haystack or "15 天" in haystack)) else 0.0
            score = overlap + kw_hits + bonus
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [c for _, c in scored[:top_k]]
