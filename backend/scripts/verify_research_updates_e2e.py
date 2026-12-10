
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.research_update_item import ResearchUpdateItem
from app.models.research_update_monitor import ResearchUpdateMonitor
from app.models.user import User
from app.services.research_updates_service import ResearchUpdatesService


def main() -> None:
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()

    project_id = uuid.uuid4()
    other_project_id = uuid.uuid4()

    task_ids = [uuid.uuid4(), uuid.uuid4()]
    library_item_ids = [uuid.uuid4(), uuid.uuid4()]

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Create temporary users
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=f"research-updates-e2e-{user_id}@example.test",
            full_name="Research Updates E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=f"research-updates-e2e-{other_user_id}@example.test",
            full_name="Other Research Updates E2E User",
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
            title="Research Updates E2E Project",
            description="Primary integration project.",
            status="active",
        )

        other_project = ResearchProject(
            id=other_project_id,
            user_id=other_user_id,
            title="Private Research Updates Project",
            description="Must remain isolated.",
            status="active",
        )

        db.add_all([project, other_project])
        db.flush()

        print("PASS: Temporary projects created")

        # --------------------------------------------------
        # 3. Create completed research tasks
        # --------------------------------------------------

        task_one = ResearchTask(
            id=task_ids[0],
            project_id=project_id,
            topic="Research Updates Artificial Intelligence",
            depth="advanced",
            mode="deep",
            output_language="english",
            max_sources=20,
            additional_instructions="First monitoring task.",
            status="completed",
            progress=100,
            created_at=now,
            updated_at=now,
        )

        task_two = ResearchTask(
            id=task_ids[1],
            project_id=project_id,
            topic="Research Updates Machine Learning",
            depth="intermediate",
            mode="quick",
            output_language="english",
            max_sources=10,
            additional_instructions="Second monitoring task.",
            status="completed",
            progress=100,
            created_at=now,
            updated_at=now,
        )

        db.add_all([task_one, task_two])
        db.flush()

        print("PASS: Research tasks created")

        # --------------------------------------------------
        # 4. Create saved research library items
        # --------------------------------------------------

        library_items = [
            ResearchLibraryItem(
                id=library_item_ids[0],
                user_id=user_id,
                task_id=task_ids[0],
            ),
            ResearchLibraryItem(
                id=library_item_ids[1],
                user_id=user_id,
                task_id=task_ids[1],
            ),
        ]

        db.add_all(library_items)
        db.commit()

        print("PASS: Saved research library items persisted")

        # --------------------------------------------------
        # 5. Initialize actual service
        # --------------------------------------------------

        service = ResearchUpdatesService(db)

        # --------------------------------------------------
        # 6. Create monitors
        # --------------------------------------------------

        first_monitor = service.create_monitor(
            library_item_id=library_item_ids[0],
            user_id=user_id,
            interval_hours=24,
        )

        second_monitor = service.create_monitor(
            library_item_id=library_item_ids[1],
            user_id=user_id,
            interval_hours=12,
        )

        assert first_monitor.library_item_id == library_item_ids[0]
        assert second_monitor.library_item_id == library_item_ids[1]

        print("PASS: Two research update monitors created")

        # --------------------------------------------------
        # 7. Verify initial monitor state
        # --------------------------------------------------

        assert first_monitor.is_active is True
        assert first_monitor.interval_hours == 24
        assert first_monitor.last_checked_at is None
        assert first_monitor.next_check_at is not None

        assert second_monitor.is_active is True
        assert second_monitor.interval_hours == 12

        print("PASS: Initial monitor states are correct")

        # --------------------------------------------------
        # 8. Verify duplicate monitor prevention
        # --------------------------------------------------

        try:
            service.create_monitor(
                library_item_id=library_item_ids[0],
                user_id=user_id,
                interval_hours=24,
            )

        except ValueError as exc:
            assert "already exists" in str(exc)

        else:
            raise AssertionError(
                "Duplicate monitor was created unexpectedly."
            )

        print("PASS: Duplicate monitor creation rejected")

        # --------------------------------------------------
        # 9. Verify library ownership
        # --------------------------------------------------

        try:
            service.create_monitor(
                library_item_id=library_item_ids[0],
                user_id=other_user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's saved research was accessible."
            )

        print("PASS: Cross-user monitor creation rejected")

        # --------------------------------------------------
        # 10. Verify monitor listing
        # --------------------------------------------------

        monitor_list = service.list_monitors(
            user_id=user_id,
            sort_order="asc",
            offset=0,
            limit=20,
        )

        assert monitor_list.total == 2
        assert len(monitor_list.items) == 2

        assert {
            item.library_item_id
            for item in monitor_list.items
        } == set(library_item_ids)

        print("PASS: User monitor listing works")

        # --------------------------------------------------
        # 11. Verify pagination
        # --------------------------------------------------

        first_page = service.list_monitors(
            user_id=user_id,
            offset=0,
            limit=1,
            sort_order="asc",
        )

        second_page = service.list_monitors(
            user_id=user_id,
            offset=1,
            limit=1,
            sort_order="asc",
        )

        assert first_page.total == 2
        assert len(first_page.items) == 1
        assert first_page.has_more is True

        assert second_page.total == 2
        assert len(second_page.items) == 1
        assert second_page.has_more is False

        assert (
            first_page.items[0].id
            != second_page.items[0].id
        )

        print("PASS: Monitor pagination works")

        # --------------------------------------------------
        # 12. Pause the first monitor
        # --------------------------------------------------

        paused_monitor = service.update_monitor(
            monitor_id=first_monitor.id,
            user_id=user_id,
            is_active=False,
        )

        assert paused_monitor.is_active is False
        assert paused_monitor.next_check_at is None

        print("PASS: Monitor pause works")

        # --------------------------------------------------
        # 13. Verify active-only filter
        # --------------------------------------------------

        active_monitors = service.list_monitors(
            user_id=user_id,
            active_only=True,
        )

        assert active_monitors.total == 1
        assert active_monitors.items[0].id == second_monitor.id

        print("PASS: Active-only monitor filter works")

        # --------------------------------------------------
        # 14. Resume the first monitor
        # --------------------------------------------------

        resumed_monitor = service.update_monitor(
            monitor_id=first_monitor.id,
            user_id=user_id,
            is_active=True,
        )

        assert resumed_monitor.is_active is True
        assert resumed_monitor.next_check_at is not None

        print("PASS: Monitor resume works")

        # --------------------------------------------------
        # 15. Update monitoring interval
        # --------------------------------------------------

        updated_monitor = service.update_monitor(
            monitor_id=first_monitor.id,
            user_id=user_id,
            interval_hours=48,
        )

        assert updated_monitor.interval_hours == 48
        assert updated_monitor.is_active is True
        assert updated_monitor.next_check_at is not None

        print("PASS: Monitoring interval update works")

        # --------------------------------------------------
        # 16. Verify updated monitor persistence
        # --------------------------------------------------

        db.expire_all()

        persisted_monitor = db.get(
            ResearchUpdateMonitor,
            first_monitor.id,
        )

        assert persisted_monitor is not None
        assert persisted_monitor.interval_hours == 48
        assert persisted_monitor.is_active is True

        print("PASS: Monitor changes persisted in PostgreSQL")

        # --------------------------------------------------
        # 17. Verify monitor ownership isolation
        # --------------------------------------------------

        try:
            service.get_monitor(
                monitor_id=first_monitor.id,
                user_id=other_user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's monitor was accessible."
            )

        print("PASS: Cross-user monitor access rejected")

        # --------------------------------------------------
        # 18. Persist update history
        # --------------------------------------------------

        update_one_id = uuid.uuid4()
        update_two_id = uuid.uuid4()

        update_one = ResearchUpdateItem(
            id=update_one_id,
            monitor_id=first_monitor.id,
            title="New Artificial Intelligence Research",
            url="https://example.test/ai-research",
            content="New developments in artificial intelligence.",
            score=0.95,
            published_date="2026-12-10",
            is_read=False,
            detected_at=now - timedelta(hours=2),
        )

        update_two = ResearchUpdateItem(
            id=update_two_id,
            monitor_id=first_monitor.id,
            title="Machine Learning Research Development",
            url="https://example.test/ml-research",
            content="Recent machine learning research findings.",
            score=0.90,
            published_date="2026-12-09",
            is_read=False,
            detected_at=now - timedelta(hours=1),
        )

        db.add_all([update_one, update_two])
        db.commit()

        print("PASS: Research update history persisted")

        # --------------------------------------------------
        # 19. Verify update listing
        # --------------------------------------------------

        updates = service.list_updates(
            monitor_id=first_monitor.id,
            user_id=user_id,
            sort_order="asc",
            limit=20,
        )

        assert updates.total == 2
        assert len(updates.items) == 2

        assert {
            item.id for item in updates.items
        } == {
            update_one_id,
            update_two_id,
        }

        print("PASS: Research update listing works")

        # --------------------------------------------------
        # 20. Verify update search
        # --------------------------------------------------

        search_results = service.list_updates(
            monitor_id=first_monitor.id,
            user_id=user_id,
            query="Artificial Intelligence",
        )

        assert search_results.total == 1
        assert search_results.items[0].id == update_one_id

        print("PASS: Update title/content search works")

        # --------------------------------------------------
        # 21. Verify unread filtering
        # --------------------------------------------------

        unread_results = service.list_updates(
            monitor_id=first_monitor.id,
            user_id=user_id,
            unread_only=True,
        )

        assert unread_results.total == 2

        print("PASS: Unread update filter works")

        # --------------------------------------------------
        # 22. Mark update as read
        # --------------------------------------------------

        read_response = service.mark_update_read(
            update_id=update_one_id,
            user_id=user_id,
            is_read=True,
        )

        assert read_response.update_id == update_one_id
        assert "marked as read" in read_response.message

        db.expire_all()

        persisted_update = db.get(
            ResearchUpdateItem,
            update_one_id,
        )

        assert persisted_update is not None
        assert persisted_update.is_read is True

        print("PASS: Read status persisted")

        # --------------------------------------------------
        # 23. Verify unread filter after marking read
        # --------------------------------------------------

        remaining_unread = service.list_updates(
            monitor_id=first_monitor.id,
            user_id=user_id,
            unread_only=True,
        )

        assert remaining_unread.total == 1
        assert remaining_unread.items[0].id == update_two_id

        print("PASS: Unread filter reflects read status")

        # --------------------------------------------------
        # 24. Mark update as unread again
        # --------------------------------------------------

        unread_response = service.mark_update_read(
            update_id=update_one_id,
            user_id=user_id,
            is_read=False,
        )

        assert unread_response.update_id == update_one_id
        assert "marked as unread" in unread_response.message

        db.expire_all()

        persisted_update = db.get(
            ResearchUpdateItem,
            update_one_id,
        )

        assert persisted_update.is_read is False

        print("PASS: Unread status persisted")

        # --------------------------------------------------
        # 25. Verify update ownership isolation
        # --------------------------------------------------

        try:
            service.mark_update_read(
                update_id=update_one_id,
                user_id=other_user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Another user's update was accessible."
            )

        print("PASS: Cross-user update access rejected")

        # --------------------------------------------------
        # 26. Verify missing monitor
        # --------------------------------------------------

        try:
            service.get_monitor(
                monitor_id=uuid.uuid4(),
                user_id=user_id,
            )

        except LookupError:
            pass

        else:
            raise AssertionError(
                "Missing monitor lookup unexpectedly succeeded."
            )

        print("PASS: Missing monitor lookup rejected")

        # --------------------------------------------------
        # 27. Delete monitor and verify cascade
        # --------------------------------------------------

        delete_response = service.delete_monitor(
            monitor_id=first_monitor.id,
            user_id=user_id,
        )

        assert delete_response.library_item_id == library_item_ids[0]

        db.expire_all()

        deleted_monitor = db.get(
            ResearchUpdateMonitor,
            first_monitor.id,
        )

        remaining_updates = db.scalars(
            select(ResearchUpdateItem).where(
                ResearchUpdateItem.monitor_id == first_monitor.id
            )
        ).all()

        assert deleted_monitor is None
        assert remaining_updates == []

        print("PASS: Monitor deleted successfully")
        print("PASS: Associated update history cascade deleted")

        # --------------------------------------------------
        # 28. Verify saved research remains intact
        # --------------------------------------------------

        remaining_library_item = db.get(
            ResearchLibraryItem,
            library_item_ids[0],
        )

        assert remaining_library_item is not None

        print("PASS: Original saved research remains intact")

        # --------------------------------------------------
        # 29. Verify second monitor remains intact
        # --------------------------------------------------

        remaining_monitor = service.get_monitor(
            monitor_id=second_monitor.id,
            user_id=user_id,
        )

        assert remaining_monitor.id == second_monitor.id
        assert remaining_monitor.is_active is True

        print("PASS: Deleting one monitor does not affect another")

        print(
            "\nALL RESEARCH UPDATE MONITOR "
            "DATABASE INTEGRATION CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # --------------------------------------------------
        # 30. Cleanup temporary records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchUpdateItem).where(
                    ResearchUpdateItem.monitor_id.in_(
                        select(ResearchUpdateMonitor.id).where(
                            ResearchUpdateMonitor.library_item_id.in_(
                                library_item_ids
                            )
                        )
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchUpdateMonitor).where(
                    ResearchUpdateMonitor.library_item_id.in_(
                        library_item_ids
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchLibraryItem).where(
                    ResearchLibraryItem.id.in_(library_item_ids)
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

            print("PASS: Temporary research update data cleaned up")

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
