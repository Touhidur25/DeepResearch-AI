
import uuid

from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.services.citation_explorer_service import (
    CitationExplorerService,
)


def main():
    user_id = uuid.uuid4()
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Create temporary database records
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=f"citation-e2e-{user_id}@example.test",
            full_name="Citation Explorer Integration Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(user)
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary Citation Explorer Project",
            description="Temporary database integration verification.",
            status="active",
        )

        db.add(project)
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic="Artificial intelligence in healthcare",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        db.add(task)
        db.flush()

        source_id = "citation-e2e-source-1"

        valid_quote = (
            "Artificial intelligence in healthcare can support "
            "medical image analysis by identifying patterns in scans."
        )

        source_content = (
            "Artificial intelligence in healthcare can support "
            "medical image analysis by identifying patterns in "
            "scans. Machine learning models can assist clinicians "
            "with detecting abnormalities and classifying images. "
            "Clinical decisions still require expert review."
        )

        research_payload = {
            "sources": [
                {
                    "source_id": source_id,
                    "title": "Original Source Title",
                    "url": "https://example.test/original",
                }
            ],
            "processed_sources": [
                {
                    "source_id": source_id,
                    "title": "Processed Source Title",
                }
            ],
            "source_summaries": [
                {
                    "source_id": source_id,
                    "title": "AI in Healthcare - Test Source",
                    "url": "https://example.test/ai-healthcare",
                    "author": "Integration Test Author",
                    "publisher": "Test Academic Publisher",
                    "published_at": "2026-01-15",
                    "retrieved_at": "2026-12-10",
                    "source_category": "academic",
                    "credibility_score": 0.95,
                    "extracted_content": source_content,
                    "evidence_quotes": [valid_quote],
                }
            ],
            "assessed_sources": [
                {
                    "source_id": source_id,
                    "category": "academic",
                    "publisher_type": "academic_publisher",
                    "relevance_score": 0.92,
                    "authority_score": 0.94,
                    "content_quality_score": 0.91,
                    "evidence_quality_score": 0.96,
                    "assessment_reasons": [
                        "Academic publisher",
                        "Relevant research content",
                    ],
                    "limitations": [
                        "Temporary integration test source",
                    ],
                }
            ],
            "verified_findings": [
                {
                    "finding": (
                        "AI supports medical image analysis."
                    ),
                    "explanation": (
                        "AI can identify patterns in medical scans."
                    ),
                    "supporting_source_ids": [source_id],
                    "evidence": [
                        {
                            "source_id": source_id,
                            "quote": valid_quote,
                        }
                    ],
                    "confidence": "high",
                },
                {
                    "finding": (
                        "Machine learning assists image classification."
                    ),
                    "explanation": (
                        "Models can assist clinicians with "
                        "image classification."
                    ),
                    "supporting_source_ids": [source_id],
                    "evidence": [
                        {
                            "source_id": source_id,
                            "quote": valid_quote,
                        }
                    ],
                    "confidence": "high",
                },
                {
                    "finding": (
                        "This quote should fail validation."
                    ),
                    "explanation": "Intentional invalid evidence.",
                    "supporting_source_ids": [source_id],
                    "evidence": [
                        {
                            "source_id": source_id,
                            "quote": (
                                "This statement does not exist "
                                "in the original source content."
                            ),
                        }
                    ],
                    "confidence": "low",
                },
                {
                    "finding": (
                        "This source should be reported missing."
                    ),
                    "explanation": "Intentional missing source.",
                    "supporting_source_ids": [
                        "citation-e2e-missing-source"
                    ],
                    "evidence": [
                        {
                            "source_id": (
                                "citation-e2e-missing-source"
                            ),
                            "quote": (
                                "Evidence from an unavailable source."
                            ),
                        }
                    ],
                    "confidence": "low",
                },
            ],
        }

        research_result = ResearchResult(
            task_id=task_id,
            result=research_payload,
        )

        db.add(research_result)
        db.commit()

        print("PASS: Temporary user created")
        print("PASS: Temporary project created")
        print("PASS: Temporary completed task created")
        print("PASS: ResearchResult persisted in PostgreSQL")

        # --------------------------------------------------
        # 2. Initialize the actual citation explorer service
        # --------------------------------------------------

        service = CitationExplorerService(db)

        # --------------------------------------------------
        # 3. Verify citation generation and duplicate merging
        # --------------------------------------------------

        response = service.list_citations(task_id)

        assert response.task_id == str(task_id)
        assert response.total == 3

        valid_citation = next(
            item
            for item in response.citations
            if item.source_id == source_id
            and item.quote == valid_quote
        )

        assert valid_citation.validation_status == "verified"
        assert valid_citation.claims_count == 2

        print("PASS: Citations generated from PostgreSQL result")
        print("PASS: Duplicate citation merged across two claims")
        print("PASS: Exact evidence validated against source content")

        # --------------------------------------------------
        # 4. Verify source metadata and assessment scores
        # --------------------------------------------------

        assert (
            valid_citation.title
            == "AI in Healthcare - Test Source"
        )

        assert (
            valid_citation.url
            == "https://example.test/ai-healthcare"
        )

        assert valid_citation.author == "Integration Test Author"
        assert valid_citation.publisher == "Test Academic Publisher"
        assert valid_citation.credibility_score == 0.95
        assert valid_citation.relevance_score == 0.92
        assert valid_citation.authority_score == 0.94
        assert valid_citation.content_quality_score == 0.91
        assert valid_citation.evidence_quality_score == 0.96

        print("PASS: Source metadata resolved correctly")
        print("PASS: Assessment scores resolved correctly")

        # --------------------------------------------------
        # 5. Verify invalid quote detection
        # --------------------------------------------------

        invalid_citation = next(
            item
            for item in response.citations
            if item.source_id == source_id
            and item.quote != valid_quote
        )

        assert (
            invalid_citation.validation_status
            == "quote_not_found"
        )

        print("PASS: Invalid evidence quote detected")

        # --------------------------------------------------
        # 6. Verify missing source detection
        # --------------------------------------------------

        missing_citation = next(
            item
            for item in response.citations
            if item.source_id == "citation-e2e-missing-source"
        )

        assert (
            missing_citation.validation_status
            == "source_missing"
        )

        print("PASS: Missing source detected")

        # --------------------------------------------------
        # 7. Verify citation detail and linked claims
        # --------------------------------------------------

        detail = service.get_citation(
            task_id,
            valid_citation.citation_id,
        )

        assert detail.citation_id == valid_citation.citation_id
        assert detail.source_id == source_id
        assert detail.extracted_content_available is True
        assert len(detail.claims) == 2

        assert all(
            claim.evidence_status == "verified"
            for claim in detail.claims
        )

        assert len(detail.assessment_reasons) == 2
        assert len(detail.source_limitations) == 1

        print("PASS: Citation detail returned")
        print("PASS: Both claims linked to the same citation")
        print("PASS: Source assessment details returned")

        # --------------------------------------------------
        # 8. Verify exact evidence endpoint service
        # --------------------------------------------------

        evidence = service.get_evidence(
            task_id,
            valid_citation.citation_id,
        )

        assert evidence.is_valid is True
        assert evidence.validation_status == "verified"
        assert evidence.quote == valid_quote
        assert evidence.extracted_content_available is True

        invalid_evidence = service.get_evidence(
            task_id,
            invalid_citation.citation_id,
        )

        assert invalid_evidence.is_valid is False
        assert (
            invalid_evidence.validation_status
            == "quote_not_found"
        )

        print("PASS: Valid evidence detail verified")
        print("PASS: Invalid evidence detail rejected")

        # --------------------------------------------------
        # 9. Verify claim explorer
        # --------------------------------------------------

        claims_response = service.list_claims(task_id)

        assert claims_response.total == 4

        statuses = [
            claim.evidence_status
            for claim in claims_response.claims
        ]

        assert statuses.count("verified") == 2
        assert statuses.count("quote_not_found") == 1
        assert statuses.count("source_missing") == 1

        print("PASS: All claim evidence statuses verified")

        print(
            "\nALL CITATION EXPLORER DATABASE "
            "INTEGRATION CHECKS PASSED"
        )

    finally:
        # --------------------------------------------------
        # 10. Clean up only temporary test records
        # --------------------------------------------------

        db.rollback()

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchResult).where(
                    ResearchResult.task_id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id == project_id
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id == user_id
                )
            )

            cleanup_db.commit()

            print("PASS: Temporary test data cleaned up")

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()
            db.close()


if __name__ == "__main__":
    main()
