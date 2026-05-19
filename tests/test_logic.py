"""
tests/test_logic.py
--------------------
Unit tests for Cyber-Steppe Runner.
Covers: physics, database CRUD, weather API, and collision detection.

Run with:
    python -m unittest tests/test_logic.py -v
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Make sure the project root is on sys.path so imports work from any CWD
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils import database as db_module
from utils.api_weather import apply_weather_effects, get_weather

# ---------------------------------------------------------------------------
# Helper – load settings.json for physics tests
# ---------------------------------------------------------------------------
_SETTINGS_PATH = PROJECT_ROOT / "data" / "settings.json"

def _load_settings() -> dict:
    with open(_SETTINGS_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ===========================================================================
# Collision helper (used by TestCollision)
# ===========================================================================

def check_collision(rect1: dict, rect2: dict) -> bool:
    """
    AABB collision detection for two axis-aligned rectangles.

    Args:
        rect1: Dict with keys x, y, w, h  (top-left origin).
        rect2: Dict with keys x, y, w, h.

    Returns:
        True when the rectangles overlap or touch on a boundary.
    """
    return (
        rect1["x"] <= rect2["x"] + rect2["w"]
        and rect1["x"] + rect1["w"] >= rect2["x"]
        and rect1["y"] <= rect2["y"] + rect2["h"]
        and rect1["y"] + rect1["h"] >= rect2["y"]
    )


# ===========================================================================
# TestPhysics
# ===========================================================================

class TestPhysics(unittest.TestCase):
    """Validates that physics constants in settings.json are sane."""

    def setUp(self) -> None:
        self.settings = _load_settings()

    def test_jump_force_negative(self) -> None:
        """jump_force must be negative (upward impulse)."""
        self.assertLess(
            self.settings["jump_force"],
            0,
            "jump_force should be negative so the player moves upward",
        )

    def test_gravity_positive(self) -> None:
        """gravity must be positive (pulls player down)."""
        self.assertGreater(
            self.settings["gravity"],
            0,
            "gravity should be positive",
        )

    def test_max_speed_greater_than_base(self) -> None:
        """max_speed must exceed base_speed."""
        self.assertGreater(
            self.settings["max_speed"],
            self.settings["base_speed"],
        )

    def test_player_lands_on_ground(self) -> None:
        """
        Simulates a jump: after enough physics iterations the player's y
        position must reach or exceed ground_y (i.e. land).
        """
        settings = self.settings
        ground_y = settings["ground_y"]
        player_height = 60
        gravity = settings["gravity"]
        jump_force = settings["jump_force"]

        y = ground_y - player_height
        vel_y: float = jump_force  # initial upward impulse

        landed = False
        for _ in range(500):
            vel_y += gravity
            y += vel_y
            if y >= ground_y - player_height:
                y = ground_y - player_height
                landed = True
                break

        self.assertTrue(landed, "Player should land back on the ground after a jump")

    def test_speed_does_not_exceed_max(self) -> None:
        """Applying speed_increment many times must never exceed max_speed."""
        settings = self.settings
        speed = float(settings["base_speed"])
        max_speed = float(settings["max_speed"])
        increment = float(settings["speed_increment"])

        for _ in range(100_000):
            speed = min(speed + increment, max_speed)

        self.assertLessEqual(
            speed,
            max_speed,
            "Speed should never exceed max_speed",
        )


# ===========================================================================
# TestDatabase
# ===========================================================================

class TestDatabase(unittest.TestCase):
    """Tests for utils.database using an isolated temporary database."""

    def setUp(self) -> None:
        """Create a temp directory and point db_module.DB_PATH at it."""
        self.tmp_dir = tempfile.mkdtemp()
        self._orig_db_path = db_module.DB_PATH
        db_module.DB_PATH = Path(self.tmp_dir) / "test_scores.db"
        db_module.init_db()

    def tearDown(self) -> None:
        """Restore the original DB path and clean up the temp directory."""
        db_module.DB_PATH = self._orig_db_path
        # Remove temp files
        import shutil
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_save_and_retrieve_score(self) -> None:
        """A saved score should be retrievable via get_top_scores."""
        db_module.save_score("Alice", 500, 250.0, "Clear")
        results = db_module.get_top_scores()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["nickname"], "Alice")
        self.assertEqual(results[0]["score"], 500)

    def test_top_scores_ordering(self) -> None:
        """Top scores should be returned in descending order by score."""
        db_module.save_score("Alice", 100, 50.0, "Clear")
        db_module.save_score("Bob", 300, 150.0, "Rain")
        db_module.save_score("Carol", 200, 100.0, "Snow")

        results = db_module.get_top_scores()
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_save_score_returns_bool(self) -> None:
        """save_score should return True on successful insert."""
        result = db_module.save_score("Dave", 42, 21.0, "Clear")
        self.assertIsInstance(result, bool)
        self.assertTrue(result)

    def test_empty_db_returns_empty_list(self) -> None:
        """get_top_scores on an empty DB should return []."""
        results = db_module.get_top_scores()
        self.assertEqual(results, [])

    def test_player_history_filters_by_nickname(self) -> None:
        """get_player_history should only return records for the requested nick."""
        db_module.save_score("Eve", 111, 55.0, "Clear")
        db_module.save_score("Frank", 222, 111.0, "Rain")
        history = db_module.get_player_history("Eve")
        self.assertTrue(all(r["nickname"] == "Eve" for r in history))
        self.assertEqual(len(history), 1)


# ===========================================================================
# TestWeatherAPI
# ===========================================================================

class TestWeatherAPI(unittest.TestCase):
    """Tests for utils.api_weather – network calls are mocked out."""

    # ------------------------------------------------------------------
    # get_weather – error path tests
    # ------------------------------------------------------------------

    @patch("utils.api_weather.requests.get")
    def test_returns_default_on_connection_error(self, mock_get: MagicMock) -> None:
        """ConnectionError must trigger the fallback / default weather dict."""
        mock_get.side_effect = __import__("requests").exceptions.ConnectionError(
            "no network"
        )
        result = get_weather("Astana", "fake_key")
        self.assertTrue(result["is_default"])
        self.assertEqual(result["condition"], "Clear")

    @patch("utils.api_weather.requests.get")
    def test_returns_default_on_timeout(self, mock_get: MagicMock) -> None:
        """Timeout must trigger the fallback / default weather dict."""
        mock_get.side_effect = __import__("requests").exceptions.Timeout(
            "timed out"
        )
        result = get_weather("Astana", "fake_key")
        self.assertTrue(result["is_default"])

    # ------------------------------------------------------------------
    # apply_weather_effects – speed modifier tests
    # ------------------------------------------------------------------

    def _base_settings(self) -> dict:
        return {
            "gravity": 0.8,
            "jump_force": -15,
            "base_speed": 5.0,
            "max_speed": 20.0,
            "speed_increment": 0.002,
        }

    def test_rain_reduces_speed(self) -> None:
        """Rain weather should reduce base_speed by 15%."""
        weather = {"condition": "Rain", "wind_speed": 2.0}
        result = apply_weather_effects(weather, self._base_settings())
        self.assertAlmostEqual(result["base_speed"], 5.0 * 0.85, places=5)
        self.assertTrue(result.get("wet_ground"))

    def test_snow_reduces_speed_more_than_rain(self) -> None:
        """Snow must reduce base_speed more than Rain."""
        settings = self._base_settings()
        rain_result = apply_weather_effects({"condition": "Rain", "wind_speed": 0}, settings)
        snow_result = apply_weather_effects({"condition": "Snow", "wind_speed": 0}, settings)
        self.assertLess(snow_result["base_speed"], rain_result["base_speed"])

    def test_clear_weather_no_change(self) -> None:
        """Clear weather with calm wind should not change base_speed."""
        weather = {"condition": "Clear", "wind_speed": 3.0}
        settings = self._base_settings()
        result = apply_weather_effects(weather, settings)
        self.assertAlmostEqual(result["base_speed"], settings["base_speed"], places=5)

    def test_thunderstorm_reduces_speed(self) -> None:
        """Thunderstorm should reduce base_speed by 30%."""
        weather = {"condition": "Thunderstorm", "wind_speed": 5.0}
        result = apply_weather_effects(weather, self._base_settings())
        self.assertAlmostEqual(result["base_speed"], 5.0 * 0.70, places=5)
        self.assertTrue(result.get("dark_sky"))

    def test_strong_wind_increases_speed(self) -> None:
        """Wind speed > 15 m/s should increase base_speed by 20%."""
        weather = {"condition": "Clear", "wind_speed": 20.0}
        result = apply_weather_effects(weather, self._base_settings())
        self.assertAlmostEqual(result["base_speed"], 5.0 * 1.2, places=5)


# ===========================================================================
# TestCollision
# ===========================================================================

class TestCollision(unittest.TestCase):
    """Tests for AABB collision detection using the local check_collision helper."""

    def test_no_collision_when_far_apart(self) -> None:
        """Rectangles with no overlap should return False."""
        r1 = {"x": 0,   "y": 0,  "w": 40, "h": 60}
        r2 = {"x": 200, "y": 200, "w": 40, "h": 60}
        self.assertFalse(check_collision(r1, r2))

    def test_collision_when_overlapping(self) -> None:
        """Overlapping rectangles should return True."""
        r1 = {"x": 0,  "y": 0,  "w": 50, "h": 50}
        r2 = {"x": 25, "y": 25, "w": 50, "h": 50}
        self.assertTrue(check_collision(r1, r2))

    def test_collision_on_edge(self) -> None:
        """Rectangles that share an edge (touching) should return True."""
        r1 = {"x": 0,  "y": 0, "w": 40, "h": 60}
        r2 = {"x": 40, "y": 0, "w": 40, "h": 60}  # r2.x == r1.x + r1.w
        self.assertTrue(check_collision(r1, r2))

    def test_one_inside_another(self) -> None:
        """A rectangle fully inside another should collide."""
        outer = {"x": 0,  "y": 0,  "w": 100, "h": 100}
        inner = {"x": 10, "y": 10, "w": 20,  "h": 20}
        self.assertTrue(check_collision(outer, inner))

    def test_no_collision_vertical_gap(self) -> None:
        """Rectangles separated vertically should return False."""
        r1 = {"x": 0, "y": 0,   "w": 40, "h": 30}
        r2 = {"x": 0, "y": 100, "w": 40, "h": 30}
        self.assertFalse(check_collision(r1, r2))


# ===========================================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
