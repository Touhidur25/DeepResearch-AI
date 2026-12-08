
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.knowledge_graph import (
    KNOWLEDGE_GRAPH_EXTRACTION_PROMPT,
)
from app.schemas.knowledge_graph import (
    KnowledgeGraphExtraction,
)


MAX_SOURCE_SUMMARIES = 10
MAX_SUMMARY_LENGTH = 500
MAX_SOURCE_ITEMS = 3
MAX_SOURCE_ITEM_LENGTH = 200
MAX_EVIDENCE_QUOTE_LENGTH = 250

MAX_ENTITIES = 100
MAX_RELATIONSHIPS = 150


def _get_llm():
    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        value,
    ).strip().casefold()


def _normalize_entity_name(value: str) -> str:
    normalized = _normalize_text(value)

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


def _compact_text(
    value: str,
    max_length: int,
) -> str:
    value = re.sub(
        r"\s+",
        " ",
        value,
    ).strip()

    if len(value) <= max_length:
        return value

    return value[:max_length].rsplit(
        " ",
        1,
    )[0]


def _compact_items(
    items: list[str],
) -> list[str]:
    return [
        compacted
        for item in items[:MAX_SOURCE_ITEMS]
        if isinstance(item, str)
        and (
            compacted := _compact_text(
                item,
                MAX_SOURCE_ITEM_LENGTH,
            )
        )
    ]


def _prepare_source_summaries(
    summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Prepare compact LLM input while retaining original source
    content locally for exact evidence validation.
    """

    prepared = []
    source_map = {}

    for item in summaries[:MAX_SOURCE_SUMMARIES]:
        source_id = item.get("source_id")

        if not isinstance(source_id, str) or not source_id.strip():
            continue

        source_id = source_id.strip()

        extracted_content = item.get(
            "extracted_content",
            "",
        )

        if not isinstance(extracted_content, str):
            extracted_content = ""

        source_map[source_id] = {
            "source_id": source_id,
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "extracted_content": extracted_content,
        }

        prepared.append(
            {
                "source_id": source_id,
                "title": _compact_text(
                    str(item.get("title", "")),
                    150,
                ),
                "summary": _compact_text(
                    str(item.get("summary", "")),
                    MAX_SUMMARY_LENGTH,
                ),
                "key_points": _compact_items(
                    item.get("key_points") or [],
                ),
                "important_claims": _compact_items(
                    item.get("important_claims") or [],
                ),
                "evidence_quotes": [
                    _compact_text(
                        quote,
                        MAX_EVIDENCE_QUOTE_LENGTH,
                    )
                    for quote in (
                        item.get("evidence_quotes") or []
                    )[:3]
                    if isinstance(quote, str)
                ],
            }
        )

    return prepared, source_map


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _validate_evidence(
    evidence_items: list[dict[str, Any]],
    source_map: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    """
    Retain only evidence whose source ID is known and whose
    quotation exists in that source's original extracted content.
    """

    validated = []
    seen = set()

    for item in evidence_items:
        source_id = item.get("source_id", "")
        quote = item.get("quote", "")

        if not isinstance(source_id, str):
            continue

        if not isinstance(quote, str):
            continue

        source = source_map.get(source_id)

        if not source:
            continue

        if not _is_exact_evidence(
            quote,
            source["extracted_content"],
        ):
            continue

        key = (
            source_id,
            _normalize_text(quote),
        )

        if key in seen:
            continue

        seen.add(key)

        validated.append(
            {
                "source_id": source_id,
                "quote": quote.strip(),
            }
        )

    return validated


def _merge_evidence(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    merged = []
    seen = set()

    for item in existing + incoming:
        key = (
            item["source_id"],
            _normalize_text(item["quote"]),
        )

        if key in seen:
            continue

        seen.add(key)
        merged.append(item)

    return merged[:8]


def _merge_entities(
    raw_entities: list[dict[str, Any]],
    source_map: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """
    Validate and merge duplicate entities.

    Returns normalized entities and an alias/name lookup map.
    """

    entities_by_key = {}

    for raw_entity in raw_entities[:MAX_ENTITIES]:
        if not isinstance(raw_entity, dict):
            continue

        name = raw_entity.get("name")

        if not isinstance(name, str):
            continue

        name = re.sub(
            r"\s+",
            " ",
            name,
        ).strip()

        if not name:
            continue

        entity_type = raw_entity.get("entity_type")

        if entity_type not in {
            "person",
            "organization",
            "concept",
            "technology",
            "location",
            "event",
            "product",
            "method",
            "other",
        }:
            continue

        evidence = _validate_evidence(
            raw_entity.get("evidence") or [],
            source_map,
        )

        if not evidence:
            continue

        normalized_name = _normalize_entity_name(name)

        if not normalized_name:
            continue

        key = (
            entity_type,
            normalized_name,
        )

        aliases = raw_entity.get("aliases") or []

        if not isinstance(aliases, list):
            aliases = []

        aliases = [
            re.sub(r"\s+", " ", alias).strip()
            for alias in aliases
            if isinstance(alias, str) and alias.strip()
        ]

        properties = raw_entity.get("properties") or {}

        if not isinstance(properties, dict):
            properties = {}

        description = raw_entity.get("description")

        if not isinstance(description, str):
            description = None

        if key not in entities_by_key:
            entities_by_key[key] = {
                "entity_type": entity_type,
                "canonical_name": name,
                "normalized_name": normalized_name,
                "description": description,
                "aliases": list(dict.fromkeys(aliases)),
                "properties": properties,
                "evidence": evidence,
            }

            continue

        existing = entities_by_key[key]

        existing["evidence"] = _merge_evidence(
            existing["evidence"],
            evidence,
        )

        existing["aliases"] = list(
            dict.fromkeys(
                existing["aliases"] + aliases
            )
        )[:10]

        if (
            description
            and (
                not existing["description"]
                or len(description) > len(existing["description"])
            )
        ):
            existing["description"] = description

        for property_name, property_value in properties.items():
            existing["properties"].setdefault(
                property_name,
                property_value,
            )

    entities = list(entities_by_key.values())

    entity_lookup = {}

    for entity in entities:
        names = [
            entity["canonical_name"],
            *entity["aliases"],
        ]

        for name in names:
            normalized = _normalize_entity_name(name)

            if not normalized:
                continue

            # Ambiguous aliases are deliberately not overwritten.
            if normalized not in entity_lookup:
                entity_lookup[normalized] = (
                    entity["normalized_name"]
                )
            elif (
                entity_lookup[normalized]
                != entity["normalized_name"]
            ):
                entity_lookup[normalized] = None

    return entities, entity_lookup


def _build_relationships(
    raw_relationships: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    entity_lookup: dict[str, str | None],
    source_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Validate relationships against the merged entity collection.
    """

    valid_entity_names = {
        entity["normalized_name"]
        for entity in entities
    }

    relationships_by_key = {}

    for raw_relationship in raw_relationships[:MAX_RELATIONSHIPS]:
        if not isinstance(raw_relationship, dict):
            continue

        source_name = raw_relationship.get("source_entity", "")
        target_name = raw_relationship.get("target_entity", "")

        if not isinstance(source_name, str):
            continue

        if not isinstance(target_name, str):
            continue

        source_key = entity_lookup.get(
            _normalize_entity_name(source_name)
        )

        target_key = entity_lookup.get(
            _normalize_entity_name(target_name)
        )

        if not source_key or not target_key:
            continue

        if source_key not in valid_entity_names:
            continue

        if target_key not in valid_entity_names:
            continue

        if source_key == target_key:
            continue

        relation_type = raw_relationship.get(
            "relation_type",
            "",
        )

        if not isinstance(relation_type, str):
            continue

        relation_type = re.sub(
            r"[^a-z0-9_]",
            "",
            re.sub(
                r"[\s-]+",
                "_",
                relation_type.strip().lower(),
            ),
        )

        if not relation_type:
            continue

        evidence = _validate_evidence(
            raw_relationship.get("evidence") or [],
            source_map,
        )

        if not evidence:
            continue

        try:
            confidence = float(
                raw_relationship.get("confidence", 0.5)
            )
        except (TypeError, ValueError):
            confidence = 0.5

        confidence = max(
            0.0,
            min(1.0, confidence),
        )

        description = raw_relationship.get("description")

        if not isinstance(description, str):
            description = None

        properties = raw_relationship.get("properties") or {}

        if not isinstance(properties, dict):
            properties = {}

        key = (
            source_key,
            target_key,
            relation_type,
        )

        if key not in relationships_by_key:
            relationships_by_key[key] = {
                "source_entity": source_key,
                "target_entity": target_key,
                "relation_type": relation_type,
                "description": description,
                "confidence": confidence,
                "properties": properties,
                "evidence": evidence,
            }

            continue

        existing = relationships_by_key[key]

        existing["evidence"] = _merge_evidence(
            existing["evidence"],
            evidence,
        )

        existing["confidence"] = max(
            existing["confidence"],
            confidence,
        )

        if (
            description
            and (
                not existing["description"]
                or len(description) > len(existing["description"])
            )
        ):
            existing["description"] = description

        for property_name, property_value in properties.items():
            existing["properties"].setdefault(
                property_name,
                property_value,
            )

    return list(relationships_by_key.values())


def extract_knowledge_graph(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Extract a source-grounded knowledge graph from research summaries.

    The LLM is called once. Entity merging, relationship validation,
    and evidence verification are performed deterministically.
    """

    summaries = state.get("source_summaries") or []

    if not summaries:
        return {
            "knowledge_entities": [],
            "knowledge_relationships": [],
            "knowledge_entity_count": 0,
            "knowledge_relationship_count": 0,
        }

    prepared_summaries, source_map = (
        _prepare_source_summaries(summaries)
    )

    if not prepared_summaries:
        return {
            "knowledge_entities": [],
            "knowledge_relationships": [],
            "knowledge_entity_count": 0,
            "knowledge_relationship_count": 0,
        }

    llm = _get_llm()

    extraction_chain = (
        KNOWLEDGE_GRAPH_EXTRACTION_PROMPT
        | llm.with_structured_output(
            KnowledgeGraphExtraction,
            method="json_mode",
        )
    )

    result = extraction_chain.invoke(
        {
            "topic": state.get("topic", ""),
            "source_summaries": prepared_summaries,
        }
    )

    raw_entities = [
        entity.model_dump()
        for entity in result.entities
    ]

    raw_relationships = [
        relationship.model_dump()
        for relationship in result.relationships
    ]

    entities, entity_lookup = _merge_entities(
        raw_entities,
        source_map,
    )

    relationships = _build_relationships(
        raw_relationships,
        entities,
        entity_lookup,
        source_map,
    )

    return {
        "knowledge_entities": entities,
        "knowledge_relationships": relationships,
        "knowledge_entity_count": len(entities),
        "knowledge_relationship_count": len(relationships),
    }
