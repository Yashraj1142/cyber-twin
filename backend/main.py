from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1.router import router as api_router
from backend.api.v1.agent_runs import router as agent_runs_router
from backend.api.v1.agent_runs import websocket_router as agent_websocket_router
from backend.services.integration_loader import register_integrations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    register_integrations()
    yield

app = FastAPI(title="CYBER-TWIN API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(api_router, prefix="/api/v1")
app.include_router(agent_runs_router, prefix="/api/v1")
app.include_router(agent_websocket_router)


@app.get("/health")
def health():
    return {"status": "ok"}
