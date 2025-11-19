from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles

from src.api.upload import router as upload_router
from src.api.routes import router as product_router
from src.core.session import create_tables, close_engine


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

@app.get("/")
async def root():
    return {"message": "Hello World"}

# Include routers
app.include_router(upload_router)
app.include_router(product_router)

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

