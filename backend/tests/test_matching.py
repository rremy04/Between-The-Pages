import json

from app.config import PROJECT_ROOT
from app.matching import FALLBACK_MOOD, MOODS, MOOD_PROFILES, detect_moods, rank_beverages, target_profile

BEVERAGES = json.loads((PROJECT_ROOT / "data" / "beverages.json").read_text(encoding="utf-8"))


def by_id(beverage_id):
    return next(b for b in BEVERAGES if b["id"] == beverage_id)


def test_detects_gothic_mystery_moods():
    moods = detect_moods("A gothic mystery about a murder and a missing heiress")
    assert "mysterious" in moods
    assert "dark" in moods


def test_keyword_hits_rank_moods():
    moods = detect_moods("A cozy mystery in a small town bakery with a clever detective")
    assert moods[0] == "cozy"
    assert "mysterious" in moods


def test_unknown_text_falls_back_to_calm():
    assert detect_moods("xyzzy plugh") == [FALLBACK_MOOD]


def test_at_most_three_moods():
    text = "love murder magic quest hope thriller garden philosophy cozy"
    assert len(detect_moods(text)) <= 3


def test_target_profile_for_single_mood_is_that_mood_profile():
    assert target_profile(["cozy"]) == MOOD_PROFILES["cozy"]


def test_ranking_is_deterministic_and_sorted():
    moods = ["mysterious", "dark"]
    first = rank_beverages(BEVERAGES, moods)
    second = rank_beverages(BEVERAGES, moods)
    assert [b["id"] for b, _, _ in first] == [b["id"] for b, _, _ in second]
    scores = [score for _, score, _ in first]
    assert scores == sorted(scores, reverse=True)
    assert len(first) == 3


def test_dark_book_prefers_bold_drinks_over_sweet_ones():
    ranked = rank_beverages(BEVERAGES, ["dark", "intellectual"], limit=len(BEVERAGES))
    ids = [b["id"] for b, _, _ in ranked]
    assert ids.index("cold-brew") < ids.index("peppermint-mocha")


def test_shared_moods_only_include_book_moods():
    ranked = rank_beverages(BEVERAGES, ["romantic", "cozy"])
    for bev, _, shared in ranked:
        assert set(shared) <= set(bev["moods"])
        assert set(shared) <= {"romantic", "cozy"}


def test_catalog_uses_only_known_moods():
    for bev in BEVERAGES:
        assert set(bev["moods"]) <= set(MOODS), bev["id"]
