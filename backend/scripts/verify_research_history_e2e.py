
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.services.research_history_service import ResearchHistoryService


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
    ]

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    email = f"research-history-e2e-{user_id}@example.test"
    other_email = (
        f"research-history-e2e-{other_user_id}@example.test"
    )

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Create temporary users
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=email,
            full_name="Research History E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=other_email,
            full_name="Other Research History E2E User",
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
            title="AI Research History Project",
            description="Primary history integration project.",
            status="active",
        )

        second_project = ResearchProject(
            id=second_project_id,
            user_id=user_id,
            title="Machine Learning History Project",
            description="Secondary history integration project.",
            status="active",
        )

        other_project = ResearchProject(
            id=other_project_id,
            user_id=other_user_id,
            title="Private Other User Project",
            description="Must not appear in another user's history.",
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
        # 3. Create tasks across projects and users
        # --------------------------------------------------

        task_one = ResearchTask(
            id=task_ids[0],
            project_id=project_id,
            topic="AI Research History First Task",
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
            topic="AI Research History Second Task",
            depth="intermediate",
            mode="quick",
            output_language="english",
            max_sources=10,
            status="failed",
            progress=45,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1),
        )

        task_three = ResearchTask(
            id=task_ids[2],
            project_id=second_project_id,
            topic="Machine Learning Research History Third Task",
            depth="beginner",
            mode="deep",
            output_language="bangla",
            max_sources=15,
            status="completed",
            progress=100,
            created_at=now - timedelta(days=1),
            updated_at=now,
        )

        other_task = ResearchTask(
            id=task_ids[3],
            project_id=other_project_id,
            topic="Private Other User Research Task",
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
            other_task,
        ])

        db.flush()

        print("PASS: Four temporary research tasks created")

        # --------------------------------------------------
        # 4. Create one persisted research result
        # --------------------------------------------------

        research_result = ResearchResult(
            task_id=task_ids[0],
            result={
                "summary": "Temporary research history summary.",
                "findings": [
                    {
                        "claim": "AI can support research workflows.",
                        "confidence": 0.95,
                    }
                ],
            },
        )

        db.add(research_result)
        db.commit()

        print("PASS: Research result persisted in PostgreSQL")

        # --------------------------------------------------
        # 5. Initialize actual history service
        # --------------------------------------------------

        history_service = ResearchHistoryService(db)

        # --------------------------------------------------
        # 6. Verify user-wide history across projects
        # --------------------------------------------------

        history = history_service.list_history(
            user_id=user_id,
            sort_order="asc",
            limit=20,
        )

        assert history.total == 3, (
            f"Expected 3 tasks for user, got {history.total}"
        )

        assert len(history.items) == 3

        assert {
            item.project_id
            for item in history.items
        } == {
            project_id,
            second_project_id,
        }

        assert all(
            item.id != task_ids[3]
            for item in history.items
        )

        assert all(
            item.project_title != "Private Other User Project"
            for item in history.items
        )

        print("PASS: History includes tasks from all owned projects")
        print("PASS: Other user's project and task are excluded")

        # --------------------------------------------------
        # 7. Verify result availability
        # --------------------------------------------------

        first_item = next(
            item
            for item in history.items
            if item.id == task_ids[0]
        )

        second_item = next(
            item
            for item in history.items
            if item.id == task_ids[1]
        )

        assert first_item.result_available is True
        assert first_item.result_created_at is not None

        assert second_item.result_available is False
        assert second_item.result_created_at is None

        print("PASS: Existing research result detected")
        print("PASS: Missing research result handled correctly")

        # --------------------------------------------------
        # 8. Verify search by task topic
        # --------------------------------------------------

        topic_search = history_service.list_history(
            user_id=user_id,
            query="First Task",
        )

        assert topic_search.total == 1
        assert topic_search.items[0].id == task_ids[0]

        print("PASS: Topic search works")

        # --------------------------------------------------
        # 9. Verify search by project title
        # --------------------------------------------------

        project_search = history_service.list_history(
            user_id=user_id,
            query="Machine Learning History Project",
        )

        assert project_search.total == 1
        assert project_search.items[0].id == task_ids[2]

        print("PASS: Project title search works")

        # --------------------------------------------------
        # 10. Verify status, mode and depth filters
        # --------------------------------------------------

        completed_history = history_service.list_history(
            user_id=user_id,
            status="completed",
        )

        assert completed_history.total == 2

        quick_history = history_service.list_history(
            user_id=user_id,
            mode="quick",
        )

        assert quick_history.total == 1
        assert quick_history.items[0].id == task_ids[1]

        advanced_history = history_service.list_history(
            user_id=user_id,
            depth="advanced",
        )

        assert advanced_history.total == 1
        assert advanced_history.items[0].id == task_ids[0]

        print("PASS: Status filter works")
        print("PASS: Research mode filter works")
        print("PASS: Research depth filter works")

        # --------------------------------------------------
        # 11. Verify date range filter
        # --------------------------------------------------

        date_history = history_service.list_history(
            user_id=user_id,
            date_from=now - timedelta(days=2, hours=12),
            date_to=now - timedelta(hours=12),
        )

        assert date_history.total == 2

        print("PASS: Date range filter works")

        # --------------------------------------------------
        # 12. Verify ascending and descending sorting
        # --------------------------------------------------

        ascending = history_service.list_history(
            user_id=user_id,
            sort_order="asc",
        )

        descending = history_service.list_history(
            user_id=user_id,
            sort_order="desc",
        )

        ascending_ids = [
            item.id
            for item in ascending.items
        ]

        descending_ids = [
            item.id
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
        # 13. Verify pagination
        # --------------------------------------------------

        first_page = history_service.list_history(
            user_id=user_id,
            sort_order="asc",
            offset=0,
            limit=2,
        )

        second_page = history_service.list_history(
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

        assert first_page.items[0].id != (
            second_page.items[0].id
        )

        print("PASS: Pagination works")
        print("PASS: has_more is calculated correctly")

        # --------------------------------------------------
        # 14. Verify complete task detail
        # --------------------------------------------------

        detail = history_service.get_history_detail(
            task_id=task_ids[0],
            user_id=user_id,
        )

        assert detail.id == task_ids[0]
        assert detail.project_id == project_id
        assert detail.project_title == project.title

        assert detail.additional_instructions == (
            "First task instructions."
        )

        assert detail.result_available is True

        assert detail.result == {
            "summary": "Temporary research history summary.",
            "findings": [
                {
                    "claim": "AI can support research workflows.",
                    "confidence": 0.95,
                }
            ],
        }

        assert detail.result_created_at is not None
        assert detail.result_updated_at is not None

        print("PASS: Task detail and complete result retrieved")

        # --------------------------------------------------
        # 15. Verify another user's task cannot be accessed
        # --------------------------------------------------

        try:
            history_service.get_history_detail(
                task_id=task_ids[3],
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's task was accessible!"
            )

        print("PASS: Cross-user task access rejected")

        # --------------------------------------------------
        # 16. Verify nonexistent task
        # --------------------------------------------------

        try:
            history_service.get_history_detail(
                task_id=uuid.uuid4(),
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Nonexistent task unexpectedly returned."
            )

        print("PASS: Nonexistent task returns not found")

        # --------------------------------------------------
        # 17. Verify invalid date range
        # --------------------------------------------------

        try:
            history_service.list_history(
                user_id=user_id,
                date_from=now,
                date_to=now - timedelta(days=1),
            )

        except ValueError:
            pass

        else:
            raise AssertionError(
                "Invalid date range was accepted."
            )

        print("PASS: Invalid date range rejected")

        print(
            "\nALL RESEARCH HISTORY DATABASE "
            "INTEGRATION CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # --------------------------------------------------
        # 18. Cleanup only temporary integration records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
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
                    ResearchProject.id.in_(
                        [
                            project_id,
                            second_project_id,
                            other_project_id,
                        ]
                    )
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
                "PASS: Temporary research history data cleaned up"
            )

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
