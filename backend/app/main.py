"""FastAPI app factory.

Run from the backend/ folder:
    uvicorn app.main:create_app --factory --reload
"""

import json

from fastapi import FastAPI, HTTPException, Query
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import repository as repo
from .ai import AIService
from .config import Settings, get_settings
from .customize import build_custom_drinks, load_modifiers
from .db import Database
from .google_books import BooksAPIError, GoogleBooksClient
from .models import (
    VOLUME_ID_PATTERN,
    Beverage,
    BookSummary,
    MonthlyRead,
    PairingResponse,
    Share,
    ShareCreate,
)
from .pairing import PairingService


def create_app(
    settings: Settings | None = None,
    books: GoogleBooksClient | None = None,
    ai: AIService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    db = Database(settings.db_path)
    repo.seed_beverages(db, settings.data_dir / "beverages.json")
    monthly_items = json.loads((settings.data_dir / "monthly_reads.json").read_text(encoding="utf-8"))

    books = books or GoogleBooksClient(settings.google_books_api_key)
    ai = ai or AIService(settings.anthropic_api_key, settings.anthropic_model)
    modifiers = load_modifiers(settings.data_dir / "modifiers.json")
    presets = json.loads((settings.data_dir / "custom_drinks.json").read_text(encoding="utf-8"))
    custom_drinks = build_custom_drinks(repo.list_beverages(db), modifiers, presets)
    pairing = PairingService(db, books, ai, settings.cache_ttl_seconds, custom_drinks)

    app = FastAPI(title="Between the Pages", version="0.1.0")

    @app.exception_handler(BooksAPIError)
    async def handle_books_error(_request, exc: BooksAPIError):
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "ai_enabled": ai.enabled,
            "books_api_key_configured": bool(settings.google_books_api_key),
        }

    @app.get("/api/books/search", response_model=list[BookSummary])
    def search_books(q: str = Query(min_length=2, max_length=200)):
        query = q.strip()
        cache_key = f"search:{query.lower()}"
        cached = repo.cache_get(db, cache_key, settings.cache_ttl_seconds)
        if cached is not None:
            return cached
        results = [book.model_dump() for book in books.search(query)]
        repo.cache_set(db, cache_key, results)
        return results

    @app.get("/api/pairings/{volume_id}", response_model=PairingResponse)
    def get_pairing(volume_id: str = PathParam(pattern=VOLUME_ID_PATTERN)):
        return pairing.pair(volume_id)

    @app.get("/api/beverages", response_model=list[Beverage])
    def list_beverages():
        return repo.list_beverages(db)

    @app.get("/api/custom-drinks", response_model=list[Beverage])
    def list_custom_drinks():
        return custom_drinks

    @app.get("/api/beverages/{beverage_id}", response_model=Beverage)
    def get_beverage(beverage_id: str):
        beverage = repo.get_beverage(db, beverage_id)
        if beverage is None:
            raise HTTPException(status_code=404, detail="Beverage not found")
        return beverage

    @app.get("/api/monthly-reads", response_model=list[MonthlyRead])
    def monthly_reads():
        reads = []
        for item in monthly_items:
            beverage = repo.get_beverage(db, item["beverage_id"])
            if beverage is not None:
                reads.append({**item, "beverage": beverage})
        return reads

    @app.post("/api/shares", response_model=Share, status_code=201)
    def create_share(body: ShareCreate):
        beverage = repo.get_beverage(db, body.beverage_id)
        if beverage is None:
            raise HTTPException(status_code=404, detail="Beverage not found")
        book = books.get_volume(body.volume_id)  # take the title from the source, not the client
        share_id = repo.create_share(db, book.volume_id, book.title, beverage["id"], body.note)
        return repo.get_share(db, share_id)

    @app.get("/api/shares/{share_id}", response_model=Share)
    def get_share(share_id: str = PathParam(pattern=r"^[a-f0-9]{32}$")):
        share = repo.get_share(db, share_id)
        if share is None:
            raise HTTPException(status_code=404, detail="Share not found")
        return share

    # Mounted last so /api routes take precedence. Serves the static frontend at "/".
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app
