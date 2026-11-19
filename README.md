# Between the Pages

**Every story deserves a sip.**

An independent concept for a book and beverage pairing experience, inspired by Starbucks coffee culture. It is not affiliated with or endorsed by Starbucks.


## What it does

1. **Find a book.** Search Google Books by title or author.
2. **Read its mood.** The book gets up to three mood tags, from keywords in its title, categories and description, or from Claude if an API key is set.
3. **Find the sip.** Each drink in a hand-curated menu has its own moods and a sweetness and intensity profile. The top three matches are ranked.
4. **Explain it.** Each match gets a "Perfect Sip" explanation, written by Claude or by a rule-based template.
5. **Share it.** Save a pairing and get a link to it.

Drinks always come from the curated catalog. The AI never invents one.

## Running it

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # optional: add your keys

cd backend
uvicorn app.main:create_app --factory --reload
```

Open http://127.0.0.1:8000. The API docs are at http://127.0.0.1:8000/docs.

Run the tests from `backend/`:

```bash
pytest
```

### Configuration

| Variable | Required | Purpose |
| --- | --- | --- |
| `GOOGLE_BOOKS_API_KEY` | Recommended | Book search. Works without it at low volume. |
| `ANTHROPIC_API_KEY` | No | Enables AI mood tagging and explanations. Without it, rules are used. |
| `ANTHROPIC_MODEL` | No | Defaults to `claude-haiku-5-5`. |
| `DB_PATH` | No | SQLite file. Defaults to `data/app.db`. |
| `CACHE_TTL_SECONDS` | No | Cache lifetime. Defaults to 86400 (one day). |

## Architecture

```
frontend/            vanilla JS single-page app, served by FastAPI
backend/app/
  main.py            app factory, routes, static mount
  config.py          settings from environment variables
  db.py              SQLite connection and schema
  repository.py      all SQL
  models.py          request and response schemas (Pydantic)
  google_books.py    Google Books client, the only code that knows its JSON shape
  matching.py        mood detection and beverage scoring (pure functions, no I/O)
  ai.py              optional Claude calls, with validation and fallback
  pairing.py         workflow: book -> moods -> ranking -> explanations
backend/tests/       unit tests for matching, API tests with a fake book source
data/beverages.json  curated drink menu (seeded into SQLite on startup)
data/monthly_reads.json
```

### API

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/health` | Status, and whether AI and the Books key are configured |
| GET | `/api/books/search?q=` | Search books (cached) |
| GET | `/api/pairings/{volume_id}` | Moods, top three drinks, explanations (cached) |
| GET | `/api/beverages` | Full drink menu |
| GET | `/api/beverages/{id}` | One drink |
| GET | `/api/monthly-reads` | Curated reads with their featured drink |
| POST | `/api/shares` | Save a pairing (`volume_id`, `beverage_id`, optional `note`) |
| GET | `/api/shares/{id}` | Fetch a saved pairing |

## Key design decisions

- **Rules first, AI second.** The matcher is deterministic and explainable. You can say why a drink won: shared moods, plus how close its sweetness and intensity are to the book's target. The AI is optional. If it fails or returns something invalid, the app falls back to rules.
- **AI has limited authority.** Claude may pick moods only from a fixed list (`MOODS`) and write text about a drink that already exists in the catalog. Its output is validated before use. Book text is passed as data, not instructions.
- **The catalog is hand-curated.** The menu lives in `data/beverages.json`, and the JSON file is the source of truth for the database. Starbucks has no public menu API, so nothing is scraped.
- **Explainable scoring.** Each book mood has a sweetness and intensity profile. A book's target is the weighted average of its moods, and earlier moods count more. A drink scores points for each shared mood, minus its distance from the target profile.
- **Caching.** Search results and full pairings are cached in SQLite, so repeat visits don't call Google or Claude again.
- **Safe rendering.** The frontend builds DOM nodes with `textContent`, never `innerHTML`, so book descriptions can't inject markup.
- **Shares take titles from the source.** When a pairing is saved, the server looks up the book title itself rather than trusting the client.
- **Input validation.** Volume IDs, share IDs and note length are checked at the edge with Pydantic and path patterns.

## Data caveats

- The drink descriptions and ingredient lists in `data/beverages.json` are written from general knowledge of the menu and are marked `"verified": false`. Check each one against starbucks.com before publishing.
- The monthly reads are illustrative picks. The pairing reasoning is mine, not an official Starbucks selection.
- Brews and Books with Ladya (brewsandbookswithladya.com) is a source of inspiration only. Nothing is scraped from it.

## Not yet verified

- The Google Books search was not tested against the live API. The sandbox it was built in has no internet access. Tests use a fake book source. Run a real search once you have a key.
- The AI path is tested only for its fallback. It has not been run against the live Claude API.
