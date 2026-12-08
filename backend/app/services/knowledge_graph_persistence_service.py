
import re
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.knowledge_entity_repository import (
    KnowledgeEntityRepository,
)
from app.repositories.knowledge_relationship_repository import (
    KnowledgeRelationshipRepository,
)
from app.repositories.knowledge_evidence_repository import (
    KnowledgeEvidenceRepository,
)


class KnowledgeGraphPersistenceService:
    """
    Persist extracted knowledge graph data for a research task.

    Entities, relationships and evidence are saved in one
    database transaction.

    Repeated persistence replaces the previous graph belonging
    to the same task.
    """

    def __init__(self, db: Session):
        self.db = db

        self.entity_repository = KnowledgeEntityRepository(db)
        self.relationship_repository = (
            KnowledgeRelationshipRepository(db)
        )
        self.evidence_repository = KnowledgeEvidenceRepository(db)

    @staticmethod
    def _normalize_entity_name(value: str) -> str:
        normalized = re.sub(
            r"\s+",
            " ",
            value,
        ).strip().casefold()

        normalized = re.sub(
            r"[^\w\s]",
            " ",
            normalized,
        )

        return re.sub(
            r"\s+",
            " ",
            normalized,
        ).strip()

    @staticmethod
    def _get_source_map(
        source_summaries: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        source_map = {}

        for source in source_summaries:
            if not isinstance(source, dict):
                continue

            source_id = source.get("source_id")

            if not isinstance(source_id, str) or not source_id.strip():
                continue

            source_id = source_id.strip()

            source_map[source_id] = {
                "source_url": source.get("url"),
                "source_title": source.get("title"),
            }

        return source_map

    @staticmethod
    def _validate_evidence(
        evidence_items: list[dict[str, Any]],
        source_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, str]]:
        validated = []
        seen = set()

        for item in evidence_items:
            if not isinstance(item, dict):
                continue

            source_id = item.get("source_id")
            quote = item.get("quote")

            if not isinstance(source_id, str):
                continue

            if not isinstance(quote, str):
                continue

            source_id = source_id.strip()
            quote = quote.strip()

            if not source_id or not quote:
                continue

            if source_id not in source_map:
                raise ValueError(
                    f"Unknown evidence source ID: {source_id}"
                )

            key = (
                source_id,
                re.sub(r"\s+", " ", quote).casefold(),
            )

            if key in seen:
                continue

            seen.add(key)

            validated.append(
                {
                    "source_id": source_id,
                    "quote": quote,
                }
            )

        return validated

    def _persist_entity_evidence(
        self,
        entity_id: uuid.UUID,
        evidence_items: list[dict[str, str]],
        source_map: dict[str, dict[str, Any]],
    ) -> int:
        count = 0

        for evidence in evidence_items:
            source = source_map[evidence["source_id"]]

            source_title = source.get("source_title")

            if isinstance(source_title, str):
                source_title = source_title[:500]
            else:
                source_title = None

            source_url = source.get("source_url")

            if not isinstance(source_url, str):
                source_url = None

            self.evidence_repository.create_for_entity(
                entity_id=entity_id,
                source_id=evidence["source_id"],
                quote=evidence["quote"],
                source_url=source_url,
                source_title=source_title,
            )

            count += 1

        return count

    def _persist_relationship_evidence(
        self,
        relationship_id: uuid.UUID,
        evidence_items: list[dict[str, str]],
        source_map: dict[str, dict[str, Any]],
    ) -> int:
        count = 0

        for evidence in evidence_items:
            source = source_map[evidence["source_id"]]

            source_title = source.get("source_title")

            if isinstance(source_title, str):
                source_title = source_title[:500]
            else:
                source_title = None

            source_url = source.get("source_url")

            if not isinstance(source_url, str):
                source_url = None

            self.evidence_repository.create_for_relationship(
                relationship_id=relationship_id,
                source_id=evidence["source_id"],
                quote=evidence["quote"],
                source_url=source_url,
                source_title=source_title,
            )

            count += 1

        return count

    def persist(
        self,
        task_id: uuid.UUID,
        knowledge_entities: list[dict[str, Any]],
        knowledge_relationships: list[dict[str, Any]],
        source_summaries: list[dict[str, Any]],
        commit: bool = True,
    ) -> dict[str, int]:
        """
        Replace and persist the knowledge graph of a research task.

        Set commit=False when the caller needs to combine graph
        persistence with other database operations in one transaction.

        The caller must provide an existing task ID and the
        source summaries used during knowledge graph extraction.
        """

        entity_count = 0
        relationship_count = 0
        entity_evidence_count = 0
        relationship_evidence_count = 0

        try:
            source_map = self._get_source_map(source_summaries)

            # Remove the old graph. Related relationships and
            # evidence are deleted through database CASCADE rules.
            self.entity_repository.delete_by_task(task_id)

            self.db.flush()

            entity_id_map: dict[str, uuid.UUID] = {}

            # Insert entities first.
            for item in knowledge_entities:
                if not isinstance(item, dict):
                    continue

                canonical_name = item.get("canonical_name")
                entity_type = item.get("entity_type")

                if not isinstance(canonical_name, str):
                    continue

                if not isinstance(entity_type, str):
                    continue

                canonical_name = canonical_name.strip()

                if not canonical_name:
                    continue

                normalized_name = item.get("normalized_name")

                if (
                    not isinstance(normalized_name, str)
                    or not normalized_name.strip()
                ):
                    normalized_name = self._normalize_entity_name(
                        canonical_name
                    )
                else:
                    normalized_name = normalized_name.strip()

                if not normalized_name:
                    continue

                aliases = item.get("aliases") or []

                if not isinstance(aliases, list):
                    aliases = []

                aliases = [
                    alias.strip()
                    for alias in aliases
                    if isinstance(alias, str) and alias.strip()
                ][:10]

                properties = item.get("properties") or {}

                if not isinstance(properties, dict):
                    properties = {}

                description = item.get("description")

                if not isinstance(description, str):
                    description = None

                evidence_items = self._validate_evidence(
                    item.get("evidence") or [],
                    source_map,
                )

                if not evidence_items:
                    raise ValueError(
                        f"Entity '{canonical_name}' has no valid evidence."
                    )

                entity = self.entity_repository.create(
                    task_id=task_id,
                    entity_type=entity_type,
                    canonical_name=canonical_name,
                    normalized_name=normalized_name,
                    description=description,
                    aliases=aliases,
                    properties=properties,
                )

                if normalized_name in entity_id_map:
                    raise ValueError(
                        "Duplicate normalized entity name detected: "
                        f"{normalized_name}"
                    )

                entity_id_map[normalized_name] = entity.id

                self.db.flush()

                entity_evidence_count += (
                    self._persist_entity_evidence(
                        entity_id=entity.id,
                        evidence_items=evidence_items,
                        source_map=source_map,
                    )
                )

                entity_count += 1

            # Insert relationships after all entities exist.
            for item in knowledge_relationships:
                if not isinstance(item, dict):
                    continue

                source_name = item.get("source_entity")
                target_name = item.get("target_entity")
                relation_type = item.get("relation_type")

                if not all(
                    isinstance(value, str) and value.strip()
                    for value in (
                        source_name,
                        target_name,
                        relation_type,
                    )
                ):
                    continue

                source_name = source_name.strip()
                target_name = target_name.strip()
                relation_type = relation_type.strip()

                source_entity_id = entity_id_map.get(source_name)
                target_entity_id = entity_id_map.get(target_name)

                if source_entity_id is None:
                    raise ValueError(
                        "Relationship references an unknown source entity: "
                        f"{source_name}"
                    )

                if target_entity_id is None:
                    raise ValueError(
                        "Relationship references an unknown target entity: "
                        f"{target_name}"
                    )

                if source_entity_id == target_entity_id:
                    continue

                evidence_items = self._validate_evidence(
                    item.get("evidence") or [],
                    source_map,
                )

                if not evidence_items:
                    raise ValueError(
                        f"Relationship '{relation_type}' has no valid evidence."
                    )

                confidence = item.get("confidence", 0.5)

                try:
                    confidence = float(confidence)
                except (TypeError, ValueError):
                    confidence = 0.5

                confidence = max(
                    0.0,
                    min(1.0, confidence),
                )

                description = item.get("description")

                if not isinstance(description, str):
                    description = None

                properties = item.get("properties") or {}

                if not isinstance(properties, dict):
                    properties = {}

                relationship = self.relationship_repository.create(
                    task_id=task_id,
                    source_entity_id=source_entity_id,
                    target_entity_id=target_entity_id,
                    relation_type=relation_type,
                    description=description,
                    confidence=confidence,
                    properties=properties,
                )

                self.db.flush()

                relationship_evidence_count += (
                    self._persist_relationship_evidence(
                        relationship_id=relationship.id,
                        evidence_items=evidence_items,
                        source_map=source_map,
                    )
                )

                relationship_count += 1

            if commit:
                self.db.commit()

            return {
                "knowledge_entity_count": entity_count,
                "knowledge_relationship_count": relationship_count,
                "knowledge_entity_evidence_count": entity_evidence_count,
                "knowledge_relationship_evidence_count": (
                    relationship_evidence_count
                ),
                "knowledge_evidence_count": (
                    entity_evidence_count
                    + relationship_evidence_count
                ),
            }

        except Exception:
            self.db.rollback()
            raise
