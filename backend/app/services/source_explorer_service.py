
import uuid
from typing import Any

from app.repositories.citation_explorer_repository import (
    CitationExplorerRepository,
)
from app.schemas.source_explorer import (
    SourceExplorerContentResponse,
    SourceExplorerDetail,
    SourceExplorerFinding,
    SourceExplorerFindingsResponse,
    SourceExplorerItem,
    SourceExplorerListResponse,
)
from app.services.citation_explorer_service import (
    CitationExplorerService,
)


class SourceExplorerService:
    """
    Provides source discovery and inspection using persisted
    ResearchResult JSON data.

    No duplicate source or citation tables are created.
    """

    SCORE_FIELDS = (
        "credibility_score",
        "relevance_score",
        "authority_score",
        "content_quality_score",
        "evidence_quality_score",
    )

    def __init__(self, db):
        self.repository = CitationExplorerRepository(db)
        self.citation_service = CitationExplorerService(db)

    @staticmethod
    def _string(value: Any) -> str | None:
        return CitationExplorerService._string(value)

    @staticmethod
    def _as_list(value: Any) -> list[Any]:
        return CitationExplorerService._as_list(value)

    @staticmethod
    def _score(value: Any) -> float | None:
        if value is None:
            return None

        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            return None

    def _get_payload(self, task_id: uuid.UUID) -> dict[str, Any]:
        payload = self.citation_service._get_result_payload(task_id)

        if payload is None:
            raise LookupError("Research result was not found.")

        if not isinstance(payload, dict):
            raise ValueError("Invalid research result payload.")

        return payload

    def _get_sources(
        self,
        task_id: uuid.UUID,
    ) -> dict[str, dict[str, Any]]:
        payload = self._get_payload(task_id)

        sources = CitationExplorerService._build_source_catalog(
            payload
        )

        # Preserve original source metadata for searching even when
        # source_summaries overrides the displayed title.
        for collection_name in (
            "sources",
            "processed_sources",
            "source_summaries",
        ):
            for item in self._as_list(
                payload.get(collection_name)
            ):
                record = CitationExplorerService._as_dict(item)
                source_id = self._string(
                    record.get("source_id")
                )

                if not source_id or source_id not in sources:
                    continue

                search_values = [
                    self._string(record.get(field))
                    for field in (
                        "source_id",
                        "title",
                        "name",
                        "url",
                        "author",
                        "publisher",
                        "summary",
                        "source_summary",
                    )
                ]

                existing = sources[source_id].get(
                    "_search_text",
                    "",
                )

                sources[source_id]["_search_text"] = " ".join(
                    value
                    for value in (
                        existing,
                        *search_values,
                    )
                    if value
                )

        # Citation Explorer's catalog does not currently expose
        # credibility_score, so merge all assessment scores here.
        for item in self._as_list(
            payload.get("assessed_sources")
        ):
            assessment = CitationExplorerService._as_dict(item)
            source_id = self._string(
                assessment.get("source_id")
            )

            if not source_id or source_id not in sources:
                continue

            source = sources[source_id]

            for field in self.SCORE_FIELDS:
                score = assessment.get(field)

                if score is not None:
                    source[field] = score

            if not source.get("publisher_type"):
                source["publisher_type"] = assessment.get(
                    "publisher_type"
                )

            if not source.get("source_category"):
                source["source_category"] = (
                    assessment.get("source_category")
                    or assessment.get("category")
                )

            if not source.get("assessment_reasons"):
                source["assessment_reasons"] = (
                    assessment.get("assessment_reasons")
                )

            if not source.get("limitations"):
                source["limitations"] = assessment.get(
                    "limitations"
                )

        return sources

    def _get_findings(
        self,
        task_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        payload = self._get_payload(task_id)

        return CitationExplorerService._build_findings(
            payload
        )

    @staticmethod
    def _get_source_summary(
        source: dict[str, Any],
    ) -> str | None:
        return (
            SourceExplorerService._string(
                source.get("summary")
            )
            or SourceExplorerService._string(
                source.get("source_summary")
            )
        )

    @classmethod
    def _build_source_metrics(
        cls,
        source_id: str,
        findings: list[dict[str, Any]],
    ) -> dict[str, int]:
        finding_indices: set[int] = set()
        evidence_quotes: set[str] = set()
        citation_ids: set[str] = set()

        for finding_index, finding in enumerate(findings):
            for evidence_item in cls._as_list(
                finding.get("evidence")
            ):
                evidence = CitationExplorerService._as_dict(
                    evidence_item
                )

                evidence_source_id = cls._string(
                    evidence.get("source_id")
                )

                quote = cls._string(
                    evidence.get("quote")
                )

                if evidence_source_id != source_id or not quote:
                    continue

                finding_indices.add(finding_index)

                normalized_quote = (
                    CitationExplorerService._normalize_text(
                        quote
                    )
                )

                if normalized_quote:
                    evidence_quotes.add(normalized_quote)

                    citation_ids.add(
                        CitationExplorerService._make_citation_id(
                            source_id,
                            quote,
                        )
                    )

        return {
            "findings_count": len(finding_indices),
            "evidence_count": len(evidence_quotes),
            "citation_count": len(citation_ids),
        }

    @classmethod
    def _build_source_item(
        cls,
        source_id: str,
        source: dict[str, Any],
        findings: list[dict[str, Any]],
    ) -> SourceExplorerItem:
        extracted_content = cls._string(
            source.get("extracted_content")
        )

        metrics = cls._build_source_metrics(
            source_id,
            findings,
        )

        return SourceExplorerItem(
            source_id=source_id,
            title=(
                cls._string(source.get("title"))
                or cls._string(source.get("name"))
            ),
            url=cls._string(source.get("url")),
            author=cls._string(source.get("author")),
            publisher=cls._string(source.get("publisher")),
            published_at=(
                cls._string(source.get("published_at"))
                or cls._string(source.get("published_date"))
            ),
            retrieved_at=cls._string(
                source.get("retrieved_at")
            ),
            source_category=(
                cls._string(source.get("source_category"))
                or cls._string(source.get("category"))
            ),
            publisher_type=cls._string(
                source.get("publisher_type")
            ),
            credibility_score=cls._score(
                source.get("credibility_score")
            ),
            relevance_score=cls._score(
                source.get("relevance_score")
            ),
            authority_score=cls._score(
                source.get("authority_score")
            ),
            content_quality_score=cls._score(
                source.get("content_quality_score")
            ),
            evidence_quality_score=cls._score(
                source.get("evidence_quality_score")
            ),
            summary=cls._get_source_summary(source),
            extracted_content_available=bool(
                extracted_content
            ),
            **metrics,
        )

    def list_sources(
        self,
        task_id: uuid.UUID,
        *,
        query: str | None = None,
        category: str | None = None,
        publisher_type: str | None = None,
        min_credibility: float | None = None,
        min_relevance: float | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> SourceExplorerListResponse:
        sources = self._get_sources(task_id)
        findings = self._get_findings(task_id)

        items = [
            self._build_source_item(
                source_id,
                source,
                findings,
            )
            for source_id, source in sources.items()
        ]

        if query:
            search_query = query.strip().casefold()

            if search_query:
                items = [
                    item
                    for item in items
                    if search_query in " ".join(
                        value
                        for value in (
                            item.source_id,
                            item.title,
                            item.url,
                            item.author,
                            item.publisher,
                            item.summary,
                            sources[item.source_id].get(
                                "_search_text",
                                "",
                            ),
                        )
                        if value
                    ).casefold()
                ]

        if category:
            expected_category = category.strip().casefold()

            items = [
                item
                for item in items
                if (
                    item.source_category or ""
                ).casefold() == expected_category
            ]

        if publisher_type:
            expected_type = publisher_type.strip().casefold()

            items = [
                item
                for item in items
                if (
                    item.publisher_type or ""
                ).casefold() == expected_type
            ]

        if min_credibility is not None:
            items = [
                item
                for item in items
                if (
                    item.credibility_score is not None
                    and item.credibility_score >= min_credibility
                )
            ]

        if min_relevance is not None:
            items = [
                item
                for item in items
                if (
                    item.relevance_score is not None
                    and item.relevance_score >= min_relevance
                )
            ]

        items.sort(
            key=lambda item: (
                (item.title or "").casefold(),
                item.source_id,
            )
        )

        total = len(items)
        paginated_items = items[offset:offset + limit]

        return SourceExplorerListResponse(
            task_id=str(task_id),
            total=total,
            offset=offset,
            limit=limit,
            has_more=(offset + len(paginated_items)) < total,
            sources=paginated_items,
        )

    def get_source(
        self,
        task_id: uuid.UUID,
        source_id: str,
    ) -> SourceExplorerDetail:
        sources = self._get_sources(task_id)
        findings = self._get_findings(task_id)

        source = sources.get(source_id)

        if source is None:
            raise LookupError("Research source was not found.")

        item = self._build_source_item(
            source_id,
            source,
            findings,
        )

        detail_data = item.model_dump()

        detail_data["assessment_reasons"] = [
            str(value)
            for value in self._as_list(
                source.get("assessment_reasons")
            )
            if value is not None
        ]

        detail_data["source_limitations"] = [
            str(value)
            for value in self._as_list(
                source.get("limitations")
            )
            if value is not None
        ]

        return SourceExplorerDetail.model_validate(
            detail_data
        )

    def get_source_findings(
        self,
        task_id: uuid.UUID,
        source_id: str,
    ) -> SourceExplorerFindingsResponse:
        sources = self._get_sources(task_id)
        findings = self._get_findings(task_id)

        source = sources.get(source_id)
        output: list[SourceExplorerFinding] = []

        for finding_index, finding in enumerate(findings):
            for source_evidence_id, quote in (
                CitationExplorerService._iter_finding_evidence(
                    finding
                )
            ):
                if source_evidence_id != source_id:
                    continue

                if source is None:
                    evidence_status = "source_missing"
                else:
                    evidence_status = (
                        CitationExplorerService._get_evidence_status(
                            source,
                            quote,
                        )
                    )

                output.append(
                    SourceExplorerFinding(
                        finding_index=finding_index,
                        finding=self._string(
                            finding.get("finding")
                        ) or "",
                        explanation=self._string(
                            finding.get("explanation")
                        ) or "",
                        confidence=self._string(
                            finding.get("confidence")
                        ),
                        verification_status=self._string(
                            finding.get("verification_status")
                        ),
                        verification_explanation=self._string(
                            finding.get(
                                "verification_explanation"
                            )
                        ),
                        supporting_source_ids=[
                            str(value)
                            for value in self._as_list(
                                finding.get(
                                    "supporting_source_ids"
                                )
                            )
                            if value is not None
                        ],
                        verified_source_ids=[
                            str(value)
                            for value in self._as_list(
                                finding.get("verified_source_ids")
                            )
                            if value is not None
                        ],
                        unsupported_source_ids=[
                            str(value)
                            for value in self._as_list(
                                finding.get(
                                    "unsupported_source_ids"
                                )
                            )
                            if value is not None
                        ],
                        quote=quote,
                        evidence_status=evidence_status,
                    )
                )

        if source is None and not output:
            raise LookupError("Research source was not found.")

        return SourceExplorerFindingsResponse(
            task_id=str(task_id),
            source_id=source_id,
            total=len(output),
            findings=output,
        )

    def get_source_content(
        self,
        task_id: uuid.UUID,
        source_id: str,
    ) -> SourceExplorerContentResponse:
        sources = self._get_sources(task_id)
        source = sources.get(source_id)

        if source is None:
            raise LookupError("Research source was not found.")

        extracted_content = self._string(
            source.get("extracted_content")
        )

        return SourceExplorerContentResponse(
            task_id=str(task_id),
            source_id=source_id,
            title=(
                self._string(source.get("title"))
                or self._string(source.get("name"))
            ),
            url=self._string(source.get("url")),
            summary=self._get_source_summary(source),
            extracted_content=extracted_content,
            content_available=bool(extracted_content),
        )
