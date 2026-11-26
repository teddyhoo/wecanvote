"""FastAPI application for WeCanVote Virginia."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.routers import voting
from app.services.voting_service import VotingService


class NoCacheStaticMiddleware(BaseHTTPMiddleware):
    """Prevent browser caching of static JS/CSS during development."""
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

BASE_DIR = Path(__file__).resolve().parent.parent
data_dir = BASE_DIR / "data"
static_dir = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: load voting data
    svc = VotingService()
    voting_path = BASE_DIR / "data" / "source" / "virginia-ga-voting-records.json"
    party_path = BASE_DIR / "data" / "legislators-party-lookup.json"
    if voting_path.exists():
        print(f"Loading voting records from {voting_path}...")
        svc.load(str(voting_path), str(party_path))
        print(f"Loaded {len(svc.members)} members, {len(svc.roll_calls)} roll calls, {len(svc.bill_index)} bills")
    else:
        print(f"WARNING: Voting records not found at {voting_path}")
    app.state.voting_svc = svc
    yield


app = FastAPI(title="WeCanVote Virginia", lifespan=lifespan)
app.add_middleware(NoCacheStaticMiddleware)

# API routers
app.include_router(voting.router, prefix="/api/voting", tags=["voting"])


# SPA fallback — serve index.html for the root and non-API/static paths
@app.get("/")
async def root():
    return FileResponse(str(static_dir / "index.html"))


# Mount static files AFTER explicit routes so API routes take precedence
# but mounts are checked after all routes fail, which is correct.
if data_dir.exists():
    app.mount("/data", StaticFiles(directory=str(data_dir)), name="data")
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
