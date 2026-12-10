
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, update

from app.db.session import SessionLocal
from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.services.research_library_service import (
    ResearchLibraryService,
)


def main() -> None:
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()

    project_id = uuid.uuid4()
    second_project_id = uuid.uuid4()
    other_project_id = uuid.uuid4()

    task_ids = [
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
    ]

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    email = f"research-library-e2e-{user_id}@example.test"
    other_email = (
        f"research-library-e2e-{other_user_id}@example.test"
    )

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Create temporary users
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=email,
            full_name="Research Library E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=other_email,
            full_name="Other Research Library E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add_all([user, other_user])
        db.flush()

        print("PASS: Temporary users created")

        # --------------------------------------------------
        # 2. Create projects
        # --------------------------------------------------

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="AI Research Library Project",
            description="Primary library integration project.",
            status="active",
        )

        second_project = ResearchProject(
            id=second_project_id,
            user_id=user_id,
            title="Machine Learning Library Project",
            description="Secondary library integration project.",
            status="active",
        )

        other_project = ResearchProject(
            id=other_project_id,
            user_id=other_user_id,
            title="Private Other User Library Project",
            description="Must remain isolated.",
            status="active",
        )

        db.add_all([
            project,
            second_project,
            other_project,
        ])
        db.flush()

        print("PASS: Three temporary projects created")

        # --------------------------------------------------
        # 3. Create research tasks
        # --------------------------------------------------

        task_one = ResearchTask(
            id=task_ids[0],
            project_id=project_id,
            topic="AI Research Library First Task",
            depth="advanced",
            mode="deep",
            output_language="english",
            max_sources=20,
            additional_instructions="First task instructions.",
            status="completed",
            progress=100,
            created_at=now - timedelta(days=3),
            updated_at=now - timedelta(days=2),
        )

        task_two = ResearchTask(
            id=task_ids[1],
            project_id=project_id,
            topic="AI Research Library Second Task",
            depth="intermediate",
            mode="quick",
            output_language="english",
            max_sources=10,
            additional_instructions="Second task instructions.",
            status="completed",
            progress=100,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1),
        )

        task_three = ResearchTask(
            id=task_ids[2],
            project_id=second_project_id,
            topic="Machine Learning Library Third Task",
            depth="beginner",
            mode="deep",
            output_language="bangla",
            max_sources=15,
            additional_instructions="Third task instructions.",
            status="completed",
            progress=100,
            created_at=now - timedelta(days=1),
            updated_at=now,
        )

        incomplete_task = ResearchTask(
            id=task_ids[3],
            project_id=project_id,
            topic="Incomplete Research Library Task",
            depth="expert",
            mode="deep",
            output_language="english",
            max_sources=30,
            status="running",
            progress=50,
            created_at=now,
            updated_at=now,
        )

        other_task = ResearchTask(
            id=task_ids[4],
            project_id=other_project_id,
            topic="Private Other User Library Task",
            depth="expert",
            mode="deep",
            output_language="english",
            max_sources=30,
            status="completed",
            progress=100,
            created_at=now,
            updated_at=now,
        )

        db.add_all([
            task_one,
            task_two,
            task_three,
            incomplete_task,
            other_task,
        ])

        db.flush()

        print("PASS: Five temporary research tasks created")

        # --------------------------------------------------
        # 4. Create persisted research results
        # --------------------------------------------------

        results = [
            ResearchResult(
                task_id=task_ids[0],
                result={
                    "summary": "First temporary research summary.",
                    "findings": [
                        {
                            "claim": "AI supports research workflows.",
                            "confidence": 0.95,
                        }
                    ],
                },
            ),
            ResearchResult(
                task_id=task_ids[1],
                result={
                    "summary": "Second temporary research summary.",
                    "findings": [
                        {
                            "claim": "Machine learning supports analysis.",
                            "confidence": 0.90,
                        }
                    ],
                },
            ),
            ResearchResult(
                task_id=task_ids[2],
                result={
                    "summary": "Third temporary research summary.",
                    "findings": [
                        {
                            "claim": "Data analysis supports discovery.",
                            "confidence": 0.88,
                        }
                    ],
                },
            ),
            ResearchResult(
                task_id=task_ids[3],
                result={
                    "summary": "Incomplete task result.",
                },
            ),
            ResearchResult(
                task_id=task_ids[4],
                result={
                    "summary": "Private research result.",
                },
            ),
        ]

        db.add_all(results)
        db.commit()

        print("PASS: Research results persisted in PostgreSQL")

        # --------------------------------------------------
        # 5. Initialize actual library service
        # --------------------------------------------------

        library_service = ResearchLibraryService(db)

        # --------------------------------------------------
        # 6. Save completed research
        # --------------------------------------------------

        first_save = library_service.save_research(
            task_id=task_ids[0],
            user_id=user_id,
        )

        second_save = library_service.save_research(
            task_id=task_ids[1],
            user_id=user_id,
        )

        third_save = library_service.save_research(
            task_id=task_ids[2],
            user_id=user_id,
        )

        assert first_save.item.task_id == task_ids[0]
        assert second_save.item.task_id == task_ids[1]
        assert third_save.item.task_id == task_ids[2]

        print("PASS: Three completed research tasks saved")

        # --------------------------------------------------
        # 7. Verify duplicate prevention
        # --------------------------------------------------

        try:
            library_service.save_research(
                task_id=task_ids[0],
                user_id=user_id,
            )

        except ValueError as exc:
            assert "already saved" in str(exc)

        else:
            raise AssertionError(
                "Duplicate research was saved unexpectedly."
            )

        print("PASS: Duplicate save rejected")

        # --------------------------------------------------
        # 8. Verify incomplete task rejection
        # --------------------------------------------------

        try:
            library_service.save_research(
                task_id=task_ids[3],
                user_id=user_id,
            )

        except ValueError as exc:
            assert "completed" in str(exc)

        else:
            raise AssertionError(
                "Incomplete research was saved unexpectedly."
            )

        print("PASS: Incomplete research save rejected")

        # --------------------------------------------------
        # 9. Verify another user's task cannot be saved
        # --------------------------------------------------

        try:
            library_service.save_research(
                task_id=task_ids[4],
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's research was accessible!"
            )

        print("PASS: Cross-user save access rejected")

        # --------------------------------------------------
        # 10. Set deterministic saved timestamps
        # --------------------------------------------------

        saved_dates = {
            task_ids[0]: now - timedelta(days=3),
            task_ids[1]: now - timedelta(days=2),
            task_ids[2]: now - timedelta(days=1),
        }

        for task_id, saved_at in saved_dates.items():
            db.execute(
                update(ResearchLibraryItem)
                .where(
                    ResearchLibraryItem.task_id == task_id,
                    ResearchLibraryItem.user_id == user_id,
                )
                .values(created_at=saved_at)
            )

        db.commit()

        print("PASS: Deterministic library timestamps configured")

        # --------------------------------------------------
        # 11. Verify user-wide library across projects
        # --------------------------------------------------

        library = library_service.list_library(
            user_id=user_id,
            sort_order="asc",
            limit=20,
        )

        assert library.total == 3
        assert len(library.items) == 3

        assert {
            item.project_id
            for item in library.items
        } == {
            project_id,
            second_project_id,
        }

        assert all(
            item.task_id != task_ids[4]
            for item in library.items
        )

        assert all(
            item.project_title != (
                "Private Other User Library Project"
            )
            for item in library.items
        )

        print("PASS: Library includes saved research across owned projects")
        print("PASS: Other user's library records are excluded")

        # --------------------------------------------------
        # 12. Verify topic search
        # --------------------------------------------------

        topic_search = library_service.list_library(
            user_id=user_id,
            query="First Task",
        )

        assert topic_search.total == 1
        assert topic_search.items[0].task_id == task_ids[0]

        print("PASS: Topic search works")

        # --------------------------------------------------
        # 13. Verify project title search
        # --------------------------------------------------

        project_search = library_service.list_library(
            user_id=user_id,
            query="Machine Learning Library Project",
        )

        assert project_search.total == 1
        assert project_search.items[0].task_id == task_ids[2]

        print("PASS: Project title search works")

        # --------------------------------------------------
        # 14. Verify project, mode and depth filters
        # --------------------------------------------------

        first_project_items = library_service.list_library(
            user_id=user_id,
            project_id=project_id,
        )

        assert first_project_items.total == 2

        second_project_items = library_service.list_library(
            user_id=user_id,
            project_id=second_project_id,
        )

        assert second_project_items.total == 1

        quick_items = library_service.list_library(
            user_id=user_id,
            mode="quick",
        )

        assert quick_items.total == 1
        assert quick_items.items[0].task_id == task_ids[1]

        advanced_items = library_service.list_library(
            user_id=user_id,
            depth="advanced",
        )

        assert advanced_items.total == 1
        assert advanced_items.items[0].task_id == task_ids[0]

        print("PASS: Project filter works")
        print("PASS: Research mode filter works")
        print("PASS: Research depth filter works")

        # --------------------------------------------------
        # 15. Verify date range filter
        # --------------------------------------------------

        date_items = library_service.list_library(
            user_id=user_id,
            date_from=now - timedelta(days=2, hours=12),
            date_to=now - timedelta(hours=12),
        )

        assert date_items.total == 2

        print("PASS: Saved date range filter works")

        # --------------------------------------------------
        # 16. Verify ascending and descending sorting
        # --------------------------------------------------

        ascending = library_service.list_library(
            user_id=user_id,
            sort_order="asc",
        )

        descending = library_service.list_library(
            user_id=user_id,
            sort_order="desc",
        )

        ascending_ids = [
            item.task_id
            for item in ascending.items
        ]

        descending_ids = [
            item.task_id
            for item in descending.items
        ]

        assert ascending_ids == [
            task_ids[0],
            task_ids[1],
            task_ids[2],
        ]

        assert descending_ids == [
            task_ids[2],
            task_ids[1],
            task_ids[0],
        ]

        print("PASS: Ascending sort works")
        print("PASS: Descending sort works")

        # --------------------------------------------------
        # 17. Verify pagination
        # --------------------------------------------------

        first_page = library_service.list_library(
            user_id=user_id,
            sort_order="asc",
            offset=0,
            limit=2,
        )

        second_page = library_service.list_library(
            user_id=user_id,
            sort_order="asc",
            offset=2,
            limit=2,
        )

        assert first_page.total == 3
        assert len(first_page.items) == 2
        assert first_page.has_more is True

        assert second_page.total == 3
        assert len(second_page.items) == 1
        assert second_page.has_more is False

        assert first_page.items[0].task_id != (
            second_page.items[0].task_id
        )

        print("PASS: Pagination works")
        print("PASS: has_more is calculated correctly")

        # --------------------------------------------------
        # 18. Verify complete library detail
        # --------------------------------------------------

        detail = library_service.get_library_detail(
            task_id=task_ids[0],
            user_id=user_id,
        )

        assert detail.task_id == task_ids[0]
        assert detail.project_id == project_id
        assert detail.project_title == project.title

        assert detail.additional_instructions == (
            "First task instructions."
        )

        assert detail.result == {
            "summary": "First temporary research summary.",
            "findings": [
                {
                    "claim": "AI supports research workflows.",
                    "confidence": 0.95,
                }
            ],
        }

        assert detail.result_created_at is not None
        assert detail.result_updated_at is not None

        print("PASS: Complete saved research detail retrieved")

        # --------------------------------------------------
        # 19. Verify another user's item cannot be accessed
        # --------------------------------------------------

        try:
            library_service.get_library_detail(
                task_id=task_ids[4],
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's library item was accessible!"
            )

        print("PASS: Cross-user detail access rejected")

        # --------------------------------------------------
        # 20. Verify invalid date range
        # --------------------------------------------------

        try:
            library_service.list_library(
                user_id=user_id,
                date_from=now,
                date_to=now - timedelta(days=1),
            )

        except ValueError as exc:
            assert "date_from" in str(exc)

        else:
            raise AssertionError(
                "Invalid date range was accepted."
            )

        print("PASS: Invalid date range rejected")

        # --------------------------------------------------
        # 21. Verify library deletion preserves research
        # --------------------------------------------------

        delete_response = library_service.remove_research(
            task_id=task_ids[0],
            user_id=user_id,
        )

        assert delete_response.task_id == task_ids[0]

        db.expire_all()

        deleted_item = db.query(
            ResearchLibraryItem
        ).filter(
            ResearchLibraryItem.task_id == task_ids[0],
            ResearchLibraryItem.user_id == user_id,
        ).first()

        assert deleted_item is None

        original_task = db.get(
            ResearchTask,
            task_ids[0],
        )

        original_result = db.query(
            ResearchResult
        ).filter(
            ResearchResult.task_id == task_ids[0]
        ).first()

        assert original_task is not None
        assert original_result is not None

        assert original_result.result["summary"] == (
            "First temporary research summary."
        )

        print("PASS: Library item deleted successfully")
        print("PASS: Original research task remains intact")
        print("PASS: Original research result remains intact")

        # --------------------------------------------------
        # 22. Verify removed item is no longer listed
        # --------------------------------------------------

        remaining_library = library_service.list_library(
            user_id=user_id,
        )

        assert remaining_library.total == 2

        assert all(
            item.task_id != task_ids[0]
            for item in remaining_library.items
        )

        print("PASS: Removed research no longer appears in library")

        # --------------------------------------------------
        # 23. Verify missing item deletion
        # --------------------------------------------------

        try:
            library_service.remove_research(
                task_id=task_ids[0],
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Deleting an already removed item succeeded."
            )

        print("PASS: Missing library item deletion rejected")

        print(
            "\nALL RESEARCH LIBRARY DATABASE "
            "INTEGRATION CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # --------------------------------------------------
        # 24. Cleanup temporary integration records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchLibraryItem).where(
                    ResearchLibraryItem.task_id.in_(task_ids)
                )
            )

            cleanup_db.execute(
                delete(ResearchResult).where(
                    ResearchResult.task_id.in_(task_ids)
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id.in_(task_ids)
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id.in_([
                        project_id,
                        second_project_id,
                        other_project_id,
                    ])
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id.in_([
                        user_id,
                        other_user_id,
                    ])
                )
            )

            cleanup_db.commit()

            print(
                "PASS: Temporary research library data cleaned up"
            )

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
