from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import JSONResponse

from .api import router
from .investigation_api import router as investigation_router
from .contradiction_api import router as conflict_router
from .ask_api import router as ask_router
from .search_api import router as retrieval_router
from .store import ManifestError

app = FastAPI(title="VeriTrace AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST", "PATCH"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

app.include_router(router)
app.include_router(investigation_router)
app.include_router(retrieval_router)
app.include_router(ask_router)
app.include_router(conflict_router)


@app.exception_handler(ManifestError)
async def invalid_manifest(request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc)})
