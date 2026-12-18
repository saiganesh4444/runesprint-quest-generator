"""Unit tests for the pure quest-generation logic (no HTTP involved).

Run with:  python -m unittest discover -s tests -v
"""

import random
import unittest

from quest_generator import (
    VALID_THEMES,
    QuestGenerator,
    QuestValidationError,
    generate_quest,
    reset_generated_quests,
    validate_quest_input,
)
from store import QuestStore


class TestGenerateQuest(unittest.TestCase):
    def setUp(self):
        reset_generated_quests()

    def test_forest_level_2_contains_required_phrases(self):
        """The exact checked case from the brief."""
        quest = generate_quest("forest", 2)
        self.assertIn("recover the lost relic", quest)
        self.assertIn("level 2 challenges", quest)
        self.assertIn("forest", quest)

    def test_every_theme_and_rating_is_relevant(self):
        for theme in VALID_THEMES:
            for rating in (1, 2, 3, 4):
                with self.subTest(theme=theme, rating=rating):
                    quest = generate_quest(theme, rating)
                    self.assertIn(theme, quest)
                    self.assertIn("recover the lost relic", quest)
                    self.assertIn(f"level {rating} challenges", quest)

    def test_generated_quests_are_unique(self):
        quests = {generate_quest("forest", 2) for _ in range(25)}
        self.assertEqual(len(quests), 25)

    def test_generator_class_never_repeats_itself(self):
        generator = QuestGenerator()
        quests = {generator.generate("ruins", 1) for _ in range(20)}
        self.assertEqual(len(quests), 20)

    def test_seeded_rng_is_reproducible(self):
        first = generate_quest("cave", 3, rng=random.Random(7))
        second = generate_quest("cave", 3, rng=random.Random(7))
        self.assertEqual(first, second)

    def test_theme_case_and_whitespace_are_normalised(self):
        quest = generate_quest("  FOREST ", "2")
        self.assertIn("level 2 challenges", quest)

    def test_challenge_rating_keyword_alias(self):
        quest = generate_quest("swamp", challenge_rating=4)
        self.assertIn("level 4 challenges", quest)

    def test_generator_class_supports_rating_aliases_and_rejects_unknown_kwargs(self):
        generator = QuestGenerator()
        quest = generator.generate("mountain", rating=3)
        self.assertIn("level 3 challenges", quest)
        with self.assertRaises(TypeError):
            generator.generate("forest", 2, unknown_arg=True)


class TestQuestStore(unittest.TestCase):
    def test_last_returns_at_most_4_oldest_to_newest(self):
        store = QuestStore()
        self.assertEqual(store.last(4), [])
        for idx in range(1, 7):
            store.add("forest", 1, f"Quest {idx}")
        self.assertEqual(len(store), 6)
        self.assertEqual(store.last(4), ["Quest 3", "Quest 4", "Quest 5", "Quest 6"])
        self.assertEqual(store.last(0), [])


class TestValidation(unittest.TestCase):
    def test_both_fields_empty(self):
        with self.assertRaises(QuestValidationError) as ctx:
            validate_quest_input({"theme": "", "difficulty": ""})
        self.assertIn("both fields are required", str(ctx.exception))
        self.assertEqual(len(ctx.exception.errors), 2)

    def test_missing_payload_is_both_fields_required(self):
        with self.assertRaises(QuestValidationError) as ctx:
            validate_quest_input(None)
        self.assertIn("both fields are required", str(ctx.exception))

    def test_only_theme_empty(self):
        with self.assertRaises(QuestValidationError) as ctx:
            validate_quest_input({"theme": "   ", "difficulty": 2})
        self.assertIn("theme is required", str(ctx.exception))

    def test_only_difficulty_empty(self):
        with self.assertRaises(QuestValidationError) as ctx:
            validate_quest_input({"theme": "forest", "difficulty": None})
        self.assertIn("difficulty is required", str(ctx.exception))

    def test_unknown_theme_and_out_of_range_rating(self):
        """The exact invalid-input case from the brief."""
        with self.assertRaises(QuestValidationError) as ctx:
            validate_quest_input({"theme": "unknown", "difficulty": 5})
        message = str(ctx.exception)
        self.assertIn("invalid", message)
        self.assertIn("theme is invalid", message)
        self.assertIn("difficulty is invalid", message)

    def test_rating_out_of_range_variants(self):
        for bad in (0, 5, -1, "abc", 2.5, True):
            with self.subTest(bad=bad):
                with self.assertRaises(QuestValidationError):
                    validate_quest_input({"theme": "forest", "difficulty": bad})

    def test_non_string_theme_is_invalid_not_a_crash(self):
        with self.assertRaises(QuestValidationError):
            validate_quest_input({"theme": 123, "difficulty": 2})

    def test_valid_input_is_cleaned(self):
        cleaned = validate_quest_input({"theme": " Ruins ", "difficulty": "1"})
        self.assertEqual(cleaned, {"theme": "ruins", "difficulty": 1})

    def test_challenge_rating_alias_in_payload(self):
        cleaned = validate_quest_input({"theme": "cave", "challenge_rating": 3})
        self.assertEqual(cleaned, {"theme": "cave", "difficulty": 3})

    def test_generate_quest_validates_too(self):
        with self.assertRaises(QuestValidationError):
            generate_quest("", "")
        with self.assertRaises(QuestValidationError):
            generate_quest("unknown", 5)


if __name__ == "__main__":
    unittest.main()
