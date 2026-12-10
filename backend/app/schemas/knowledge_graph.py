
import re
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


KnowledgeEntityType = Literal[
    "person",
    "organization",
    "concept",
    "technology",
    "location",
    "event",
    "product",
    "method",
    "other",
]


class KnowledgeGraphEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1, max_length=255)
    quote: str = Field(min_length=10, max_length=1000)


class ExtractedKnowledgeEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=300)
    entity_type: KnowledgeEntityType

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    aliases: list[str] = Field(
        default_factory=list,
        max_length=10,
    )

    properties: dict[str, Any] = Field(
        default_factory=dict,
    )

    evidence: list[KnowledgeGraphEvidence] = Field(
        min_length=1,
        max_length=8,
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_entity_fields(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value

        value = dict(value)

        if "name" not in value and "canonical_name" in value:
            value["name"] = value["canonical_name"]

        if "entity_type" not in value and "type" in value:
            value["entity_type"] = value["type"]

        # Entity IDs are used only to resolve relationships.
        value.pop("entity_id", None)
        value.pop("canonical_name", None)
        value.pop("type", None)
        value.pop("id", None)

        return value

    @field_validator("name")
    @classmethod
    def normalize_name_spacing(cls, value: str) -> str:
        return re.sub(r"\s+", " ", value).strip()

    @field_validator("aliases")
    @classmethod
    def clean_aliases(cls, values: list[str]) -> list[str]:
        cleaned = []

        for value in values:
            if not isinstance(value, str):
                continue

            alias = re.sub(r"\s+", " ", value).strip()

            if alias and alias not in cleaned:
                cleaned.append(alias)

        return cleaned


class ExtractedKnowledgeRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_entity: str = Field(
        min_length=1,
        max_length=300,
    )

    target_entity: str = Field(
        min_length=1,
        max_length=300,
    )

    relation_type: str = Field(
        min_length=1,
        max_length=80,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
    )

    properties: dict[str, Any] = Field(
        default_factory=dict,
    )

    evidence: list[KnowledgeGraphEvidence] = Field(
        min_length=1,
        max_length=8,
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_relationship_fields(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value

        value = dict(value)

        field_mapping = {
            "source": "source_entity",
            "target": "target_entity",
            "subject": "source_entity",
            "object": "target_entity",
            "source_id": "source_entity",
            "target_id": "target_entity",
            "source_entity_id": "source_entity",
            "target_entity_id": "target_entity",
            "entity1_id": "source_entity",
            "entity2_id": "target_entity",
            "relation": "relation_type",
            "type": "relation_type",
        }

        for old_name, new_name in field_mapping.items():
            if new_name not in value and old_name in value:
                value[new_name] = value[old_name]

            value.pop(old_name, None)

        return value

    @field_validator("source_entity", "target_entity")
    @classmethod
    def normalize_entity_spacing(cls, value: str) -> str:
        return re.sub(r"\s+", " ", value).strip()

    @field_validator("relation_type")
    @classmethod
    def normalize_relation_type(cls, value: str) -> str:
        value = re.sub(r"[\s-]+", "_", value.strip().lower())
        value = re.sub(r"[^a-z0-9_]", "", value)
        value = re.sub(r"_+", "_", value).strip("_")

        if not value:
            raise ValueError("Relation type cannot be empty.")

        return value


class KnowledgeGraphExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entities: list[ExtractedKnowledgeEntity] = Field(
        default_factory=list,
        max_length=100,
    )

    relationships: list[ExtractedKnowledgeRelationship] = Field(
        default_factory=list,
        max_length=150,
    )

    @model_validator(mode="before")
    @classmethod
    def resolve_relationship_entity_ids(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value

        value = dict(value)

        raw_entities = value.get("entities", [])
        raw_relationships = value.get("relationships", [])

        if not isinstance(raw_entities, list):
            return value

        if not isinstance(raw_relationships, list):
            return value

        entity_lookup: dict[str, str] = {}

        for entity in raw_entities:
            if not isinstance(entity, dict):
                continue

            name = entity.get(
                "name",
                entity.get("canonical_name"),
            )

            if not isinstance(name, str) or not name.strip():
                continue

            canonical_name = re.sub(
                r"\s+",
                " ",
                name,
            ).strip()

            entity_ids = [
                entity.get("entity_id"),
                entity.get("id"),
            ]

            for entity_id in entity_ids:
                if isinstance(entity_id, str) and entity_id.strip():
                    entity_lookup[entity_id.strip()] = canonical_name

            entity_lookup[canonical_name] = canonical_name

            aliases = entity.get("aliases", [])

            if isinstance(aliases, list):
                for alias in aliases:
                    if isinstance(alias, str) and alias.strip():
                        entity_lookup[alias.strip()] = canonical_name

        normalized_relationships = []

        for relationship in raw_relationships:
            if not isinstance(relationship, dict):
                normalized_relationships.append(relationship)
                continue

            relationship = dict(relationship)

            source = relationship.get(
                "source_entity",
                relationship.get(
                    "source_entity_id",
                    relationship.get(
                        "entity1_id",
                        relationship.get(
                            "source_id",
                            relationship.get(
                                "source",
                                relationship.get("subject"),
                            ),
                        ),
                    ),
                ),
            )

            target = relationship.get(
                "target_entity",
                relationship.get(
                    "target_entity_id",
                    relationship.get(
                        "entity2_id",
                        relationship.get(
                            "target_id",
                            relationship.get(
                                "target",
                                relationship.get("object"),
                            ),
                        ),
                    ),
                ),
            )

            if isinstance(source, str):
                source = entity_lookup.get(
                    source.strip(),
                    source.strip(),
                )

            if isinstance(target, str):
                target = entity_lookup.get(
                    target.strip(),
                    target.strip(),
                )

            relationship["source_entity"] = source
            relationship["target_entity"] = target

            # Remove the original ID fields after resolving them.
            relationship.pop("source_id", None)
            relationship.pop("target_id", None)
            relationship.pop("source_entity_id", None)
            relationship.pop("target_entity_id", None)
            relationship.pop("entity1_id", None)
            relationship.pop("entity2_id", None)

            normalized_relationships.append(relationship)

        value["relationships"] = normalized_relationships

        return value
