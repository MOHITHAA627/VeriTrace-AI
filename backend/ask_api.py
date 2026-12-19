from fastapi import APIRouter, HTTPException

from . import api, llm, rag, search_api, citations

router = APIRouter(prefix="/api", tags=["Evidence assistant"])


@router.get("/llm/status")
def status():
    try:
        cfg = llm.Settings.load()
    except llm.Failure as exc:
        return {"configured": False, "detail": exc.detail}
    return {"configured": True, "provider": cfg.provider, "model": cfg.model,
            "timeout_seconds": cfg.timeout, "max_output_tokens": cfg.tokens}


@router.post("/cases/{case_id}/ask", response_model=rag.Answer)
def ask(case_id: api.CaseID, request: rag.Ask):
    try:
        return rag.ask(search_api.engine, case_id, request, llm.Settings.load())
    except llm.Failure as exc:
        raise HTTPException(exc.code, exc.detail) from None


def lookup(case, uid):
    if len(uid) != 32 or any(ch not in "0123456789abcdef" for ch in uid):
        raise HTTPException(422,"Invalid query ID")
    try:
        report = citations.history(search_api.engine.store, case, uid)
    except llm.Failure as exc:
        raise HTTPException(exc.code, exc.detail) from None
    if not report:
        raise HTTPException(404,"No validation record for this case and query")
    return report


@router.get("/cases/{case_id}/queries/{query_id}/validation")
def validation_record(case_id: api.CaseID, query_id: str):
    return lookup(case_id,query_id)


@router.get("/cases/{case_id}/queries/{query_id}/citations")
def citation_record(case_id: api.CaseID, query_id: str):
    data = lookup(case_id,query_id)
    return {key:data.get(key,[]) for key in ("case_id","query_id","valid_citations","invalid_citations")}
