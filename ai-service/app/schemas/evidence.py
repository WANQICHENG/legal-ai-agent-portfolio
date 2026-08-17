"""Internal evidence models derived from retrieved contract chunks."""

from pydantic import BaseModel


class ContractEvidence(BaseModel):
    """A verbatim contract chunk with stable source-location metadata."""

    document_id: str
    filename: str
    page: int | None
    chunk_index: int
    quote: str
