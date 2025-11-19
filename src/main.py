from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles

from src.api.upload import router as upload_router
from src.api.routes import router as product_router
from src.core.session import async_session_maker, close_engine, create_tables
from sqlalchemy import text


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup
    print("Starting up...")
    await create_tables()  # Create tables on startup
    yield
    # Shutdown
    print("Shutting down...")
    await close_engine()  # Close engine on shutdown

app = FastAPI(
    title="Acme",
    description="Upload CSV, Update SKU",
    version="0.1.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/static/index.html")


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    try:
        async with async_session_maker() as session:
            await session.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    return {"status": "ok"}

# Include routers
app.include_router(upload_router)
app.include_router(product_router)

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

