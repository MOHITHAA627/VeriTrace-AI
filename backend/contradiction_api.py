from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from . import api, llm
from .conflicts import analyze, clusters, review

router = APIRouter(prefix="/api/cases/{case_id}/contradictions", tags=["Discrepancies"])
ReviewState = Literal["unreviewed", "confirmed_discrepancy", "false_positive",
                      "explained_discrepancy", "requires_further_investigation"]


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_status: ReviewState
    notes: str = Field(default="", max_length=2000)


@router.post("/analyze")
def run(case_id: api.CaseID, mode: Literal["rules_only", "hybrid"] = "hybrid", use_llm: bool = False):
    try:
        details, findings = analyze(api.store, case_id, mode, use_llm)
        return dict(details, clusters=clusters(findings))
    except llm.Failure as exc:
        raise HTTPException(exc.code, exc.detail) from None


@router.get("")
def listing(case_id: api.CaseID, limit: api.Limit = 50, offset: api.Offset = 0,
            contradiction_type: Literal["numerical", "temporal", "spatial", "identity",
                                        "sequential", "semantic"] | None = None,
            review_status: ReviewState | None = None,
            document_id: str | None = Query(None, pattern=r"^CASE[0-9]{3}-D[0-9]{2}$")):
    if document_id and not document_id.startswith(case_id + "-"):
        raise HTTPException(422, "Document outside case")
    details, rows = analyze(api.store, case_id)
    filtered = [r for r in rows if (not contradiction_type or r["contradiction_type"] == contradiction_type)
                and (not review_status or r["review_status"] == review_status)
                and (not document_id or any(s["document_id"] == document_id for s in r["sources"]))]
    return dict(total=len(filtered), limit=limit, offset=offset, items=filtered[offset:offset+limit],
                detection_mode=details["detection_mode"], warning=details["warning"])


def valid(uid):
    if len(uid) != 64 or any(c not in "0123456789abcdef" for c in uid):
        raise HTTPException(422, "Invalid contradiction ID")


@router.get("/{uid}")
def get(case_id: api.CaseID, uid: str):
    valid(uid)
    for item in analyze(api.store, case_id)[1]:
        if item["contradiction_id"] == uid:
            return item
    raise HTTPException(404, "Unknown discrepancy")


@router.patch("/{uid}/review")
def patch(case_id: api.CaseID, uid: str, body: Review):
    valid(uid)
    item = review(api.store, case_id, uid, body.review_status, body.notes)
    if item is None:
        raise HTTPException(404, "Unknown discrepancy")
    return item
