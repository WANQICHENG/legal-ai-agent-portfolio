"""Explicit validation, dry-run, staged build and publish CLI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from .models import LegalDatasetBundle
from .parser import parse_dataset_files, parse_registered_datasets
from .registry import DATASETS_ROOT
from .validator import LegalDatasetPipelineError


TARGET_COLLECTION = "legal_laws"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate or explicitly index verified Legal Knowledge."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--build-index", action="store_true")
    mode.add_argument("--publish-index", action="store_true")
    parser.add_argument(
        "--dataset",
        action="append",
        type=Path,
        help="Dataset JSON path; repeat for a batch. Defaults to registry entries.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Optional manifest output path for build/publish.",
    )
    args = parser.parse_args(argv)

    try:
        bundle = _load_bundle(args.dataset)
    except LegalDatasetPipelineError as exc:
        print(
            json.dumps(
                {
                    "result": "NOT_READY",
                    "issues": [issue.to_dict() for issue in exc.issues],
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        return 1

    if args.dry_run:
        _print_dry_run(bundle)
        return 0
    if args.validate_only:
        _print_validation(bundle)
        return 0
    return _run_explicit_index_mode(
        bundle,
        publish=args.publish_index,
        manifest_path=args.manifest,
    )


def _load_bundle(paths: list[Path] | None) -> LegalDatasetBundle:
    if paths:
        return parse_dataset_files(paths, datasets_root=DATASETS_ROOT)
    return parse_registered_datasets()


def _run_explicit_index_mode(
    bundle: LegalDatasetBundle,
    *,
    publish: bool,
    manifest_path: Path | None,
) -> int:
    from .index_builder import (
        DEFAULT_MANIFEST_PATH,
        LegalIndexValidationError,
        create_default_index_builder,
    )

    builder = create_default_index_builder(
        manifest_path=manifest_path or DEFAULT_MANIFEST_PATH
    )
    try:
        manifest = (
            builder.publish_to_default(bundle)
            if publish
            else builder.build(bundle)
        )
    except LegalIndexValidationError:
        print(
            json.dumps(
                {
                    "result": "NOT_READY",
                    "issues": [
                        {
                            "code": "INDEX_VALIDATION",
                            "level": "ERROR",
                            "object_type": "INDEX",
                            "object_id": "legal_laws",
                            "message": "legal index validation failed",
                        }
                    ],
                },
                sort_keys=True,
            )
        )
        return 1

    heading = (
        "Legal Dataset Index Publish"
        if publish
        else "Legal Dataset Index Build"
    )
    print(heading)
    print(f"Documents: {manifest.document_count}")
    print(f"Articles: {manifest.source_count}")
    print(f"Vectors: {manifest.vector_count}")
    print(f"Collection: {manifest.collection}")
    print(f"Status: {manifest.status}")
    print(f"Published: {'YES' if publish else 'NO'}")
    print("Manifest: WRITTEN")
    return 0


def _print_validation(bundle: LegalDatasetBundle) -> None:
    print("Legal Dataset Validation")
    print(f"Documents: {len(bundle.documents)}")
    print(f"Articles: {len(bundle.articles)}")
    print("Hash: PASS")
    print("References: PASS")
    print("Duplicates: PASS")
    print("Result: READY")


def _print_dry_run(bundle: LegalDatasetBundle) -> None:
    print("Legal Dataset Dry Run")
    print(f"Documents: {len(bundle.documents)}")
    print(f"Articles: {len(bundle.articles)}")
    print(f"Estimated Vectors: {len(bundle.articles)}")
    print(f"Target Collection: {TARGET_COLLECTION}")
    print("Index Created: NO")
    print("Ready: YES")


if __name__ == "__main__":
    raise SystemExit(main())
