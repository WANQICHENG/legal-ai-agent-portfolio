"""Paths and scope constants for the local Legal Knowledge registry."""

from __future__ import annotations

from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
DATASETS_ROOT = PACKAGE_ROOT / "datasets"
REGISTRY_PATH = DATASETS_ROOT / "registry.json"
LAWS_ROOT = DATASETS_ROOT / "laws"
SAMPLE_CIVIL_CODE_PATH = LAWS_ROOT / "civil_code_contract.json"


def resolve_dataset_path(relative_path: str) -> Path:
    """Resolve a registry path while preventing traversal outside datasets."""

    candidate = (DATASETS_ROOT / relative_path).resolve()
    datasets_root = DATASETS_ROOT.resolve()
    if candidate != datasets_root and datasets_root not in candidate.parents:
        raise ValueError("registered dataset path escapes datasets root")
    if candidate.suffix.lower() != ".json":
        raise ValueError("registered dataset path must reference a JSON file")
    return candidate
