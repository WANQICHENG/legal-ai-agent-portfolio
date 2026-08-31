# Legal index manifests

`latest.json` is generated only by the explicit `--build-index` or `--publish-index` CLI modes.

A manifest records the verified Dataset version, UTC build time, staging and target collections, document/article/vector counts, configured embedding model, observed vector dimension, and build status. It contains no legal text, contract data, user data, credentials, prompts, or model output.

The manifest is written atomically through a temporary sibling file. Validation and dry-run modes never create it.
