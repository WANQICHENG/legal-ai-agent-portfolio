"""Fail-fast JSON loader for version-controlled human gold annotations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.evaluation.schemas import EvalCase


class EvalDataError(ValueError):
    """Raised when gold data cannot be parsed or violates its strict schema."""


def load_eval_cases(path: str | Path) -> list[EvalCase]:
    source = Path(path)
    if source.is_dir():
        files = sorted(source.glob("*.json"))
        if not files:
            raise EvalDataError(f"No gold JSON files found in {source}")
    elif source.is_file():
        files = [source]
    else:
        raise EvalDataError(f"Gold path does not exist: {source}")

    cases: list[EvalCase] = []
    for file in files:
        cases.extend(_load_file(file))
    case_ids = [case.case_id for case in cases]
    duplicates = sorted({case_id for case_id in case_ids if case_ids.count(case_id) > 1})
    if duplicates:
        raise EvalDataError(f"Duplicate case_id: {', '.join(duplicates)}")
    return cases


def _load_file(path: Path) -> list[EvalCase]:
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvalDataError(f"Unable to read gold JSON: {path}") from exc

    records = payload if isinstance(payload, list) else [payload]
    try:
        return [EvalCase.model_validate(record) for record in records]
    except ValidationError as exc:
        raise EvalDataError(f"Invalid gold schema in {path}: {exc}") from exc
