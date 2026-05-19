"""
utils/database.py
-----------------
SQLite database module for Cyber-Steppe Runner.
Handles score persistence, retrieval and history tracking.
"""

import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

# Ensure the data directory exists
DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "scores.db"


def init_db() -> None:
    """
    Creates the SQLite database and the 'players' table if they do not exist.

    Table schema:
        id               INTEGER PRIMARY KEY AUTOINCREMENT
        nickname         TEXT NOT NULL
        score            INTEGER NOT NULL
        distance         REAL NOT NULL
        weather_condition TEXT
        date             TEXT NOT NULL
    """
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS players (
                    id               INTEGER PRIMARY KEY AUTOINCREMENT,
                    nickname         TEXT    NOT NULL,
                    score            INTEGER NOT NULL,
                    distance         REAL    NOT NULL,
                    weather_condition TEXT,
                    date             TEXT    NOT NULL
                )
            """)
            conn.commit()
    except Exception as exc:
        print(f"[ERROR] init_db: {exc}")


def save_score(
    nickname: str,
    score: int,
    distance: float,
    weather: str
) -> bool:
    """
    Saves a player result to the database.

    Args:
        nickname: Player's chosen nickname.
        score:    Final score achieved.
        distance: Distance run (in metres).
        weather:  Weather condition string (e.g. "Clear", "Rain").

    Returns:
        True on success, False on any error.
    """
    try:
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO players (nickname, score, distance, weather_condition, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                (nickname, score, distance, weather, date_str),
            )
            conn.commit()
        return True
    except Exception as exc:
        print(f"[ERROR] save_score: {exc}")
        return False


def get_top_scores(limit: int = 10) -> list[dict]:
    """
    Retrieves the top scores sorted by score descending.

    Args:
        limit: Maximum number of records to return (default 10).

    Returns:
        A list of dicts with keys: id, nickname, score, distance,
        weather_condition, date.
    """
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM players ORDER BY score DESC LIMIT ?",
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]
    except Exception as exc:
        print(f"[ERROR] get_top_scores: {exc}")
        return []


def get_player_history(nickname: str) -> list[dict]:
    """
    Retrieves the full score history for a specific player.

    Args:
        nickname: The player's nickname to look up.

    Returns:
        A list of dicts ordered by date ascending.
    """
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM players WHERE nickname = ? ORDER BY date ASC",
                (nickname,),
            )
            return [dict(row) for row in cursor.fetchall()]
    except Exception as exc:
        print(f"[ERROR] get_player_history: {exc}")
        return []


def get_all_scores() -> list[dict]:
    """
    Retrieves every record in the players table.

    Returns:
        A list of all score dicts ordered by date ascending.
    """
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM players ORDER BY date ASC")
            return [dict(row) for row in cursor.fetchall()]
    except Exception as exc:
        print(f"[ERROR] get_all_scores: {exc}")
        return []
