"""Convert claude-for-legal-ZH SKILL.md files to local Skill Definitions.

This is a deterministic content-format conversion utility. It does not import
or execute any upstream runtime code.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import yaml


EXCLUDED_TOP_LEVEL_DIRECTORIES = {".agents", "external_plugins"}


def convert_repository(source: Path, destination: Path) -> list[dict[str, str]]:
    destination.mkdir(parents=True, exist_ok=True)
    converted: list[dict[str, str]] = []

    for skill_path in sorted(source.glob("*/skills/*/SKILL.md")):
        plugin = skill_path.parts[-4]
        if plugin in EXCLUDED_TOP_LEVEL_DIRECTORIES:
            continue

        metadata, body = _read_upstream_skill(skill_path)
        original_name = str(metadata.get("name") or skill_path.parent.name)
        description = str(metadata.get("description") or "").strip()
        if not description:
            raise ValueError(f"Missing description: {skill_path}")

        local_name = f"{plugin}.{original_name}"
        output_name = f"{plugin}__{original_name}.md"
        output_path = destination / output_name
        output_path.write_text(
            _render_definition(
                name=local_name,
                description=description,
                plugin=plugin,
                original_name=original_name,
                source_path=skill_path.relative_to(source).as_posix(),
                body=body,
            ),
            encoding="utf-8",
        )
        converted.append(
            {
                "name": local_name,
                "plugin": plugin,
                "original_name": original_name,
                "description": description.replace("\n", " "),
                "file": output_name,
                "source": skill_path.relative_to(source).as_posix(),
            }
        )

    _write_manifest(destination, converted)
    shutil.copyfile(source / "LICENSE", destination / "LICENSE-APACHE-2.0.txt")
    return converted


def _read_upstream_skill(path: Path) -> tuple[dict, str]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"Missing front matter: {path}")
    closing_index = next(
        index
        for index, line in enumerate(lines[1:], start=1)
        if line.strip() == "---"
    )
    metadata = yaml.safe_load("\n".join(lines[1:closing_index])) or {}
    if not isinstance(metadata, dict):
        raise ValueError(f"Invalid front matter: {path}")
    return metadata, "\n".join(lines[closing_index + 1 :]).strip()


def _render_definition(
    *,
    name: str,
    description: str,
    plugin: str,
    original_name: str,
    source_path: str,
    body: str,
) -> str:
    front_matter = yaml.safe_dump(
        {
            "name": name,
            "description": description,
            "version": "1.0",
        },
        allow_unicode=True,
        sort_keys=False,
    ).strip()
    attribution = (
        "> 来源：CSlawyer1985/claude-for-legal-ZH，Apache License 2.0。  \n"
        f"> 上游位置：`{source_path}`。  \n"
        "> 修改说明：仅转换 front matter、增加命名空间和来源标注；正文保持上游工作流内容。  \n"
        "> 本定义仅用于后续集成准备，当前不会被 Agent 自动加载或执行。"
    )
    return (
        f"---\n{front_matter}\n---\n\n"
        f"{attribution}\n\n"
        f"{body}\n"
    )


def _write_manifest(destination: Path, converted: list[dict[str, str]]) -> None:
    groups: dict[str, list[dict[str, str]]] = {}
    for item in converted:
        groups.setdefault(item["plugin"], []).append(item)

    lines = [
        "# claude-for-legal-ZH Skill Definition Manifest",
        "",
        "该目录是上游法律 Skill Markdown 的格式转换结果，不包含或执行上游运行时代码。",
        "",
        f"共转换 **{len(converted)}** 个 Skill Definition。",
        "",
    ]
    for plugin, items in sorted(groups.items()):
        lines.extend([f"## {plugin}（{len(items)}）", ""])
        for item in items:
            lines.append(
                f"- [`{item['name']}`]({item['file']})：{item['description']}"
            )
        lines.append("")
    (destination / "MANIFEST.md").write_text("\n".join(lines), encoding="utf-8")

    source_lines = [
        "# Source and Attribution",
        "",
        "- 上游项目：https://github.com/CSlawyer1985/claude-for-legal-ZH",
        "- 上游许可证：Apache License 2.0",
        "- 转换范围：13 个顶层业务插件下的 `skills/*/SKILL.md`。",
        "- 排除范围：`.agents/skills` 适配入口、Agent、MCP、hooks、脚本和其他运行文件。",
        "- 修改方式：front matter 统一为 `name/description/version`，名称增加插件命名空间，正文增加来源与修改说明。",
        "- 使用状态：仅静态 Definition，尚未接入当前 LangGraph Agent。",
        "",
        "完整 Apache-2.0 文本见 `LICENSE-APACHE-2.0.txt`。",
        "",
    ]
    (destination / "SOURCE.md").write_text("\n".join(source_lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    converted = convert_repository(args.source.resolve(), args.destination.resolve())
    print(f"Converted {len(converted)} skills")


if __name__ == "__main__":
    main()

