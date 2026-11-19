import pytest
from fastapi.testclient import TestClient

from app.ai import AIService
from app.config import PROJECT_ROOT, Settings
from app.google_books import BooksAPIError
from app.main import create_app
from app.models import BookSummary

COZY_MYSTERY = BookSummary(
    volume_id="cozy123abc",
    title="Murder at the Bakery",
    authors=["A. Writer"],
    description="<p>A cozy mystery in a small town bakery with a clever detective.</p>",
    categories=["Fiction"],
    published_year="2020",
)


class FakeBooks:
    def search(self, query, max_results=10):
        return [COZY_MYSTERY]

    def get_volume(self, volume_id):
        if volume_id == "cozy123abc":
            return COZY_MYSTERY
        raise BooksAPIError("Book not found", status_code=404)


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        db_path=tmp_path / "test.db",
        data_dir=PROJECT_ROOT / "data",
        frontend_dir=PROJECT_ROOT / "frontend",
        google_books_api_key=None,
        anthropic_api_key=None,
        anthropic_model="unused",
        cache_ttl_seconds=3600,
    )
    app = create_app(settings=settings, books=FakeBooks(), ai=AIService(None, "unused"))
    with TestClient(app) as test_client:
        yield test_client


def test_health_reports_ai_disabled_without_key(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["ai_enabled"] is False


def test_search_returns_books(client):
    results = client.get("/api/books/search", params={"q": "murder bakery"}).json()
    assert results[0]["volume_id"] == "cozy123abc"
    assert results[0]["title"] == "Murder at the Bakery"


def test_search_rejects_short_query(client):
    assert client.get("/api/books/search", params={"q": "a"}).status_code == 422


def test_pairing_uses_rules_and_returns_three_real_drinks(client):
    body = client.get("/api/pairings/cozy123abc").json()
    assert body["analysis"]["source"] == "rules"
    assert "cozy" in body["analysis"]["moods"]
    assert "mysterious" in body["analysis"]["moods"]
    assert len(body["recommendations"]) == 3

    menu = client.get("/api/beverages").json()
    menu_ids = {b["id"] for b in menu}
    menu_names = {b["name"] for b in menu}
    for rec in body["recommendations"]:
        beverage = rec["beverage"]
        if beverage["kind"] == "menu":
            assert beverage["id"] in menu_ids
        else:
            # Custom drinks must be built from a real menu drink.
            assert beverage["based_on"] in menu_names
            assert beverage["customizations"]
        assert rec["explanation"]


def test_pairing_for_unknown_book_is_404(client):
    assert client.get("/api/pairings/missing999").status_code == 404


def test_pairing_rejects_malformed_volume_id(client):
    assert client.get("/api/pairings/bad%20id!!").status_code == 422


def test_beverages_list_and_detail(client):
    beverages = client.get("/api/beverages").json()
    assert len(beverages) == 14
    first = client.get(f"/api/beverages/{beverages[0]['id']}").json()
    assert first["id"] == beverages[0]["id"]
    assert client.get("/api/beverages/does-not-exist").status_code == 404


def test_monthly_reads_include_featured_drink(client):
    reads = client.get("/api/monthly-reads").json()
    assert len(reads) == 3
    assert all(read["beverage"]["name"] for read in reads)


def test_share_round_trip(client):
    beverage_id = client.get("/api/beverages").json()[0]["id"]
    created = client.post("/api/shares", json={
        "volume_id": "cozy123abc", "beverage_id": beverage_id, "note": "Perfect for a rainy day",
    })
    assert created.status_code == 201
    share = created.json()
    assert share["book_title"] == "Murder at the Bakery"  # taken from the source, not the client

    fetched = client.get(f"/api/shares/{share['id']}").json()
    assert fetched["beverage"]["id"] == beverage_id
    assert fetched["note"] == "Perfect for a rainy day"


def test_share_with_unknown_beverage_is_404(client):
    response = client.post("/api/shares", json={"volume_id": "cozy123abc", "beverage_id": "nope"})
    assert response.status_code == 404


def test_share_note_is_length_limited(client):
    beverage_id = client.get("/api/beverages").json()[0]["id"]
    response = client.post("/api/shares", json={
        "volume_id": "cozy123abc", "beverage_id": beverage_id, "note": "x" * 281,
    })
    assert response.status_code == 422


def test_google_rate_limit_is_reported_as_429():
    import httpx

    from app.google_books import GoogleBooksClient

    def limited(request):
        return httpx.Response(429, json={"error": {"code": 429}})

    books = GoogleBooksClient(None, transport=httpx.MockTransport(limited))
    with pytest.raises(BooksAPIError) as excinfo:
        books.search("dune")
    assert excinfo.value.status_code == 429
    assert "limiting" in str(excinfo.value)


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Between the Pages" in response.text
