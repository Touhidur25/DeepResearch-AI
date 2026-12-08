
from typing import Literal

from pydantic import BaseModel, Field


class FactVerificationResult(BaseModel):
    status: Literal[
        "verified",
        "partially_supported",
        "unsupported",
        "conflicting",
    ]

    explanation: str = Field(
        default=(
            "The verification model did not provide an explanation. "
            "The classification is based on the returned source IDs."
        ),
        min_length=1,
        max_length=1500,
    )

    supported_source_ids: list[str] = Field(
        default_factory=list,
    )

    unsupported_source_ids: list[str] = Field(
        default_factory=list,
    )
