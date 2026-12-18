"""Core quest-generation logic for RuneSprint (no web framework code here).

This module is deliberately framework-free so the rules can be unit-tested
and reused by the HTTP layer in ``app.py`` (and by any future CLI/UI).

Public API
----------
generate_quest(theme, difficulty)
    Return a unique quest description string.
validate_quest_input(payload)
    Validate a dict like ``{"theme": "forest", "difficulty": 2}`` and return
    a cleaned ``{"theme": str, "difficulty": int}`` dict, or raise
    :class:`QuestValidationError` with a user-friendly message.
QuestGenerator
    Small class wrapper that guarantees no repeated quest in one session.
"""

from __future__ import annotations

import random
import threading
from typing import Any

__all__ = [
    "VALID_THEMES",
    "THEME_DATA",
    "QuestValidationError",
    "validate_quest_input",
    "generate_quest",
    "QuestGenerator",
    "reset_generated_quests",
]

# ---------------------------------------------------------------------------
# Vocabulary: every theme gets its own places, inhabitants and rewards so
# quests for different themes feel different, not just re-labelled.
# ---------------------------------------------------------------------------

THEME_DATA: dict[str, dict[str, list[str]]] = {
    "forest": {
        "places": [
            "the Whispering Pine Forest",
            "the Elderwood",
            "Fern Hollow",
            "the Mossgate Woods",
            "Thornbriar Forest",
            "the Sunpetal Grove",
        ],
        "challenges": [
            "thorn wolves",
            "mischievous trail sprites",
            "a territorial owlbear",
            "poison-ivy treants",
            "bandits hiding under the canopy",
        ],
        "rewards": [
            "a cloak woven from moonpetal silk",
            "a seed that glows when danger is near",
            "the grateful druids' healing draught",
            "a bow carved from elderwood",
        ],
    },
    "ruins": {
        "places": [
            "the Shattered Ruins of Ael-Kar",
            "the Sunken Temple Steps",
            "the Broken Observatory",
            "the Tomb of the Ninth King",
            "the Flooded Archives",
            "the Ruined Spire of Vey",
        ],
        "challenges": [
            "restless tomb guardians",
            "trap-laden crumbling halls",
            "animated statues",
            "dust wraiths",
            "a cursed gatekeeper construct",
        ],
        "rewards": [
            "a keystone inscribed with an old command word",
            "a map to a sealed vault",
            "an ancient-star chart",
            "a ring that hums near hidden doors",
        ],
    },
    "dungeon": {
        "places": [
            "the Underkeep Dungeon",
            "the Flooded Cells",
            "the Iron Crypts",
            "the Mawbelow",
            "the Emberdeep Vaults",
            "the Rat King's Warren",
        ],
        "challenges": [
            "goblin tunnel-runners",
            "a chained ogre jailer",
            "bladed pendulum traps",
            "skeletons that reassemble",
            "a gelatinous custodian",
        ],
        "rewards": [
            "a masterwork lockpick set",
            "a lantern that never goes out",
            "the warden's iron signet",
            "a sack of unmarked keys",
        ],
    },
    "cave": {
        "places": [
            "the Howling Cave",
            "Crystalvein Caverns",
            "the Dripstone Maze",
            "Gloomwater Cave",
            "the Emberglow Caverns",
            "the Bat Cathedral",
        ],
        "challenges": [
            "cave bats the size of eagles",
            "a blinding crystal golem",
            "underground flash floods",
            "troglodyte ambushers",
            "a sleeping stonewyrm",
        ],
        "rewards": [
            "a pouch of cave pearls",
            "goggles that see in total darkness",
            "a crystal chime that repels beasts",
            "a flask of liquid starlight",
        ],
    },
    "mountain": {
        "places": [
            "the Shattered Peaks",
            "Widow's Spyre",
            "the Avalanche Pass",
            "Cloudrest Summit",
            "the Goat King's Crag",
            "Stormhold Ridge",
        ],
        "challenges": [
            "ice harpies",
            "a white dragon's brood-guards",
            "treacherous rockfalls",
            "mountain giants demanding tribute",
            "a blizzard that scrambles the path",
        ],
        "rewards": [
            "a talisman of warm winds",
            "dragon-scale gloves",
            "a horn that clears storm clouds",
            "a prospectors' claim deed",
        ],
    },
    "village": {
        "places": [
            "the village of Millbrook",
            "the fishing hamlet of Saltmarra",
            "the market town of Dunhollow",
            "the border village of Kerrow",
            "the orchard village of Pella",
        ],
        "challenges": [
            "a well-haunting water spirit",
            "saboteurs at the harvest festival",
            "a plague of clockwork scarecrows",
            "smugglers using the cellars",
            "a mayor hiding a dark secret",
        ],
        "rewards": [
            "the village bell's silver clapper",
            "a lifetime of free meals and beds",
            "a festival banner blessed by the elders",
            "a deed to the old mill",
        ],
    },
    "castle": {
        "places": [
            "Castle Emberfall",
            "the besieged keep of Highmoor",
            "the Glass Castle",
            "Castle Thornwall",
            "the drowned fortress of Aveline",
        ],
        "challenges": [
            "courtly poisoners",
            "armoured mirror-knights",
            "a dragon negotiating from the throne room",
            "haunted portrait guards",
            "a traitorous quartermaster",
        ],
        "rewards": [
            "a royal charter stamped in wax",
            "the court jester's master key",
            "a banner that rallies nearby guards",
            "an audience with the regent",
        ],
    },
    "swamp": {
        "places": [
            "the Murkfen Swamp",
            "Bogmother's Fen",
            "the Sunken Boardwalk",
            "the Leechwood Marsh",
            "the Firefly Mire",
        ],
        "challenges": [
            "will-o'-wisps luring travellers off-path",
            "a shambling bog brute",
            "quicksand pools",
            "venomous marsh snakes",
            "a hag trading in secrets",
        ],
        "rewards": [
            "a vial of swamp-fire tonic",
            "boots that never sink",
            "a hag's favour, owed once",
            "a jar of ever-burning fireflies",
        ],
    },
}

VALID_THEMES: tuple[str, ...] = tuple(THEME_DATA.keys())

NPCS: tuple[str, ...] = (
    "a nervous scout",
    "the village elder",
    "a travelling cartographer",
    "a retired adventurer",
    "a wide-eyed apprentice",
    "a cloaked informant",
    "the keeper of the local inn",
)

TWISTS: tuple[str, ...] = (
    "the way in is guarded by a riddle-lock that changes its answer each dawn",
    "a rival party is already racing toward the same prize",
    "the map is split into three fragments held by three different keepers",
    "the prize can only be carried by someone who learns its true name first",
    "every shortcut through the area is watched by something that never sleeps",
    "the only safe path floods and drains with the tides of a nearby lake",
    "a friendly creature offers help — for a price the party must agree on first",
)

# Difficulty flavour, indexed by cleaned rating 1..4.
DIFFICULTY_FLAVOUR: dict[int, str] = {
    1: "a gentle beginner trial, fit for a first outing",
    2: "a dangerous trial that will test a growing party",
    3: "a perilous trial for seasoned adventurers",
    4: "an epic, deadly trial that only legends survive",
}

OPENERS: tuple[str, ...] = (
    "Rumours from {place} speak of a {theme} expedition gone wrong: {npc} begs "
    "your party for help after {challenge} scattered the clues wide.",
    "In {place}, {npc} has a problem only brave travellers can solve — after "
    "{challenge} struck, a {theme} trail long thought safe has closed.",
    "Word reaches the party from {place}: {challenge} recently blocked a {theme} "
    "path, and {npc} is offering a reward for anyone bold enough to clear it.",
    "A weather-beaten notice in {place} warns of {challenge} near a {theme} "
    "landmark; {npc} asks your party to investigate before more are lost.",
    "Travellers reaching {place} tell of {challenge} on a {theme} trail, and "
    "{npc} wants the road reopened before the next caravan passes.",
    "It started quietly near {place}: {challenge} appeared on the {theme} path, "
    "and now {npc} is asking the party to see it through.",
)

# Optional colour between the opener and the mission ("" = leave it out).
DETAILS: tuple[str, ...] = (
    "Travellers say the paths around {place} change after dark, so keep a light handy.",
    "Ask around {place} first — the locals know which trails to avoid.",
    "Nobody agrees on exactly where in {place} the trouble started.",
    "The weather in these {theme} lands has been bad all week, which complicates the hunt.",
    "",
)

MISSION_TEMPLATES: tuple[str, ...] = (
    "Your mission is to recover the lost relic hidden in {place}",
    "The party must recover the lost relic hidden in {place}",
    "Brave {place} and recover the lost relic hidden there",
)

CLOSERS: tuple[str, ...] = (
    "Bring back proof of success and claim {reward} as your payment.",
    "Return safely with {reward} waiting as the promised reward.",
    "Succeed, and {reward} is yours — plus the gratitude of {place}.",
    "Whoever clears the way can keep {reward} — no questions asked.",
    "The reward waiting at the end is {reward}.",
)


class QuestValidationError(ValueError):
    """Raised for bad user input; ``str(exc)`` is safe to show to users."""

    def __init__(self, message: str, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.errors = errors or [message]


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _coerce_difficulty(value: Any) -> int | None:
    """Return an int rating, or None if the value cannot be a rating."""
    # bool is a subclass of int in Python; True must not sneak in as "1".
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            try:
                number = float(text)
            except ValueError:
                return None
            return int(number) if number.is_integer() else None
    return None


def validate_quest_input(payload: Any) -> dict[str, Any]:
    """Validate raw input and return ``{"theme": str, "difficulty": int}``.

    Accepts ``difficulty`` or its alias ``challenge_rating`` for the rating.
    Themes are case-insensitive and surrounding whitespace is ignored.

    Raises:
        QuestValidationError: with a message that distinguishes the three
            cases the API must report: both fields empty, one field empty,
            and invalid values.
    """
    if not isinstance(payload, dict):
        raise QuestValidationError(
            "both fields are required: theme and difficulty must be "
            "provided in a JSON object.",
            errors=[
                "theme is required and must not be empty",
                "difficulty is required and must not be empty",
            ],
        )

    theme_raw = payload.get("theme")
    if "difficulty" in payload:
        difficulty_raw = payload.get("difficulty")
    elif "challenge_rating" in payload:
        difficulty_raw = payload.get("challenge_rating")
    else:
        difficulty_raw = None

    theme_empty = _is_empty(theme_raw)
    difficulty_empty = _is_empty(difficulty_raw)

    # 1) Emptiness first: "" is simultaneously "empty" and "not a valid
    #    theme", and the brief requires the friendlier "required" message.
    if theme_empty and difficulty_empty:
        raise QuestValidationError(
            "both fields are required: theme and difficulty must not be empty.",
            errors=[
                "theme is required and must not be empty",
                "difficulty is required and must not be empty",
            ],
        )
    if theme_empty:
        raise QuestValidationError(
            "theme is required and must not be empty.",
            errors=["theme is required and must not be empty"],
        )
    if difficulty_empty:
        raise QuestValidationError(
            "difficulty is required and must not be empty.",
            errors=["difficulty is required and must not be empty"],
        )

    # 2) Validity: collect every problem so the user can fix them in one pass.
    errors: list[str] = []
    cleaned_theme: str | None = None
    if not isinstance(theme_raw, str):
        errors.append(
            f"theme is invalid (must be one of: {', '.join(VALID_THEMES)})"
        )
    else:
        cleaned_theme = theme_raw.strip().lower()
        if cleaned_theme not in THEME_DATA:
            errors.append(
                f"theme is invalid (must be one of: {', '.join(VALID_THEMES)})"
            )
            cleaned_theme = None

    cleaned_difficulty = _coerce_difficulty(difficulty_raw)
    if cleaned_difficulty is None or not 1 <= cleaned_difficulty <= 4:
        errors.append("difficulty is invalid (must be between 1 and 4)")
        cleaned_difficulty = None

    if errors:
        raise QuestValidationError(
            "invalid inputs: " + "; ".join(errors) + ".",
            errors=errors,
        )

    # Both values are valid here, so the Nones above are unreachable.
    assert cleaned_theme is not None and cleaned_difficulty is not None
    return {"theme": cleaned_theme, "difficulty": cleaned_difficulty}


def _build_once(theme: str, difficulty: int, rng: random.Random) -> str:
    data = THEME_DATA[theme]
    place = rng.choice(data["places"])
    sentences = [
        rng.choice(OPENERS).format(
            place=place,
            theme=theme,
            npc=rng.choice(NPCS),
            challenge=rng.choice(data["challenges"]),
        )
    ]
    detail = rng.choice(DETAILS)
    if detail:
        sentences.append(detail.format(place=place, theme=theme))
    sentences.append(
        rng.choice(MISSION_TEMPLATES).format(place=place)
        + f" — {DIFFICULTY_FLAVOUR[difficulty]} featuring level {difficulty} "
        f"challenges, where {rng.choice(TWISTS)}."
    )
    sentences.append(
        rng.choice(CLOSERS).format(
            place=place, reward=rng.choice(data["rewards"])
        )
    )
    return " ".join(sentences)


# Session-wide memory for the module-level convenience function, so repeated
# calls in one process do not hand back the identical quest.
_seen: set[str] = set()
_seen_lock = threading.Lock()


def reset_generated_quests() -> None:
    """Forget quests already handed out by :func:`generate_quest`."""
    with _seen_lock:
        _seen.clear()


def _resolve_difficulty(difficulty: Any, challenge_rating: Any) -> Any:
    """Return the rating from whichever of the two names was supplied."""
    return difficulty if difficulty is not None else challenge_rating


def _generate_unique(
    theme: str,
    difficulty: int,
    rng: random.Random,
    seen: set[str],
    lock: threading.Lock,
) -> str:
    """Build a quest and re-roll on collision against ``seen``."""
    quest = ""
    for _ in range(50):
        quest = _build_once(theme, difficulty, rng)
        with lock:
            if quest not in seen:
                seen.add(quest)
                return quest
    return quest  # pragma: no cover - combination space is very large


def generate_quest(
    theme: Any,
    difficulty: Any = None,
    *,
    challenge_rating: Any = None,
    rng: random.Random | None = None,
) -> str:
    """Generate a unique quest description for ``theme`` at ``difficulty``.

    Args:
        theme: one of :data:`VALID_THEMES` (case-insensitive).
        difficulty: challenge rating, 1-4. ``challenge_rating`` may be
            passed by keyword instead.
        rng: optional ``random.Random`` for reproducible output in tests.
            When supplied, generation is a pure function of that RNG;
            when omitted, a session-wide memory guarantees no repeats.

    Returns:
        A quest description containing the theme, the phrase
        "recover the lost relic" and "level <difficulty> challenges".

    Raises:
        QuestValidationError: for empty or invalid inputs.
    """
    difficulty = _resolve_difficulty(difficulty, challenge_rating)
    cleaned = validate_quest_input({"theme": theme, "difficulty": difficulty})
    theme = cleaned["theme"]
    difficulty = cleaned["difficulty"]

    # Deterministic mode (caller supplied an RNG): a pure function of the RNG.
    if rng is not None:
        return _build_once(theme, difficulty, rng)

    return _generate_unique(
        theme, difficulty, random.Random(), _seen, _seen_lock
    )


class QuestGenerator:
    """Stateful generator guaranteeing no repeated quest within a session."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self._seen: set[str] = set()
        self._lock = threading.Lock()

    def generate(
        self,
        theme: Any,
        difficulty: Any = None,
        *,
        challenge_rating: Any = None,
    ) -> str:
        """Return a quest not previously returned by this instance."""
        resolved = _resolve_difficulty(difficulty, challenge_rating)
        cleaned = validate_quest_input({"theme": theme, "difficulty": resolved})
        return _generate_unique(
            cleaned["theme"],
            cleaned["difficulty"],
            self._rng,
            self._seen,
            self._lock,
        )

    # Alias matching the module-level function name.
    generate_quest = generate

    def reset(self) -> None:
        with self._lock:
            self._seen.clear()
