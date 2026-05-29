from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routers.dashboard import router as dashboard_router
from routers.upload import router as upload_router
from routers.vendor_intelligence import router as vendor_intelligence_router
from services.data_simulator import ingest_simulated_market_data

logger = logging.getLogger(__name__)


@asynccontextmanager
async def app_lifespan(_: FastAPI):
    init_db()
    try:
        ingest_simulated_market_data(days=120, source="simulated_startup_seed")
    except Exception:
        logger.exception("Failed to seed simulated market prices on startup.")
    yield

app = FastAPI(
    title="AI Vendor Decision Intelligence API",
    version="2.0.0",
    description="Backend API for vendor stock analytics, supplier decisions, and price intelligence.",
    lifespan=app_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://0.0.0.0:8080",
        "http://[::1]:8080",
    ],
    allow_origin_regex=(
        r"^https?://("
        r"localhost"
        r"|127\.0\.0\.1"
        r"|0\.0\.0\.0"
        r"|\[::1\]"
        r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
        r"|192\.168\.\d{1,3}\.\d{1,3}"
        r")(:\d+)?$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(upload_router)
app.include_router(dashboard_router)
app.include_router(vendor_intelligence_router)
