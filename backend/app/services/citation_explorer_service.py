
import hashlib
import re
import uuid
from typing import Any

from app.repositories.citation_explorer_repository import (
    CitationExplorerRepository,
)
from app.schemas.citation_explorer import (
    CitationClaimReference,
    CitationExplorerClaimsResponse,
    CitationExplorerDetail,
    CitationExplorerEvidenceResponse,
    CitationExplorerItem,
    CitationExplorerListResponse,
)


class CitationExplorerService:
    """
    Builds citation details from persisted research results.

    Citation records are derived from verified finding evidence.
    No duplicate citation or source tables are created.
    """

    def __init__(self, db):
        self.repository = CitationExplorerRepository(db)

    @staticmethod
    def _as_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value

        if hasattr(value, "model_dump"):
            try:
                return value.model_dump(mode="json")
            except Exception:
                return {}

        return {}

    @staticmethod
    def _as_list(value: Any) -> list[Any]:
        return value if isinstance(value, list) else []

    @staticmethod
    def _string(value: Any) -> str | None:
        if value is None:
            return None

        if isinstance(value, str):
            value = value.strip()
            return value or None

        return str(value)

    @staticmethod
    def _normalize_text(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().casefold()

    @classmethod
    def _make_citation_id(
        cls,
        source_id: str,
        quote: str,
    ) -> str:
        normalized_quote = cls._normalize_text(quote)

        raw_value = f"{source_id}\x00{normalized_quote}"

        return hashlib.sha256(
            raw_value.encode("utf-8")
        ).hexdigest()[:32]

    @classmethod
    def _quote_exists(
        cls,
        extracted_content: str,
        quote: str,
    ) -> bool:
        normalized_content = cls._normalize_text(
            extracted_content
        )
        normalized_quote = cls._normalize_text(quote)

        if not normalized_content or not normalized_quote:
            return False

        return normalized_quote in normalized_content

    @classmethod
    def _get_collection(
        cls,
        result: dict[str, Any],
        key: str,
    ) -> list[dict[str, Any]]:
        records = []

        for item in cls._as_list(result.get(key)):
            record = cls._as_dict(item)

            if record:
                records.append(record)

        return records

    @classmethod
    def _build_source_catalog(
        cls,
        result: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        """
        Build a source catalog with explicit metadata priority.

        source_summaries:
            Primary source for extracted content, title, URL,
            credibility and source-level evidence metadata.

        processed_sources and sources:
            Fill metadata that is missing from source summaries.

        assessed_sources:
            Adds assessment scores and assessment explanations.
        """

        catalog: dict[str, dict[str, Any]] = {}

        # Lower-priority source collections are processed first.
        # Higher-priority source summaries overwrite them.
        source_collection_keys = (
            "sources",
            "processed_sources",
            "source_summaries",
        )

        for collection_key in source_collection_keys:
            for source in cls._get_collection(
                result,
                collection_key,
            ):
                source_id = cls._string(
                    source.get("source_id")
                )

                if not source_id:
                    continue

                existing = catalog.setdefault(
                    source_id,
                    {"source_id": source_id},
                )

                for key, value in source.items():
                    if value is not None:
                        existing[key] = value

        # Assessment data is merged separately so it does not
        # accidentally replace source content or extracted text.
        assessment_fields = (
            "publisher_type",
            "relevance_score",
            "authority_score",
            "content_quality_score",
            "evidence_quality_score",
            "assessment_reasons",
            "limitations",
        )

        for assessment in cls._get_collection(
            result,
            "assessed_sources",
        ):
            source_id = cls._string(
                assessment.get("source_id")
            )

            if not source_id:
                continue

            existing = catalog.setdefault(
                source_id,
                {"source_id": source_id},
            )

            for field in assessment_fields:
                value = assessment.get(field)

                if value is not None:
                    existing[field] = value

            # SourceAssessment.category is mapped to
            # source_category without replacing an existing value.
            category = assessment.get("category")

            if category and not existing.get("source_category"):
                existing["source_category"] = category

        return catalog

    @classmethod
    def _build_findings(
        cls,
        result: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Use verified findings as the primary claim collection.

        Only use the general findings collection for older result
        payloads that do not contain the verified_findings key.
        An explicitly empty verified_findings list stays empty.
        """

        if "verified_findings" in result:
            raw_findings = cls._as_list(
                result.get("verified_findings")
            )
        else:
            raw_findings = cls._as_list(
                result.get("findings")
            )

        unique: dict[str, dict[str, Any]] = {}

        for item in raw_findings:
            finding = cls._as_dict(item)

            claim = cls._string(
                finding.get("finding")
            )

            if not claim:
                continue

            key = cls._normalize_text(claim)

            if key not in unique:
                unique[key] = finding

        return list(unique.values())

    @classmethod
    def _get_evidence_status(
        cls,
        source: dict[str, Any] | None,
        quote: str | None,
    ) -> str:
        if source is None:
            return "source_missing"

        if not quote:
            return "quote_missing"

        extracted_content = cls._string(
            source.get("extracted_content")
        )

        # The existing response schema has no separate
        # content_unavailable status. Keep the existing
        # quote_not_found status for backward compatibility.
        if not extracted_content:
            return "quote_not_found"

        if cls._quote_exists(extracted_content, quote):
            return "verified"

        return "quote_not_found"

    @classmethod
    def _build_claim_reference(
        cls,
        finding_index: int,
        finding: dict[str, Any],
        quote: str,
        evidence_status: str,
    ) -> CitationClaimReference:
        return CitationClaimReference(
            finding_index=finding_index,
            finding=cls._string(
                finding.get("finding")
            ) or "",
            explanation=cls._string(
                finding.get("explanation")
            ) or "",
            confidence=cls._string(
                finding.get("confidence")
            ),
            verification_status=cls._string(
                finding.get("verification_status")
            ),
            verification_explanation=cls._string(
                finding.get("verification_explanation")
            ),
            supporting_source_ids=[
                str(item)
                for item in cls._as_list(
                    finding.get("supporting_source_ids")
                )
                if item is not None
            ],
            verified_source_ids=[
                str(item)
                for item in cls._as_list(
                    finding.get("verified_source_ids")
                )
                if item is not None
            ],
            unsupported_source_ids=[
                str(item)
                for item in cls._as_list(
                    finding.get("unsupported_source_ids")
                )
                if item is not None
            ],
            quote=quote,
            evidence_status=evidence_status,
        )

    @classmethod
    def _iter_finding_evidence(
        cls,
        finding: dict[str, Any],
    ):
        for evidence_item in cls._as_list(
            finding.get("evidence")
        ):
            evidence = cls._as_dict(evidence_item)

            source_id = cls._string(
                evidence.get("source_id")
            )
            quote = cls._string(
                evidence.get("quote")
            )

            if source_id and quote:
                yield source_id, quote

    @classmethod
    def _build_citations(
        cls,
        result: dict[str, Any],
    ) -> list[dict[str, Any]]:
        sources = cls._build_source_catalog(result)
        findings = cls._build_findings(result)

        citations: dict[str, dict[str, Any]] = {}

        for finding_index, finding in enumerate(findings):
            for source_id, quote in cls._iter_finding_evidence(
                finding
            ):
                source = sources.get(source_id)

                citation_id = cls._make_citation_id(
                    source_id,
                    quote,
                )

                validation_status = cls._get_evidence_status(
                    source,
                    quote,
                )

                claim_reference = cls._build_claim_reference(
                    finding_index=finding_index,
                    finding=finding,
                    quote=quote,
                    evidence_status=validation_status,
                )

                existing = citations.get(citation_id)

                if existing is None:
                    existing = {
                        "citation_id": citation_id,
                        "source_id": source_id,
                        "quote": quote,
                        "validation_status": validation_status,
                        "claims": [],
                    }

                    citations[citation_id] = existing

                if source:
                    existing.update(
                        {
                            "title": cls._string(
                                source.get("title")
                            ),
                            "url": cls._string(
                                source.get("url")
                            ),
                            "author": cls._string(
                                source.get("author")
                            ),
                            "publisher": cls._string(
                                source.get("publisher")
                            ),
                            "published_at": cls._string(
                                source.get("published_at")
                            ),
                            "retrieved_at": cls._string(
                                source.get("retrieved_at")
                            ),
                            "source_category": cls._string(
                                source.get("source_category")
                                or source.get("category")
                            ),
                            "publisher_type": cls._string(
                                source.get("publisher_type")
                            ),
                            "credibility_score": source.get(
                                "credibility_score"
                            ),
                            "relevance_score": source.get(
                                "relevance_score"
                            ),
                            "authority_score": source.get(
                                "authority_score"
                            ),
                            "content_quality_score": source.get(
                                "content_quality_score"
                            ),
                            "evidence_quality_score": source.get(
                                "evidence_quality_score"
                            ),
                            "assessment_reasons": cls._as_list(
                                source.get("assessment_reasons")
                            ),
                            "source_limitations": cls._as_list(
                                source.get("limitations")
                            ),
                            "extracted_content_available": bool(
                                cls._string(
                                    source.get("extracted_content")
                                )
                            ),
                        }
                    )

                # Avoid duplicate claim references for the same
                # finding and exact quote.
                if not any(
                    claim.finding_index == finding_index
                    and claim.quote == quote
                    for claim in existing["claims"]
                ):
                    existing["claims"].append(
                        claim_reference
                    )

        output: list[dict[str, Any]] = []

        for citation in citations.values():
            citation["claims_count"] = len(
                citation["claims"]
            )

            citation.pop("claims", None)
            citation.pop("assessment_reasons", None)
            citation.pop("source_limitations", None)
            citation.pop("extracted_content_available", None)

            output.append(citation)

        output.sort(
            key=lambda item: (
                item.get("title") or "",
                item["source_id"],
                item["citation_id"],
            )
        )

        return output

    def _get_result_payload(
        self,
        task_id: uuid.UUID,
    ) -> dict[str, Any]:
        research_result = self.repository.get_result_by_task(
            task_id
        )

        if research_result is None:
            raise LookupError(
                "Research result was not found."
            )

        payload = research_result.result

        if not isinstance(payload, dict):
            raise ValueError(
                "Stored research result has an invalid format."
            )

        return payload

    def list_citations(
        self,
        task_id: uuid.UUID,
    ) -> CitationExplorerListResponse:
        payload = self._get_result_payload(task_id)
        citations = self._build_citations(payload)

        return CitationExplorerListResponse(
            task_id=str(task_id),
            total=len(citations),
            citations=[
                CitationExplorerItem.model_validate(item)
                for item in citations
            ],
        )

    def get_citation(
        self,
        task_id: uuid.UUID,
        citation_id: str,
    ) -> CitationExplorerDetail:
        payload = self._get_result_payload(task_id)

        sources = self._build_source_catalog(payload)
        findings = self._build_findings(payload)
        citations = self._build_citations(payload)

        citation = next(
            (
                item
                for item in citations
                if item["citation_id"] == citation_id
            ),
            None,
        )

        if citation is None:
            raise LookupError(
                "Citation was not found."
            )

        source = sources.get(citation["source_id"])

        claims: list[CitationClaimReference] = []

        for finding_index, finding in enumerate(findings):
            for source_id, quote in self._iter_finding_evidence(
                finding
            ):
                if source_id != citation["source_id"]:
                    continue

                if (
                    self._make_citation_id(
                        source_id,
                        quote,
                    )
                    != citation_id
                ):
                    continue

                status = self._get_evidence_status(
                    source,
                    quote,
                )

                claims.append(
                    self._build_claim_reference(
                        finding_index,
                        finding,
                        quote,
                        status,
                    )
                )

        detail_data = dict(citation)

        detail_data["claims"] = claims
        detail_data["extracted_content_available"] = bool(
            source
            and self._string(
                source.get("extracted_content")
            )
        )

        if source:
            detail_data["assessment_reasons"] = (
                self._as_list(
                    source.get("assessment_reasons")
                )
            )
            detail_data["source_limitations"] = (
                self._as_list(
                    source.get("limitations")
                )
            )

        return CitationExplorerDetail.model_validate(
            detail_data
        )

    def get_evidence(
        self,
        task_id: uuid.UUID,
        citation_id: str,
    ) -> CitationExplorerEvidenceResponse:
        payload = self._get_result_payload(task_id)

        sources = self._build_source_catalog(payload)
        citations = self._build_citations(payload)

        citation = next(
            (
                item
                for item in citations
                if item["citation_id"] == citation_id
            ),
            None,
        )

        if citation is None:
            raise LookupError(
                "Citation was not found."
            )

        source = sources.get(citation["source_id"])

        status = self._get_evidence_status(
            source,
            citation["quote"],
        )

        return CitationExplorerEvidenceResponse(
            task_id=str(task_id),
            citation_id=citation_id,
            source_id=citation["source_id"],
            quote=citation["quote"],
            validation_status=status,
            is_valid=status == "verified",
            extracted_content_available=bool(
                source
                and self._string(
                    source.get("extracted_content")
                )
            ),
            source_title=(
                self._string(source.get("title"))
                if source
                else None
            ),
            source_url=(
                self._string(source.get("url"))
                if source
                else None
            ),
        )

    def list_claims(
        self,
        task_id: uuid.UUID,
    ) -> CitationExplorerClaimsResponse:
        payload = self._get_result_payload(task_id)

        sources = self._build_source_catalog(payload)
        findings = self._build_findings(payload)

        claims: list[CitationClaimReference] = []

        for finding_index, finding in enumerate(findings):
            for source_id, quote in self._iter_finding_evidence(
                finding
            ):
                status = self._get_evidence_status(
                    sources.get(source_id),
                    quote,
                )

                claims.append(
                    self._build_claim_reference(
                        finding_index,
                        finding,
                        quote,
                        status,
                    )
                )

        return CitationExplorerClaimsResponse(
            task_id=str(task_id),
            total=len(claims),
            claims=claims,
        )
