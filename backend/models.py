from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)
    case_id: str
    document_id: str
    document_type: str
    source_description: str
    creation_date: date
    relative_path: str


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)
    case_id: str
    title: str
    organization: str
    notice: str


class Manifest(Case):
    documents: list[Source] = Field(min_length=1)


class Integrity(BaseModel):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int
    ingested_at: datetime
    mime_type: str


class Document(Source):
    original_filename: str
    integrity: Integrity | None
    parser_status: Literal["parsed", "failed"]
    error: str | None = None
    duplicate_of: str | None = None
    chunk_count: int = 0


class Reference(BaseModel):
    location: dict[str, int | str]
    excerpt: str
    columns: dict[str, str] | None = None
    start_char: int | None = None
    end_char: int | None = None


class Chunk(BaseModel):
    chunk_id: str
    case_id: str
    document_id: str
    original_filename: str
    document_type: str
    sha256: str
    chunk_index: int
    references: list[Reference] = Field(min_length=1)
    normalized_text: str


class Result(BaseModel):
    case_id: str
    status: Literal["not_started", "complete", "partial", "failed"] = "not_started"
    ingested_at: datetime | None = None
    parsed: int = 0
    duplicates: int = 0
    chunks: int = 0
    errors: dict[str, str] = Field(default_factory=dict)


class Page(BaseModel):
    total: int
    limit: int
    offset: int


class DocumentPage(Page):
    items: list[Document]


class ChunkPage(Page):
    items: list[Chunk]

