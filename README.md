# RuneSprint Quest Generator

A quest generator for tabletop RPG game masters: pick a **theme** and a
**challenge rating (1–4)** and get a fresh, unique dungeon mission in return —
through a small web UI or a JSON REST API. Built for the AidenAI AI/ML
Freshers (0–1) Build round.

Every quest is tailored to its inputs: the theme drives the setting, places,
creatures and rewards; the rating drives the danger. For example, a
`forest` quest at rating 2 always contains *"recover the lost relic"* and
*"level 2 challenges"*.

**No dependencies.** The server uses only the Python standard library, so
there is nothing to `pip install` — `python app.py` just runs (Python 3.9+).

---

## Quick start

```bash
git clone https://github.com/saiganesh4444/runesprint-quest-generator.git
cd runesprint-quest-generator
python app.py
```

Then open <http://localhost:5000> in a browser.

Custom port (or host):

```bash
python app.py --port 8000        # or: PORT=8000 python app.py
python app.py --host 127.0.0.1 --port 5000
```

Run the tests (40 tests, standard-library `unittest`, no pytest needed):

```bash
python -m unittest discover -s tests -v
```

Expected: `Ran 40 tests ... OK`

---

## API reference

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Web UI (quest form + recently generated quests) |
| `/generate-quest` | POST | Generate a quest from `{"theme": ..., "difficulty": ...}` |
| `/last-quests` | GET | JSON array of the **last 4** quest descriptions |
| `/last-quests?format=object` | GET | Same quests as full records (`id`, `theme`, `difficulty`, `created_at`, …) |
| `/api/themes` | GET | Valid themes and challenge ratings |
| `/health` | GET | `{"status": "ok"}` |

Valid themes: `forest`, `ruins`, `dungeon`, `cave`, `mountain`, `village`,
`castle`, `swamp`. Challenge rating (`difficulty`): an integer **1–4**
(a numeric string like `"2"` is also accepted; `challenge_rating` is
accepted as an alias key).

### Generate a quest

```bash
curl -X POST http://localhost:5000/generate-quest \
  -H "Content-Type: application/json" \
  -d '{"theme": "ruins", "difficulty": 1}'
```

Response `200 OK` (quest text varies per call — it is randomly generated):

```json
{
  "quest": "Rumours from the Tomb of the Ninth King speak of a ruins expedition gone wrong: the keeper of the local inn begs your party for help after animated statues scattered the clues wide. Your mission is to recover the lost relic hidden in the Tomb of the Ninth King — a gentle beginner trial, fit for a first outing featuring level 1 challenges, where a rival party is already racing toward the same prize. Bring back proof of success and claim a ring that hums near hidden doors as your payment.",
  "description": "<same quest text>",
  "quest_description": "<same quest text>",
  "theme": "ruins",
  "difficulty": 1,
  "challenge_rating": 1,
  "level": 1,
  "id": 1
}
```

The quest is available under `quest`, `description` and `quest_description`
so clients written against any of the usual field names find it.

### Get the last 4 quests

```bash
curl http://localhost:5000/last-quests
```

Response `200 OK` — a bare JSON array of the last 4 quest descriptions,
oldest to newest (fewer if fewer have been generated; exactly 4 once at
least 4 exist):

```json
["<quest 1 text>", "<quest 2 text>", "<quest 3 text>", "<quest 4 text>"]
```

### Errors

Invalid input never crashes the server. It returns `400` with a message
that says *what* is wrong:

```bash
# Invalid theme and rating
curl -i -X POST http://localhost:5000/generate-quest \
  -H "Content-Type: application/json" \
  -d '{"theme": "unknown", "difficulty": 5}'
```
```
HTTP/1.1 400 Bad Request
{"error": "invalid inputs: theme is invalid (must be one of: forest, ruins, dungeon, cave, mountain, village, castle, swamp); difficulty is invalid (must be between 1 and 4).", "message": "...", "errors": ["theme is invalid (...)", "difficulty is invalid (...)"]}
```

```bash
# Empty theme and rating
curl -i -X POST http://localhost:5000/generate-quest \
  -H "Content-Type: application/json" \
  -d '{"theme": "", "difficulty": ""}'
```
```
HTTP/1.1 400 Bad Request
{"error": "both fields are required: theme and difficulty must not be empty.", "message": "...", "errors": ["theme is required and must not be empty", "difficulty is required and must not be empty"]}
```

Single missing field → e.g. `"difficulty is required and must not be empty."`
Malformed JSON / empty body → the same `400` "both fields are required"
response. Unknown routes → `404` JSON. Wrong method on a known route →
`405` JSON.

### Windows PowerShell

PowerShell mangles the double quotes in curl examples, so use
`Invoke-RestMethod` instead:

```powershell
Invoke-RestMethod -Uri http://localhost:5000/generate-quest -Method Post `
  -ContentType 'application/json' -Body '{"theme":"ruins","difficulty":1}'

Invoke-RestMethod -Uri http://localhost:5000/last-quests
```

(The `curl` examples above work in macOS/Linux terminals, WSL and Git Bash.)

---

## Using the generator as a Python function

The HTTP layer is a thin wrapper; the logic is importable directly:

```python
from quest_generator import generate_quest, validate_quest_input

print(generate_quest("forest", 2))
# ... Your mission is to recover the lost relic ... featuring
# level 2 challenges ...

validate_quest_input({"theme": " Forest ", "difficulty": "2"})
# {'theme': 'forest', 'difficulty': 2}   (cleaned/normalised)
```

`generate_quest(theme, difficulty)` raises `QuestValidationError` (a
`ValueError`) with a user-friendly message for empty or invalid input.
Pass an explicit `random.Random(seed)` as `rng=` for reproducible output
in tests.

---

## Requirement checklist

| Brief requirement | Where it lives | Verified by |
|---|---|---|
| Quest function: theme + rating (1–4) → unique quest; `forest`/2 contains "recover the lost relic" + "level 2 challenges" | `quest_generator.generate_quest` / `QuestGenerator` | `test_forest_level_2_contains_required_phrases`, uniqueness tests |
| `POST /generate-quest` returns a quest for the inputs (`ruins`/1) | `app.RuneSprintRequestHandler._generate_quest` | `test_post_ruins_level_1_returns_relevant_quest` |
| Validation: theme ∈ predefined set, rating 1–4, else `400` (`unknown`/5) | `quest_generator.validate_quest_input` | `test_unknown_theme_and_rating_5_returns_400_invalid` |
| In-memory store; `GET /last-quests` returns last 4 | `store.QuestStore`, `/_serve_last_quests` | `test_last_quests_returns_last_4_after_generating_4` |
| Empty inputs → friendly `400`, no crash (`""`/`""`) | `validate_quest_input` (emptiness checked first) | `test_empty_theme_and_difficulty_returns_400_both_required`, malformed-JSON tests |
| README with setup, run steps, example requests/responses | this file | — |
| Demo video walkthrough | [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) (timed script for recording) | — |

Run everything yourself with `python -m unittest discover -s tests -v`
— the API tests start a real server on an ephemeral port and exercise
the exact checked cases above over HTTP.

---

## How it works

```
Browser / curl ──► app.py (routing, JSON, status codes)
                      │
                      ├─► quest_generator.validate_quest_input()   (rules)
                      ├─► quest_generator.QuestGenerator           (unique quests)
                      └─► store.QuestStore                         (in-memory list)
templates/index.html ──► served at GET / (vanilla JS fetch() calls)
```

| File | Responsibility |
|---|---|
| `quest_generator.py` | Theme vocabulary, quest templates, input validation, unique generation. **No web code**, so it is trivially unit-testable and reusable. |
| `store.py` | Thread-safe in-memory list of generated quests; `last(4)` returns the last 4 descriptions. |
| `app.py` | Stdlib `ThreadingHTTPServer`: routes, JSON parsing, `400/404/405/413/500` handling, security headers. Re-exports `generate_quest` for convenience. |
| `templates/index.html` | The game-master UI: theme/rating form, quest display, recent-quests list, API error surfacing. |
| `tests/` | `test_generator.py` (pure logic) and `test_api.py` (real HTTP against an ephemeral-port server). |

### Key decisions

- **Standard library only, no Flask/pip.** The reviewer's machine only
  needs Python itself; `python app.py` cannot fail on a missing package.
  The transport layer is ~330 lines and the logic is framework-free, so
  swapping in Flask later would mean rewriting only `app.py`.
- **Emptiness is checked before validity.** `""` is both "empty" and
  "not a valid theme". The brief requires the friendlier message for the
  `""`/`""` case ("both fields are required"), so that check runs first;
  genuinely invalid values (`unknown`, `5`) get "invalid inputs: …"
  listing *every* problem at once.
- **Required phrases are structural, not lucky.** Every quest template
  embeds "recover the lost relic" and `level {rating} challenges`, so the
  checked substrings are guaranteed for every theme/rating — variety
  comes from the randomised place, NPC, challenge, twist and reward
  around them (8 themes × places × opponents × twists × rewards).
- **Uniqueness is guaranteed, not hoped for.** `QuestGenerator` remembers
  every quest it has handed out and re-rolls on a collision; the
  module-level `generate_quest()` does the same unless you pass your own
  seeded `rng` (then it is a pure function of that RNG, for testing).
- **`/last-quests` returns a bare JSON array** of strings, matching the
  brief's wording ("returns a list of the last 4 quest descriptions").
  `?format=object` additionally returns full records for clients that
  want ids/timestamps.
- **Forgiving types, strict values.** Theme matching is
  case-insensitive and whitespace-trimmed; `"2"` is accepted as rating 2.
  But `True` is rejected as a rating (Python's `bool` is a subclass of
  `int` — a classic silent bug), as are `2.5`, `0`, `5` and non-numeric
  strings.
- **Thread-safe by design.** `ThreadingHTTPServer` serves requests on
  threads, so the store and generator use locks; visitors can generate
  quests concurrently without corrupting the history.

### Edge cases handled

Empty/missing/whitespace theme or rating · both fields empty · unknown
theme · rating `0`, `5`, negative, float, boolean, text · non-string
theme · non-JSON or empty request body · non-object JSON · oversized
body (`413`) · trailing-slash paths · unknown routes (`404`) · wrong
method (`405`) · server errors return a generic `500` JSON (no
tracebacks leaked to clients).

### Security notes

Request bodies are capped at 16 KB. Responses carry
`X-Content-Type-Options: nosniff`. The UI inserts quest text with
`textContent`, never `innerHTML`, so a generated quest can never inject
markup. There is deliberately **no authentication, database or external
API call**: quests are generated locally from templates, history lives
in memory and resets on restart — right-sized for this brief's scope.

---

## Demo video

A timed recording script (what to show and say, minute by minute,
including the code walkthrough) is in
[`DEMO_SCRIPT.md`](DEMO_SCRIPT.md). Summary: start the server, run the
tests, demo the UI, then the three API checks (`ruins`/1, `unknown`/5,
`""`/`""`, last-4), then walk through `quest_generator.py` and `app.py`.

## AI usage

- **Tools used:** Muse Ember (via OpenCode) for the initial scaffold, and Google Antigravity for code audit, refactoring, test expansion, UI polish, and live browser/API verification.
- **What they touched:**
  - *Muse Ember:* initial versions of `quest_generator.py`, `store.py`, `app.py`, `templates/index.html`, `tests/`, and `README.md`.
  - *Google Antigravity:* deduplicating difficulty-alias resolution and unique-generation helpers in `quest_generator.py`, expanding `tests/` from 34 to 40 cases, adding "Surprise me" and "Copy quest" actions to `templates/index.html`, and verifying the live app and API.
- **What I verified or changed afterwards:**
  - Ran the full suite (`python -m unittest discover -s tests -v`, 40 tests) and a live-server smoke test reproducing every "How it's checked" case over real HTTP; all pass.
  - Caught and fixed grammar bugs in generated quests (`"a a dangerous trial"` and singular/plural verb agreement `"now haunt"` → `"recently blocked"`) and consistent proper-noun capitalization (`"Iron Crypts"`).
  - Discovered that the curl examples break under Windows PowerShell quoting; added the tested `Invoke-RestMethod` equivalents to this README after verifying them against the running server.
  - The runtime app itself makes **no AI/LLM calls** — generation is local template/random logic, so it works offline with no API keys.

## Limitations & future work

History is in-memory (lost on restart) and shared by all visitors —
a database and per-user sessions would be the next step, as would
authentication, rate limiting, and an optional LLM paraphrase pass if
richer prose were wanted. The current design isolates those changes
nicely: persistence belongs in `store.QuestStore`, prose in
`quest_generator.py`, transport in `app.py`.
