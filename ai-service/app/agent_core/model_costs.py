"""Configuration-driven model cost estimation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping


@dataclass(frozen=True, slots=True)
class ModelCostRate:
    input_per_million_tokens: Decimal
    output_per_million_tokens: Decimal


class ModelCostCalculator:
    """Estimate cost only when an explicit model rate is configured."""

    def __init__(self, model_costs: Mapping[str, ModelCostRate] | None = None) -> None:
        self._model_costs = dict(model_costs or {})

    def estimate(
        self,
        *,
        model_name: str,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> Decimal | None:
        rate = self._model_costs.get(model_name)
        if rate is None or input_tokens is None or output_tokens is None:
            return None
        if input_tokens < 0 or output_tokens < 0:
            return None
        million = Decimal(1_000_000)
        return (
            Decimal(input_tokens) * rate.input_per_million_tokens
            + Decimal(output_tokens) * rate.output_per_million_tokens
        ) / million
