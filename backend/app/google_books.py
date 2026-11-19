"""Thin client for the Google Books volumes API.

Only this module knows the shape of Google's JSON. Everything else works with
BookSummary objects.
"""

from urllib.parse import quote

import httpx

from .models import BookSummary

BASE_URL = "https://www.googleapis.com/books/v1/volumes"


class BooksAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def parse_volume(item: dict) -> BookSummary:
    info = item.get("volumeInfo", {})
    published = info.get("publishedDate") or ""
    thumbnail = (info.get("imageLinks") or {}).get("thumbnail")
    return BookSummary(
        volume_id=item["id"],
        title=info.get("title", "Untitled"),
        authors=info.get("authors", []),
        description=info.get("description", ""),
        categories=info.get("categories", []),
        published_year=published[:4] or None,
        thumbnail=thumbnail.replace("http://", "https://") if thumbnail else None,
    )


class GoogleBooksClient:
    def __init__(self, api_key: str | None, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self._http = httpx.Client(timeout=8.0, transport=transport)

    def _get(self, url: str, params: dict) -> dict:
        if self.api_key:
            params = {**params, "key": self.api_key}
        try:
            response = self._http.get(url, params=params)
        except httpx.HTTPError as exc:
            raise BooksAPIError("Could not reach Google Books") from exc
        if response.status_code == 404:
            raise BooksAPIError("Book not found", status_code=404)
        if response.status_code == 429:
            raise BooksAPIError(
                "Google Books is limiting requests right now. Wait a minute and try again. "
                "Adding a GOOGLE_BOOKS_API_KEY to .env gives a larger quota.",
                status_code=429,
            )
        if response.status_code != 200:
            raise BooksAPIError(f"Google Books returned status {response.status_code}")
        return response.json()

    def search(self, query: str, max_results: int = 10) -> list[BookSummary]:
        data = self._get(BASE_URL, {"q": query, "maxResults": max_results, "printType": "books"})
        return [parse_volume(item) for item in data.get("items", [])]

    def get_volume(self, volume_id: str) -> BookSummary:
        data = self._get(f"{BASE_URL}/{quote(volume_id, safe='')}", {})
        return parse_volume(data)
