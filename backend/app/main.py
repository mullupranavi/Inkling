"""FastAPI entrypoint.  uvicorn app.main:app --reload"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, bot, community, companies, learn, me, stories
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.jobs.scheduler import start_scheduler, stop_scheduler

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    if settings.environment == "production" and settings.jwt_secret.startswith("dev-only"):
        raise RuntimeError("Set JWT_SECRET to a long random value before running in production.")
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="Inkling API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["*"],
                   allow_headers=["*"])

app.include_router(stories.router)
app.include_router(auth.router)
app.include_router(me.router)
app.include_router(learn.router)
app.include_router(companies.router)
app.include_router(community.router)
app.include_router(bot.router)
app.include_router(admin.router)


@app.get("/health", tags=["meta"])
def health():
    return {"ok": True, "llm": "configured" if settings.llm_enabled else "offline mode"}
