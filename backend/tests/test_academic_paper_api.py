
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.routes import academic_papers


def test_task_academic_search_uses_task_topic(monkeypatch):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user = SimpleNamespace(id=uuid.uuid4())
    task = SimpleNamespace(topic="Artificial intelligence research")

    class FakeTaskService:
        def __init__(self, db):
            pass

        def get_task(self, **kwargs):
            assert kwargs["task_id"] == task_id
            assert kwargs["project_id"] == project_id
            assert kwargs["user_id"] == user.id
            return task

    captured = {}

    def fake_search(**kwargs):
        captured.update(kwargs)

        return {
            "query": kwargs["query"],
            "items": [],
            "total": 0,
            "offset": 0,
            "limit": 20,
            "has_more": False,
            "providers_requested": kwargs["providers"],
            "providers_succeeded": [],
            "provider_errors": {},
        }

    monkeypatch.setattr(
        academic_papers,
        "ResearchTaskService",
        FakeTaskService,
    )
    monkeypatch.setattr(
        academic_papers,
        "search_academic_papers",
        fake_search,
    )

    request = academic_papers.AcademicPaperSearchRequest()

    result = academic_papers.search_task_academic_papers(
        project_id=project_id,
        task_id=task_id,
        search_data=request,
        current_user=user,
        db=object(),
    )

    assert result.query == task.topic
    assert captured["query"] == task.topic


def test_task_academic_search_uses_custom_query(monkeypatch):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user = SimpleNamespace(id=uuid.uuid4())

    class FakeTaskService:
        def __init__(self, db):
            pass

        def get_task(self, **kwargs):
            return SimpleNamespace(topic="Original task topic")

    captured = {}

    def fake_search(**kwargs):
        captured.update(kwargs)

        return {
            "query": kwargs["query"],
            "items": [],
            "total": 0,
            "offset": kwargs["offset"],
            "limit": kwargs["limit"],
            "has_more": False,
            "providers_requested": kwargs["providers"],
            "providers_succeeded": [],
            "provider_errors": {},
        }

    monkeypatch.setattr(
        academic_papers,
        "ResearchTaskService",
        FakeTaskService,
    )
    monkeypatch.setattr(
        academic_papers,
        "search_academic_papers",
        fake_search,
    )

    request = academic_papers.AcademicPaperSearchRequest(
        query="custom academic query",
        from_year=2020,
        to_year=2025,
        providers=["arxiv", "crossref"],
        limit=10,
        offset=5,
    )

    result = academic_papers.search_task_academic_papers(
        project_id=project_id,
        task_id=task_id,
        search_data=request,
        current_user=user,
        db=object(),
    )

    assert result.query == "custom academic query"
    assert captured["from_year"] == 2020
    assert captured["to_year"] == 2025
    assert captured["providers"] == ["arxiv", "crossref"]
    assert captured["limit"] == 10
    assert captured["offset"] == 5


def test_task_academic_search_returns_404_for_missing_task(
    monkeypatch,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user = SimpleNamespace(id=uuid.uuid4())

    class FakeTaskService:
        def __init__(self, db):
            pass

        def get_task(self, **kwargs):
            raise academic_papers.ResearchTaskNotFoundError(
                "Research task not found."
            )

    monkeypatch.setattr(
        academic_papers,
        "ResearchTaskService",
        FakeTaskService,
    )

    request = academic_papers.AcademicPaperSearchRequest()

    with pytest.raises(HTTPException) as exc:
        academic_papers.search_task_academic_papers(
            project_id=project_id,
            task_id=task_id,
            search_data=request,
            current_user=user,
            db=object(),
        )

    assert exc.value.status_code == 404


def test_task_academic_search_returns_404_for_missing_project(
    monkeypatch,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user = SimpleNamespace(id=uuid.uuid4())

    class FakeTaskService:
        def __init__(self, db):
            pass

        def get_task(self, **kwargs):
            raise academic_papers.ResearchProjectNotFoundError(
                "Research project not found."
            )

    monkeypatch.setattr(
        academic_papers,
        "ResearchTaskService",
        FakeTaskService,
    )

    request = academic_papers.AcademicPaperSearchRequest()

    with pytest.raises(HTTPException) as exc:
        academic_papers.search_task_academic_papers(
            project_id=project_id,
            task_id=task_id,
            search_data=request,
            current_user=user,
            db=object(),
        )

    assert exc.value.status_code == 404
