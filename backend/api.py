from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from .models import Case, ChunkPage, DocumentPage, Manifest, Result
from .store import AUTHORIZED, Store

router = APIRouter(prefix="/api/cases", tags=["Evidence"])
store = Store()


def selected(case_id: str):
    if case_id not in AUTHORIZED:
        raise HTTPException(404, "Unknown case")
    return case_id


CaseID = Annotated[str, Depends(selected)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1000000)]


@router.get("", response_model=list[Case])
@router.get("/", response_model=list[Case], include_in_schema=False)
def cases():
    return [store.manifest(case) for case in AUTHORIZED]


@router.get("/{case_id}", response_model=Manifest)
def detail(case_id: CaseID):
    return store.manifest(case_id)


@router.post("/{case_id}/ingest", response_model=Result)
def ingest(case_id: CaseID):
    return store.ingest(case_id)


@router.get("/{case_id}/documents", response_model=DocumentPage)
def documents(case_id: CaseID, limit: Limit = 50, offset: Offset = 0):
    return store.page(case_id, "documents", limit, offset)


@router.get("/{case_id}/chunks", response_model=ChunkPage)
def chunks(case_id: CaseID, limit: Limit = 50, offset: Offset = 0):
    return store.page(case_id, "chunks", limit, offset)


@router.get("/{case_id}/ingestion-status", response_model=Result)
def status(case_id: CaseID):
    return store.status(case_id)

