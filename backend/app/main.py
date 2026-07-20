from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging, logger
from app.middleware.rate_limit import RateLimitMiddleware
from app.routers import auth, chat, documents, stats, users

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("{} starting up in {} mode", settings.app_name, settings.app_env)
    yield
    logger.info("{} shutting down", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description=(
        "Agent IA RAG d'entreprise — recherche sémantique et conversationnelle "
        "sur une base documentaire privée, propulsé par Claude."
    ),
    version="1.0.0",
    contact={"name": "Ceiba", "email": "support@ceiba.local"},
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, requests_per_minute=120)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health", tags=["Health"], summary="Liveness/readiness probe")
def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "environment": settings.app_env}


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(users.router, prefix=API_PREFIX)
app.include_router(documents.router, prefix=API_PREFIX)
app.include_router(chat.router, prefix=API_PREFIX)
app.include_router(stats.router, prefix=API_PREFIX)
