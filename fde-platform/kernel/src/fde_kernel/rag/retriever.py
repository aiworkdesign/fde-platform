"""Slot 2: Parameterized deterministic RAG retriever with metadata version pre-filtering."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class KnowledgeChunk:
    doc_id: str
    title: str
    effective_version: str
    status: str
    section: str
    content: str
    source_file: str


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, re.DOTALL)
    if not match:
        return {}, raw_text
    fm_block, body = match.group(1), match.group(2)
    try:
        import yaml  # type: ignore

        parsed = yaml.safe_load(fm_block) or {}
        return {str(k): str(v) for k, v in parsed.items()}, body
    except ImportError:
        meta: dict[str, str] = {}
        for line in fm_block.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and ":" in s:
                k, v = s.split(":", 1)
                meta[k.strip()] = v.strip().strip('"').strip("'")
        return meta, body


def _bigrams(text: str) -> set[str]:
    cleaned = re.sub(r"[\s\W_]+", "", text.lower())
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


class VersionedKnowledgeRetriever:
    """Chunks markdown knowledge docs and enforces parameterized version/status pre-filtering."""

    def __init__(
        self,
        knowledge_dir: Path,
        *,
        active_version: str | None = None,
        active_status: str = "active",
    ) -> None:
        self.knowledge_dir = Path(knowledge_dir)
        self.active_version = active_version
        self.active_status = active_status
        self.chunks: list[KnowledgeChunk] = []
        self._load_chunks()

    def _load_chunks(self) -> None:
        self.chunks.clear()
        if not self.knowledge_dir.is_dir():
            return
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
        active_version: str | None = None,
        doc_id_prefixes: tuple[str, ...] | None = None,
        top_k: int = 3,
    ) -> list[KnowledgeChunk]:
        """Pre-filter by doc_id_prefixes and active version/status before similarity scoring."""
        candidates = self.chunks
        if doc_id_prefixes:
            candidates = [c for c in candidates if c.doc_id.startswith(doc_id_prefixes)]

        if enable_version_filter:
            target_ver = active_version if active_version is not None else self.active_version
            candidates = [
                c
                for c in candidates
                if c.status == self.active_status
                and (target_ver is None or c.effective_version == target_ver)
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
            score = overlap + kw_hits
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [c for _, c in scored[:top_k]]
