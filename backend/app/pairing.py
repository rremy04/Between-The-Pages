"""Pairing workflow: book -> moods -> ranked beverages -> explanations.

Results are cached per book, so repeat visits don't re-call Google or Claude.
"""

from .ai import AIService
from .db import Database
from .google_books import GoogleBooksClient
from .matching import clean_text, detect_moods, rank_beverages
from . import repository as repo


def rules_explanation(title: str, beverage: dict, shared_moods: list[str]) -> str:
    if shared_moods:
        fit = f"Its {', '.join(shared_moods)} character matches the tone of {title}."
    else:
        fit = f"Its overall profile suits the tone of {title}."
    return (
        f"{beverage['name']} is served {beverage['temperature']}, with sweetness "
        f"{beverage['sweetness']}/5 and intensity {beverage['intensity']}/5. {fit}"
    )


class PairingService:
    def __init__(self, db: Database, books: GoogleBooksClient, ai: AIService,
                 cache_ttl_seconds: int, custom_drinks: list[dict]):
        self.db = db
        self.books = books
        self.ai = ai
        self.ttl = cache_ttl_seconds
        self.custom_drinks = custom_drinks

    def pair(self, volume_id: str) -> dict:
        cache_key = f"pairing:{volume_id}"
        cached = repo.cache_get(self.db, cache_key, self.ttl)
        if cached is not None:
            return cached

        book = self.books.get_volume(volume_id)
        description = clean_text(book.description)

        moods, source = None, "rules"
        if self.ai.enabled:
            moods = self.ai.classify_moods(book.title, ", ".join(book.authors), description)
            if moods:
                source = "ai"
        if not moods:
            moods = detect_moods(f"{book.title} {' '.join(book.categories)} {description}")

        beverages = repo.list_beverages(self.db) + self.custom_drinks
        recommendations = []
        for beverage, score, shared in rank_beverages(beverages, moods):
            explanation = None
            if self.ai.enabled:
                explanation = self.ai.explain_pairing(book.title, beverage, shared)
            recommendations.append({
                "beverage": beverage,
                "score": score,
                "shared_moods": shared,
                "explanation": explanation or rules_explanation(book.title, beverage, shared),
            })

        result = {
            "book": book.model_dump(),
            "analysis": {"moods": moods, "source": source},
            "recommendations": recommendations,
        }
        repo.cache_set(self.db, cache_key, result)
        return result
