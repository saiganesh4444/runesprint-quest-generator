# Demo video script (target: 7–8 minutes, webcam on throughout)

Record your screen running the app **and** your webcam picture-in-picture.
Before recording: fresh terminal, start from a clean state, close
notifications, enlarge fonts, and have these commands ready to paste.

## 0:00–0:40 — Intro

Say who you are and what you built:

> "Hi, I'm Sai Ganesh. I built the RuneSprint Quest Generator for the
> AidenAI Build round: a game master picks a theme and a challenge
> rating from 1 to 4 and gets a fresh, unique dungeon quest — through
> this web UI, or through a small JSON API. I'll demo every requirement,
> then walk through key code."

Show the repo file tree briefly (`quest_generator.py`, `store.py`,
`app.py`, `templates/index.html`, `tests/`).

## 0:40–1:40 — Run it + prove correctness with tests

```bash
python app.py
```

Open http://localhost:5000 — point at the "forge online" indicator.
In a second terminal run the tests and narrate:

```bash
python -m unittest discover -s tests -v
```

> "40 tests, all passing, no pytest or pip installs needed — the app
> is Python standard library only, so `python app.py` runs anywhere.
> The API tests start a real server and replay the exact checked cases
> from the brief."

## 1:40–3:10 — UI walkthrough

Generate a `ruins` quest at rating 1, then `forest` at rating 2.

Say:

> "Every quest is tailored: the theme picks the setting, places,
> creatures and rewards — this ruins quest mentions a rival party
> racing you to the prize. And every quest is built around the
> brief's required phrases: 'recover the lost relic' and
> 'level 2 challenges' — look, here in the forest quest. Clicking
> generate again gives a different quest every time — generation
> remembers what it's handed out, so repeats can't happen."

Generate 2 more so the "Recently forged quests" list fills up.
Point out the list always shows the last 4.

## 3:10–4:40 — API checks from the brief

Restart the server first (`Ctrl+C`, `python app.py`) so `/last-quests`
starts empty — this makes the last-4 check unambiguous. Then, in a
terminal (curl on bash/Git Bash, `Invoke-RestMethod` on PowerShell —
commands are in the README):

1. `POST /generate-quest {"theme":"ruins","difficulty":1}` → 200,
   quest mentions ruins + level 1 challenges.
2. `POST /generate-quest {"theme":"unknown","difficulty":5}` → 400:
   "invalid inputs: theme is invalid… difficulty is invalid…"
3. `POST /generate-quest {"theme":"","difficulty":""}` → 400:
   "both fields are required…" — emphasise: no crash, friendly message.
4. Generate 4 quests total, then `GET /last-quests` → JSON array of
   exactly those 4 descriptions.

## 4:40–6:40 — Code walkthrough (the main work)

Open `quest_generator.py`:

- `THEME_DATA`: 8 themes, each with its own places, challenges, rewards.
- `validate_quest_input` (highlight this): emptiness is checked
  *before* validity — `""` is both empty and an invalid theme, and the
  brief wants the friendlier "both fields are required" message.
  Invalid values collect *every* problem into one message. Mention
  the `bool` guard: in Python `True` is an `int`, so it's explicitly
  rejected as a rating.
- `_resolve_difficulty` / `_generate_unique`: shared helpers used by both
  `generate_quest()` and `QuestGenerator.generate()` to avoid duplicate
  validation or collision-retry logic.
- `_build_once`: the template — opener + the two guaranteed phrases
  ("recover the lost relic", `level {n} challenges`, which is why those
  checks can never fail by luck) + a random twist and reward.
- `QuestGenerator`: remembers handed-out quests; re-rolls on collision
  → uniqueness guarantee. A seeded `rng=` makes it deterministic
  for tests.

Open `store.py` briefly: thread-safe in-memory list, `last(4)` slices
the tail. Open `app.py`: routing only — parse JSON, call validation,
call the generator, store, respond. Errors: 400 validation, 404, 405,
413 body cap, generic 500 (no tracebacks to clients).

## 6:40–7:20 — Close

> "To wrap up: requirements covered and test-proven; validation and
> edge cases — empty, malformed JSON, out-of-range — all return
> friendly 400s; history lives in a thread-safe in-memory store.
> One honest limitation: history resets on restart — by design for
> this scope, and `QuestStore` is the one place I'd swap in a database.
> I used an AI coding assistant for a first draft, then verified
> everything with the test suite and live curl checks — one grammar
> bug and a Windows quoting issue came out of that verification and
> are fixed/documented in the README's AI-usage section. Thanks
> for watching."

## If they ask you about a decision (short honest answers)

- **Why no Flask?** One less thing to install for the reviewer;
  `python app.py` runs anywhere. The logic is separate from transport,
  so I could swap the server later without touching generation.
- **Why check empty before invalid?** `""` is both empty and not a
  valid theme. The brief wants the friendlier “both fields are
  required” message for that case, so emptiness is checked first.
- **How do you guarantee required phrases / uniqueness?** The phrases
  are built into the mission sentence itself, and the generator
  remembers handed-out quests and re-rolls on a repeat.
- **Limitations?** History is in-memory and shared (resets on
  restart), no auth — fine for this scope; `QuestStore` is where a
  database would go.
- **AI usage?** Disclosed in the README: AI tools helped draft and
  later audit/expand the code; I verified it with the test suite and
  live API checks and fixed the bugs that turned up.

## Recording checklist

- [ ] Webcam on and visible the whole time (brief requires it)
- [ ] Under 10 minutes and 250 MB (OBS or similar; 720p is plenty)
- [ ] Fresh server start before the `/last-quests` sequence
- [ ] Terminal font large; commands pasted, not typed live
- [ ] Test command actually runs and shows `OK`
- [ ] File name/title in the upload mentions RuneSprint + your name
