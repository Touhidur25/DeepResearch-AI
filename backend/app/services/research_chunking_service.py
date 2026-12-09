
import hashlib
from typing import Any


class ResearchChunkingService:
    """Build source-grounded chunks for research RAG indexing."""

    DEFAULT_CHUNK_SIZE = 1800
    DEFAULT_CHUNK_OVERLAP = 250

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ):
        if chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero.")

        if chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative.")

        if chunk_overlap >= chunk_size:
            raise ValueError(
                "chunk_overlap must be smaller than chunk_size."
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def _normalize_text(text: str) -> str:
        text = text.replace("\x00", "")
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        lines = [
            line.rstrip()
            for line in text.split("\n")
        ]

        return "\n".join(lines).strip()

    @staticmethod
    def _calculate_hash(content: str) -> str:
        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    def _split_text(
        self,
        text: str,
    ) -> list[str]:
        text = self._normalize_text(text)

        if not text:
            return []

        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        text_length = len(text)

        while start < text_length:
            end = min(
                start + self.chunk_size,
                text_length,
            )

            if end < text_length:
                minimum_boundary = (
                    start + int(self.chunk_size * 0.65)
                )

                boundaries = [
                    text.rfind("\n\n", minimum_boundary, end),
                    text.rfind("\n", minimum_boundary, end),
                    text.rfind(". ", minimum_boundary, end),
                    text.rfind("? ", minimum_boundary, end),
                    text.rfind("! ", minimum_boundary, end),
                    text.rfind(" ", minimum_boundary, end),
                ]

                boundary = max(boundaries)

                if boundary > start:
                    end = boundary + 1

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= text_length:
                break

            start = max(
                start + 1,
                end - self.chunk_overlap,
            )

        return chunks

    def _build_chunk(
        self,
        task_id: str,
        source_id: str,
        chunk_type: str,
        chunk_index: int,
        content: str,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "task_id": task_id,
            "source_id": source_id,
            "chunk_type": chunk_type,
            "chunk_index": chunk_index,
            "content": content,
            "content_hash": self._calculate_hash(content),
            "chunk_metadata": metadata,
        }

    def _build_source_chunks(
        self,
        task_id: str,
        source: dict[str, Any],
    ) -> list[dict[str, Any]]:
        source_id = str(
            source.get("source_id") or ""
        ).strip()

        content = source.get(
            "extracted_content",
            "",
        )

        if not source_id or not isinstance(content, str):
            return []

        if not content.strip():
            return []

        text_chunks = self._split_text(content)

        metadata = {
            "title": source.get("title", ""),
            "url": source.get("url", ""),
            "source_category": source.get(
                "source_category",
                "unknown",
            ),
            "credibility_score": source.get(
                "credibility_score"
            ),
            "source_type": "research_source",
        }

        return [
            self._build_chunk(
                task_id=task_id,
                source_id=source_id,
                chunk_type="source_content",
                chunk_index=index,
                content=chunk,
                metadata=metadata,
            )
            for index, chunk in enumerate(text_chunks)
        ]

    def _build_verified_finding_chunks(
        self,
        task_id: str,
        finding: dict[str, Any],
        source_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if finding.get("verification_status") != "verified":
            return []

        verified_source_ids = {
            str(source_id)
            for source_id in (
                finding.get("verified_source_ids") or []
            )
            if source_id
        }

        if not verified_source_ids:
            return []

        claim = str(
            finding.get("finding") or ""
        ).strip()

        explanation = str(
            finding.get("explanation") or ""
        ).strip()

        evidence_items = finding.get("evidence") or []

        chunks = []

        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                continue

            source_id = str(
                evidence.get("source_id") or ""
            ).strip()

            quote = str(
                evidence.get("quote") or ""
            ).strip()

            if (
                not source_id
                or source_id not in verified_source_ids
                or not quote
            ):
                continue

            source = source_map.get(source_id)

            if not source:
                continue

            original_content = source.get(
                "extracted_content",
                "",
            )

            if (
                not isinstance(original_content, str)
                or quote not in original_content
            ):
                continue

            content_parts = []

            if claim:
                content_parts.append(
                    f"Research finding: {claim}"
                )

            if explanation:
                content_parts.append(
                    f"Explanation: {explanation}"
                )

            content_parts.append(
                f"Supporting evidence: {quote}"
            )

            content = "\n\n".join(content_parts)

            metadata = {
                "title": source.get("title", ""),
                "url": source.get("url", ""),
                "source_category": source.get(
                    "source_category",
                    "unknown",
                ),
                "credibility_score": source.get(
                    "credibility_score"
                ),
                "source_type": "verified_finding",
                "finding": claim,
                "finding_explanation": explanation,
                "evidence_quote": quote,
                "verification_status": "verified",
                "verification_confidence": finding.get(
                    "verification_confidence",
                    "low",
                ),
            }

            chunks.append(
                self._build_chunk(
                    task_id=task_id,
                    source_id=source_id,
                    chunk_type="verified_finding",
                    chunk_index=0,
                    content=content,
                    metadata=metadata,
                )
            )

        return chunks

    def build_chunks(
        self,
        task_id: str,
        research_result: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Build source-content and verified-finding chunks
        from a completed research result.
        """

        if not isinstance(research_result, dict):
            raise ValueError(
                "research_result must be a dictionary."
            )

        task_id = str(task_id)

        source_summaries = (
            research_result.get("source_summaries") or []
        )

        verified_findings = (
            research_result.get("verified_findings") or []
        )

        if not isinstance(source_summaries, list):
            source_summaries = []

        if not isinstance(verified_findings, list):
            verified_findings = []

        source_map = {}

        for source in source_summaries:
            if not isinstance(source, dict):
                continue

            source_id = str(
                source.get("source_id") or ""
            ).strip()

            if source_id:
                source_map[source_id] = source

        chunks = []

        for source in source_summaries:
            if not isinstance(source, dict):
                continue

            chunks.extend(
                self._build_source_chunks(
                    task_id=task_id,
                    source=source,
                )
            )

        for finding in verified_findings:
            if not isinstance(finding, dict):
                continue

            chunks.extend(
                self._build_verified_finding_chunks(
                    task_id=task_id,
                    finding=finding,
                    source_map=source_map,
                )
            )

        # Assign unique sequential indexes per source and chunk type.
        next_indexes: dict[tuple[str, str], int] = {}

        for chunk in chunks:
            key = (
                chunk["source_id"],
                chunk["chunk_type"],
            )

            chunk["chunk_index"] = next_indexes.get(key, 0)
            next_indexes[key] = chunk["chunk_index"] + 1

        return chunks
