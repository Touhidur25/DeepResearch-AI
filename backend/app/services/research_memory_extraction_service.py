
import hashlib
import re
from typing import Any


class ResearchMemoryExtractionService:
    """
    Extract reusable, source-grounded memories from completed research.

    This service is deterministic and does not make LLM/API calls.
    """

    MEMORY_TYPES = {
        "finding",
        "conclusion",
        "context",
        "open_question",
    }

    CONFIDENCE_MAP = {
        "very_high": 0.95,
        "high": 0.85,
        "medium": 0.65,
        "moderate": 0.65,
        "low": 0.35,
        "very_low": 0.15,
    }

    MAX_FINDINGS = 30
    MAX_CONCLUSIONS = 5
    MAX_OPEN_QUESTIONS = 20
    MAX_CONTENT_LENGTH = 5000

    @staticmethod
    def _normalize_text(value: str) -> str:
        value = value.replace("\x00", "")
        value = value.replace("\r\n", "\n")
        value = value.replace("\r", "\n")

        lines = [
            line.strip()
            for line in value.split("\n")
        ]

        return "\n".join(
            line for line in lines if line
        ).strip()

    @staticmethod
    def _calculate_hash(content: str) -> str:
        normalized = " ".join(content.split()).casefold()

        return hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _confidence_to_float(value: Any) -> float:
        if isinstance(value, bool):
            return 0.0

        if isinstance(value, (int, float)):
            return max(0.0, min(1.0, float(value)))

        if isinstance(value, str):
            normalized = value.strip().lower().replace(" ", "_")

            if normalized in ResearchMemoryExtractionService.CONFIDENCE_MAP:
                return ResearchMemoryExtractionService.CONFIDENCE_MAP[
                    normalized
                ]

            try:
                numeric_value = float(normalized)
            except ValueError:
                return 0.0

            return max(0.0, min(1.0, numeric_value))

        return 0.0

    @staticmethod
    def _get_source_map(
        research_result: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        source_summaries = (
            research_result.get("source_summaries") or []
        )

        if not isinstance(source_summaries, list):
            return {}

        source_map = {}

        for source in source_summaries:
            if not isinstance(source, dict):
                continue

            source_id = str(
                source.get("source_id") or ""
            ).strip()

            if source_id:
                source_map[source_id] = source

        return source_map

    def _build_source_references(
        self,
        finding: dict[str, Any],
        source_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Accept evidence only when its exact quote exists
        in the original extracted source content.
        """

        if finding.get("verification_status") != "verified":
            return []

        verified_source_ids = {
            str(source_id).strip()
            for source_id in (
                finding.get("verified_source_ids") or []
            )
            if source_id
        }

        if not verified_source_ids:
            return []

        evidence_items = finding.get("evidence") or []

        if not isinstance(evidence_items, list):
            return []

        references = []
        seen = set()

        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                continue

            source_id = str(
                evidence.get("source_id") or ""
            ).strip()

            quote = self._normalize_text(
                str(evidence.get("quote") or "")
            )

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

            if not isinstance(original_content, str):
                continue

            if quote not in original_content:
                continue

            reference_key = (source_id, quote)

            if reference_key in seen:
                continue

            seen.add(reference_key)

            references.append(
                {
                    "source_id": source_id,
                    "title": str(
                        source.get("title") or ""
                    ),
                    "url": str(
                        source.get("url") or ""
                    ),
                    "quote": quote,
                    "source_category": str(
                        source.get("source_category") or "unknown"
                    ),
                }
            )

        return references

    def _build_memory(
        self,
        project_id: str,
        task_id: str,
        memory_type: str,
        content: str,
        confidence: float,
        source_references: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        content = self._normalize_text(content)

        if not content:
            return None

        content = content[:self.MAX_CONTENT_LENGTH].strip()

        if not content:
            return None

        if memory_type not in self.MEMORY_TYPES:
            return None

        return {
            "project_id": str(project_id),
            "task_id": str(task_id),
            "memory_type": memory_type,
            "content": content,
            "content_hash": self._calculate_hash(content),
            "confidence": max(
                0.0,
                min(1.0, confidence),
            ),
            "source_references": source_references or [],
            "memory_metadata": metadata or {},
        }

    def _extract_verified_findings(
        self,
        project_id: str,
        task_id: str,
        research_result: dict[str, Any],
        source_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        findings = research_result.get("verified_findings") or []

        if not isinstance(findings, list):
            return []

        memories = []

        for finding in findings:
            if not isinstance(finding, dict):
                continue

            if finding.get("verification_status") != "verified":
                continue

            references = self._build_source_references(
                finding,
                source_map,
            )

            # A finding without validated original evidence
            # must never become a persistent verified memory.
            if not references:
                continue

            claim = self._normalize_text(
                str(finding.get("finding") or "")
            )

            if not claim:
                continue

            explanation = self._normalize_text(
                str(finding.get("explanation") or "")
            )

            content_parts = [
                f"Verified research finding: {claim}"
            ]

            if explanation:
                content_parts.append(
                    f"Explanation: {explanation}"
                )

            content = "\n\n".join(content_parts)

            confidence = self._confidence_to_float(
                finding.get(
                    "verification_confidence",
                    finding.get("confidence"),
                )
            )

            memory = self._build_memory(
                project_id=project_id,
                task_id=task_id,
                memory_type="finding",
                content=content,
                confidence=confidence,
                source_references=references,
                metadata={
                    "origin": "verified_research_finding",
                    "verification_status": "verified",
                    "verified_source_ids": sorted(
                        {
                            reference["source_id"]
                            for reference in references
                        }
                    ),
                },
            )

            if memory:
                memories.append(memory)

            if len(memories) >= self.MAX_FINDINGS:
                break

        return memories

    def _extract_conclusions(
        self,
        project_id: str,
        task_id: str,
        research_result: dict[str, Any],
        source_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Extract only explicit conclusion fields.

        Conclusions must have validated evidence references;
        arbitrary report text is not promoted to memory.
        """

        conclusion_values = []

        for key in (
            "overall_conclusion",
            "research_conclusion",
            "final_conclusion",
            "conclusion",
        ):
            value = research_result.get(key)

            if isinstance(value, str) and value.strip():
                conclusion_values.append(value)

            elif isinstance(value, list):
                conclusion_values.extend(
                    item
                    for item in value
                    if isinstance(item, str) and item.strip()
                )

        memories = []
        seen = set()

        for conclusion in conclusion_values:
            normalized = self._normalize_text(conclusion)

            if not normalized:
                continue

            content_hash = self._calculate_hash(normalized)

            if content_hash in seen:
                continue

            seen.add(content_hash)

            # A conclusion is only promoted when it is supported
            # by at least one verified finding from this result.
            supporting_findings = self._extract_verified_findings(
                project_id,
                task_id,
                {
                    "verified_findings": (
                        research_result.get("verified_findings") or []
                    )
                },
                source_map,
            )

            if not supporting_findings:
                continue

            references = []

            for finding_memory in supporting_findings:
                references.extend(
                    finding_memory["source_references"]
                )

            memory = self._build_memory(
                project_id=project_id,
                task_id=task_id,
                memory_type="conclusion",
                content=f"Research conclusion: {normalized}",
                confidence=min(
                    (
                        item["confidence"]
                        for item in supporting_findings
                    ),
                    default=0.0,
                ),
                source_references=references,
                metadata={
                    "origin": "explicit_research_conclusion",
                    "supporting_verified_findings": len(
                        supporting_findings
                    ),
                },
            )

            if memory:
                memories.append(memory)

            if len(memories) >= self.MAX_CONCLUSIONS:
                break

        return memories

    def _extract_context(
        self,
        project_id: str,
        task_id: str,
        task_topic: str | None,
    ) -> list[dict[str, Any]]:
        if not task_topic or not task_topic.strip():
            return []

        memory = self._build_memory(
            project_id=project_id,
            task_id=task_id,
            memory_type="context",
            content=f"Research topic: {task_topic.strip()}",
            confidence=1.0,
            metadata={
                "origin": "research_task_topic",
            },
        )

        return [memory] if memory else []

    def _extract_open_questions(
        self,
        project_id: str,
        task_id: str,
        research_result: dict[str, Any],
    ) -> list[dict[str, Any]]:
        questions = research_result.get("unanswered_questions") or []

        if not isinstance(questions, list):
            return []

        memories = []
        seen = set()

        for item in questions:
            if isinstance(item, str):
                question = item

            elif isinstance(item, dict):
                question = (
                    item.get("question")
                    or item.get("description")
                    or item.get("title")
                    or ""
                )

            else:
                continue

            question = self._normalize_text(str(question))

            if not question:
                continue

            question_hash = self._calculate_hash(question)

            if question_hash in seen:
                continue

            seen.add(question_hash)

            memory = self._build_memory(
                project_id=project_id,
                task_id=task_id,
                memory_type="open_question",
                content=f"Unresolved research question: {question}",
                confidence=0.5,
                metadata={
                    "origin": "unanswered_research_question",
                },
            )

            if memory:
                memories.append(memory)

            if len(memories) >= self.MAX_OPEN_QUESTIONS:
                break

        return memories

    def extract_memories(
        self,
        project_id: str,
        task_id: str,
        research_result: dict[str, Any],
        task_topic: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Extract curated memories from a completed research result.

        Priority:
        1. Evidence-validated findings.
        2. Explicit conclusions supported by verified findings.
        3. Research topic context.
        4. Unanswered research questions.
        """

        if not isinstance(research_result, dict):
            raise ValueError(
                "research_result must be a dictionary."
            )

        project_id = str(project_id)
        task_id = str(task_id)

        source_map = self._get_source_map(research_result)

        memories = []

        memories.extend(
            self._extract_verified_findings(
                project_id,
                task_id,
                research_result,
                source_map,
            )
        )

        memories.extend(
            self._extract_conclusions(
                project_id,
                task_id,
                research_result,
                source_map,
            )
        )

        memories.extend(
            self._extract_context(
                project_id,
                task_id,
                task_topic,
            )
        )

        memories.extend(
            self._extract_open_questions(
                project_id,
                task_id,
                research_result,
            )
        )

        # Remove duplicate content within the same extraction batch.
        unique_memories = []
        seen_hashes = set()

        for memory in memories:
            content_hash = memory["content_hash"]

            if content_hash in seen_hashes:
                continue

            seen_hashes.add(content_hash)
            unique_memories.append(memory)

        return unique_memories
