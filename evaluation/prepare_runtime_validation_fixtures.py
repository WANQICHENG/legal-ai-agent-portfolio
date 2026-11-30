"""Create deterministic multi-page PDF copies of existing synthetic fixtures."""

from __future__ import annotations

from pathlib import Path
import re
import textwrap


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRECTORY = ROOT / "evaluation/datasets/legal_agent/contracts"
OUTPUT_DIRECTORY = ROOT / "evaluation/datasets/scene_skills/runtime_fixtures"
FIXTURES = (
    "synthetic_saas_agreement",
    "synthetic_nda",
    "synthetic_service_agreement",
)


def main() -> None:
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    for fixture in FIXTURES:
        source = SOURCE_DIRECTORY / f"{fixture}.txt"
        pages = _read_pages(source)
        _write_pdf(OUTPUT_DIRECTORY / f"{fixture}.pdf", pages)
        print(f"created {fixture}.pdf pages={len(pages)}")


def _read_pages(path: Path) -> list[list[str]]:
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^\[PAGE [1-9][0-9]*\]\s*$", text)
    header = parts[0].strip()
    bodies = [part.strip() for part in parts[1:] if part.strip()]
    if not header or not bodies:
        raise ValueError(f"invalid synthetic fixture: {path.name}")
    pages: list[list[str]] = []
    for index, body in enumerate(bodies, start=1):
        lines = [header, f"PAGE {index}"]
        for paragraph in body.splitlines():
            lines.extend(textwrap.wrap(paragraph, width=78) or [""])
        pages.append(lines)
    return pages


def _write_pdf(path: Path, pages: list[list[str]]) -> None:
    page_object_ids = [3 + index * 2 for index in range(len(pages))]
    content_object_ids = [item + 1 for item in page_object_ids]
    font_object_id = 3 + len(pages) * 2
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (
            "<< /Type /Pages /Count "
            f"{len(pages)} /Kids [{' '.join(f'{item} 0 R' for item in page_object_ids)}] >>"
        ).encode("ascii"),
    ]
    for page_id, content_id, lines in zip(
        page_object_ids, content_object_ids, pages, strict=True
    ):
        del page_id
        objects.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_object_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        stream_lines = ["BT", "/F1 11 Tf", "72 740 Td", "14 TL"]
        for line in lines:
            stream_lines.append(f"({_escape_pdf_text(line)}) Tj")
            stream_lines.append("T*")
        stream_lines.append("ET")
        stream = ("\n".join(stream_lines) + "\n").encode("latin-1")
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"endstream"
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    payload = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for object_id, body in enumerate(objects, start=1):
        offsets.append(len(payload))
        payload.extend(f"{object_id} 0 obj\n".encode("ascii"))
        payload.extend(body)
        payload.extend(b"\nendobj\n")
    xref_offset = len(payload)
    payload.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    payload.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        payload.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    payload.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    path.write_bytes(payload)


def _escape_pdf_text(value: str) -> str:
    return value.encode("latin-1", errors="replace").decode("latin-1").replace(
        "\\", "\\\\"
    ).replace("(", "\\(").replace(")", "\\)")


if __name__ == "__main__":
    main()
