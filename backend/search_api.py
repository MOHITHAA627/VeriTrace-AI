from fastapi import APIRouter, HTTPException

from . import api
from .embeddings import MissingIndex, RetrievalError
from .ranking import Hit, Search
from .retrieval import Engine

router = APIRouter(prefix="/api/cases", tags=["Retrieval"])
engine = Engine(api.store)


def run(action, *args):
    try:
        return action(*args)
    except MissingIndex as exc:
        raise HTTPException(409, str(exc)) from exc
    except RetrievalError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post("/{case_id}/index")
def index(case_id: api.CaseID):
    return run(engine.status, case_id, True)


@router.get("/{case_id}/index-status")
def index_status(case_id: api.CaseID):
    return run(engine.status, case_id)


@router.post("/{case_id}/search", response_model=list[Hit])
def search(case_id: api.CaseID, request: Search):
    return run(engine.search, case_id, request)
