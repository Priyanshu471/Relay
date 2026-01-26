"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from contextlib import asynccontextmanager

from database import init_db
from routers import auth, session, webhook

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
# Silence noisy loggers
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    # Startup
    logger.info("🚀 Starting Continuity Chat API...")
    logger.info("📊 Initializing database...")
    init_db()
    logger.info("✅ Database initialized")
    
    # Initialize Telegram bot
    logger.info("🤖 Initializing Telegram bot...")
    from routers.webhook import initialize_bot
    await initialize_bot()
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down Continuity Chat API...")
    from routers.webhook import shutdown_bot
    await shutdown_bot()


# Create FastAPI app
app = FastAPI(
    title="Continuity Chat API",
    description="Headless AI Coding Agent controlled via Telegram",
    version="0.1.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(session.router)
app.include_router(webhook.router)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Continuity Chat - Proxy Agent is Online",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "continuity-chat-api"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
