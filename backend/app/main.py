import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

logging.basicConfig(level=logging.INFO)
from fastapi.middleware.cors import CORSMiddleware

from app.db.pool import init_pool, close_pool
from app.routers import athlete, strava, coach


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    yield
    await close_pool()


app = FastAPI(title="Artificial Runner", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(athlete.router, prefix="/api/athlete", tags=["athlete"])
app.include_router(strava.router, prefix="/api/strava", tags=["strava"])
app.include_router(coach.router, prefix="/api/coach", tags=["coach"])


@app.get("/health")
async def health():
    return {"status": "ok"}
