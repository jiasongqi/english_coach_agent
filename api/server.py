"""FastAPI server — REST API + WebSocket for the English Coach frontend.

Usage:
    python -m api.server              # default :8000
    python -m api.server --port 3000  # custom port
"""

import argparse
import logging
import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure project root is on sys.path so agents/, adaptive/, models/ etc. are importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api.routes.scene import router as scene_router
from api.routes.progress import router as progress_router
from api.routes.user import router as user_router
from api.routes.daily_tasks import router as daily_tasks_router
from api.routes.streak import router as streak_router
from api.routes.xp import router as xp_router
from api.routes.achievements import router as achievements_router
from api.routes.mistake_book import router as mistake_book_router
from api.ws_handler import handle_practice_ws

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="English Coach API", version="2.0.0")

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# REST routes
app.include_router(scene_router)
app.include_router(progress_router)
app.include_router(user_router)
app.include_router(daily_tasks_router)
app.include_router(streak_router)
app.include_router(xp_router)
app.include_router(achievements_router)
app.include_router(mistake_book_router)

# WebSocket route — matches frontend wsClient.ts: `${WS_URL}/ws/practice`
@app.websocket("/ws/practice")
async def ws_practice(websocket):
    await handle_practice_ws(websocket)


# Health check
@app.get("/api/health")
def health():
    return {"status": "ok", "version": "2.0.0"}


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="English Coach API Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()

    logger.info("Starting English Coach API on %s:%d", args.host, args.port)
    uvicorn.run(app, host=args.host, port=args.port)
