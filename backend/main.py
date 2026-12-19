from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import JSONResponse

from .api import router
from .search_api import router as retrieval_router
from .store import ManifestError

app = FastAPI(title="VeriTrace AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

app.include_router(router)
app.include_router(retrieval_router)


@app.exception_handler(ManifestError)
async def invalid_manifest(request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc)})
