"""Rule-based mood detection and beverage ranking.

Everything here is deterministic and explainable:

1. A book gets up to three mood tags, ranked by how many keywords hit.
2. Each mood has a target (sweetness, intensity) profile on a 1-5 scale.
3. A book's target profile is the weighted average of its moods' profiles.
4. A beverage scores points for each mood it shares with the book (earlier
   book moods count more), minus how far its sweetness and intensity are from
   the book's target.

The AI layer may pick the moods instead, but it can only choose from MOODS,
and the beverage ranking stays here.
"""

import re

MOODS = [
    "cozy", "dark", "mysterious", "romantic", "adventurous",
    "fantastical", "intellectual", "uplifting", "energetic", "calm",
]

# (sweetness, intensity), each 1-5
MOOD_PROFILES = {
    "cozy": (4, 2),
    "dark": (1, 5),
    "mysterious": (2, 4),
    "romantic": (4, 2),
    "adventurous": (2, 4),
    "fantastical": (3, 3),
    "intellectual": (2, 3),
    "uplifting": (3, 2),
    "energetic": (3, 4),
    "calm": (2, 1),
}

# Keywords are matched as word prefixes, so "murder" also matches "murderer".
MOOD_KEYWORDS = {
    "cozy": ["cozy", "cosy", "small town", "village", "bakery", "bookshop", "comfort", "friendship", "family"],
    "dark": ["murder", "death", "grief", "horror", "dark", "violence", "war", "crime", "killer", "haunt", "ghost", "despair"],
    "mysterious": ["mystery", "detective", "clue", "secret", "investigat", "suspect", "whodunit", "disappear", "gothic"],
    "romantic": ["love", "romance", "romantic", "courtship", "passion", "wedding", "heart", "desire"],
    "adventurous": ["adventure", "quest", "journey", "expedition", "survival", "voyage", "escape", "explor"],
    "fantastical": ["magic", "fantasy", "dragon", "wizard", "witch", "enchant", "kingdom", "myth", "fairy"],
    "intellectual": ["philosophy", "history", "science", "essay", "memoir", "economic", "biography", "theory", "nonfiction"],
    "uplifting": ["hope", "inspir", "self-help", "growth", "motivat", "happiness", "joy", "healing", "resilience"],
    "energetic": ["thriller", "action", "fast-paced", "chase", "rebel", "race", "heist"],
    "calm": ["gentle", "quiet", "slow", "mindful", "nature", "meditat", "peaceful", "garden"],
}

FALLBACK_MOOD = "calm"
WEIGHTS = (1.0, 0.7, 0.5)  # weight of the 1st, 2nd and 3rd book mood


def clean_text(text: str) -> str:
    """Strip HTML tags, which Google Books descriptions often contain."""
    return re.sub(r"<[^>]+>", " ", text or "")


def detect_moods(text: str) -> list[str]:
    lowered = text.lower()
    hits: dict[str, int] = {}
    for mood, words in MOOD_KEYWORDS.items():
        count = sum(1 for word in words if re.search(rf"\b{re.escape(word)}", lowered))
        if count:
            hits[mood] = count
    ranked = sorted(hits, key=lambda m: (-hits[m], MOODS.index(m)))
    return ranked[:3] or [FALLBACK_MOOD]


def target_profile(moods: list[str]) -> tuple[float, float]:
    weights = WEIGHTS[: len(moods)]
    total = sum(weights)
    sweetness = sum(w * MOOD_PROFILES[m][0] for w, m in zip(weights, moods)) / total
    intensity = sum(w * MOOD_PROFILES[m][1] for w, m in zip(weights, moods)) / total
    return sweetness, intensity


def score_beverage(beverage: dict, moods: list[str]) -> tuple[float, list[str]]:
    weight_by_mood = {m: WEIGHTS[i] for i, m in enumerate(moods)}
    shared = [m for m in moods if m in beverage["moods"]]
    mood_points = sum(weight_by_mood[m] for m in shared) * 10
    target_sweetness, target_intensity = target_profile(moods)
    distance = (
        abs(beverage["sweetness"] - target_sweetness)
        + abs(beverage["intensity"] - target_intensity)
    )
    return round(mood_points - distance, 2), shared


def rank_beverages(beverages: list[dict], moods: list[str], limit: int = 3) -> list[tuple[dict, float, list[str]]]:
    scored = []
    for beverage in beverages:
        score, shared = score_beverage(beverage, moods)
        scored.append((score, beverage["name"], beverage, shared))
    scored.sort(key=lambda row: (-row[0], row[1]))  # ties broken by name for stable output
    return [(bev, score, shared) for score, _, bev, shared in scored[:limit]]
