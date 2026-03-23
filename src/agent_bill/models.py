from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class CallRecord:
    """A single LLM call with token counts and computed cost."""

    step: int
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cost_known: bool = True
    label: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(slots=True)
class ModelSummary:
    """Aggregate stats for a single model."""

    model: str
    provider: str
    calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    pct_of_total: float


@dataclass(slots=True)
class Receipt:
    """Itemized cost receipt for an agent run."""

    calls: list[CallRecord]
    total_cost_usd: float
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    call_count: int
    by_model: dict[str, ModelSummary]
    by_provider: dict[str, float]
    budget_usd: float | None
    budget_exceeded: bool
    unknown_models: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert the receipt to a plain dict (JSON-serializable)."""
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        """Serialize the receipt to a JSON string."""
        return json.dumps(self.to_dict(), indent=indent, default=str)
