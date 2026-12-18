"""HTTP integration tests against a real server on an ephemeral port.

These mirror the "How it's checked" cases from the brief one-for-one.
Run with:  python -m unittest discover -s tests -v
"""

import http.client
import json
import threading
import unittest

from app import create_server


class TestRuneSprintAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(host="127.0.0.1", port=0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    # -- helpers ----------------------------------------------------------

    def request(self, method, path, body=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {}
        data = raw
        if body is not None:
            data = json.dumps(body)
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=headers)
        response = conn.getresponse()
        text = response.read().decode("utf-8")
        conn.close()
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = text
        return response.status, parsed, text

    def generate(self, theme, difficulty):
        status, data, _ = self.request(
            "POST", "/generate-quest", {"theme": theme, "difficulty": difficulty}
        )
        self.assertEqual(status, 200, data)
        return data

    # -- the checked cases from the brief ---------------------------------

    def test_post_ruins_level_1_returns_relevant_quest(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", {"theme": "ruins", "difficulty": 1}
        )
        self.assertEqual(status, 200)
        quest = data["quest"]
        self.assertIn("ruins", quest)
        self.assertIn("level 1 challenges", quest)
        self.assertIn("recover the lost relic", quest)
        self.assertEqual(data["theme"], "ruins")
        self.assertEqual(data["difficulty"], 1)
        self.assertEqual(data["description"], quest)

    def test_post_forest_level_2_contains_required_phrases(self):
        data = self.generate("forest", 2)
        self.assertIn("recover the lost relic", data["quest"])
        self.assertIn("level 2 challenges", data["quest"])

    def test_unknown_theme_and_rating_5_returns_400_invalid(self):
        status, data, text = self.request(
            "POST", "/generate-quest", {"theme": "unknown", "difficulty": 5}
        )
        self.assertEqual(status, 400)
        self.assertIn("invalid", text.lower())
        self.assertIn("invalid inputs", data["error"])

    def test_empty_theme_and_difficulty_returns_400_both_required(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", {"theme": "", "difficulty": ""}
        )
        self.assertEqual(status, 400)
        self.assertIn("both fields are required", data["error"])

    def test_last_quests_returns_last_4_after_generating_4(self):
        generated = [
            self.generate(theme, rating)["quest"]
            for theme, rating in [
                ("forest", 1),
                ("ruins", 2),
                ("cave", 3),
                ("swamp", 4),
            ]
        ]
        status, data, _ = self.request("GET", "/last-quests")
        self.assertEqual(status, 200)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 4)
        self.assertEqual(data, generated)

    # -- supporting behaviour ----------------------------------------------

    def test_health(self):
        status, data, _ = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")

    def test_themes_endpoint_lists_valid_options(self):
        status, data, _ = self.request("GET", "/api/themes")
        self.assertEqual(status, 200)
        self.assertIn("forest", data["themes"])
        self.assertIn("ruins", data["themes"])
        self.assertEqual(data["difficulties"], [1, 2, 3, 4])

    def test_ui_is_served_at_root(self):
        status, _, text = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("RuneSprint", text)
        self.assertIn('id="quest-form"', text)
        self.assertIn('id="theme"', text)

    def test_missing_single_field_is_a_friendly_400(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", {"theme": "forest"}
        )
        self.assertEqual(status, 400)
        self.assertIn("difficulty is required", data["error"])

    def test_malformed_json_is_400_not_a_crash(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", raw="{not json"
        )
        self.assertEqual(status, 400)
        self.assertIn("both fields are required", data["error"])

    def test_empty_body_is_400_not_a_crash(self):
        status, data, _ = self.request("POST", "/generate-quest", raw="")
        self.assertEqual(status, 400)
        self.assertIn("both fields are required", data["error"])

    def test_theme_matching_is_case_insensitive(self):
        data = self.generate("FoReSt", 2)
        self.assertEqual(data["theme"], "forest")

    def test_difficulty_may_arrive_as_a_string(self):
        data = self.generate("cave", "3")
        self.assertEqual(data["difficulty"], 3)

    def test_last_quests_object_format(self):
        status, data, _ = self.request("GET", "/last-quests?format=object")
        self.assertEqual(status, 200)
        self.assertLessEqual(len(data["last_quests"]), 4)
        if data["last_quests"]:
            self.assertIn("quest", data["last_quests"][0])

    def test_unknown_route_is_404_json(self):
        status, data, _ = self.request("GET", "/no-such-quest")
        self.assertEqual(status, 404)
        self.assertIn("not found", data["error"])

    def test_get_on_generate_quest_is_405(self):
        status, _, _ = self.request("GET", "/generate-quest")
        self.assertEqual(status, 405)

    def test_generated_quests_via_api_are_unique(self):
        quests = {self.generate("dungeon", 2)["quest"] for _ in range(6)}
        self.assertEqual(len(quests), 6)

    def test_last_quests_caps_at_4_when_more_than_4_generated(self):
        generated = [
            self.generate("castle", rating)["quest"] for rating in (1, 2, 3, 4, 2)
        ]
        status, data, _ = self.request("GET", "/last-quests")
        self.assertEqual(status, 200)
        self.assertEqual(len(data), 4)
        self.assertEqual(data, generated[-4:])

    def test_non_object_json_returns_400(self):
        status, data, _ = self.request("POST", "/generate-quest", body=["forest", 2])
        self.assertEqual(status, 400)
        self.assertIn("both fields are required", data["error"])

    def test_oversized_body_returns_413(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", raw='{"theme": "' + ("a" * 20000) + '"}'
        )
        self.assertEqual(status, 413)
        self.assertIn("too large", data["error"])

    def test_challenge_rating_alias_in_api_body(self):
        status, data, _ = self.request(
            "POST", "/generate-quest", {"theme": "mountain", "challenge_rating": 4}
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["difficulty"], 4)
        self.assertIn("level 4 challenges", data["quest"])


if __name__ == "__main__":
    unittest.main()
