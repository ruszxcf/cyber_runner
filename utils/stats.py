"""
utils/stats.py
--------------
Analytics module for Cyber-Steppe Runner.
Generates charts and summary statistics using Pandas and Matplotlib.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Lazy imports – guarded inside each function so the game still starts even
# if pandas/matplotlib are not installed (they will just not produce charts).
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

_PROGRESS_COLOR = "#00FF88"
_BAR_COLOR = "#FF6B35"


def generate_progress_chart(nickname: str, scores: list[dict]) -> str:
    """
    Generates a line chart of the player's score progression.

    Takes the last 10 results for *nickname*, plots score vs. game number,
    annotates the peak score, and saves the image to
    ``data/progress_{nickname}.png``.

    Args:
        nickname: Player nickname to filter records.
        scores:   List of score dicts as returned by
                  :func:`utils.database.get_player_history`.

    Returns:
        Absolute path string to the saved PNG, or empty string on error.
    """
    try:
        import pandas as pd
        import matplotlib
        matplotlib.use("Agg")  # non-interactive backend
        import matplotlib.pyplot as plt

        if not scores:
            print("[ERROR] generate_progress_chart: empty scores list")
            return ""

        df = pd.DataFrame(scores)

        # Filter to this player and keep last 10 results
        player_df = df[df["nickname"] == nickname].tail(10).reset_index(drop=True)
        if player_df.empty:
            print(f"[ERROR] generate_progress_chart: no data for '{nickname}'")
            return ""

        game_numbers = list(range(1, len(player_df) + 1))
        score_values = player_df["score"].tolist()

        plt.style.use("dark_background")
        fig, ax = plt.subplots(figsize=(10, 5))

        ax.plot(
            game_numbers,
            score_values,
            color=_PROGRESS_COLOR,
            linewidth=2.5,
            marker="o",
            markersize=6,
            label="Score",
        )
        ax.fill_between(game_numbers, score_values, alpha=0.15, color=_PROGRESS_COLOR)

        # Annotate maximum score
        max_score = max(score_values)
        max_idx = score_values.index(max_score)
        ax.annotate(
            f"Best: {max_score}",
            xy=(game_numbers[max_idx], max_score),
            xytext=(game_numbers[max_idx] + 0.3, max_score + max_score * 0.05),
            color=_PROGRESS_COLOR,
            fontsize=10,
            arrowprops={"arrowstyle": "->", "color": _PROGRESS_COLOR},
        )

        ax.set_title(f"Progress – {nickname}", fontsize=14, color="white")
        ax.set_xlabel("Game #", color="grey")
        ax.set_ylabel("Score", color="grey")
        ax.tick_params(colors="grey")
        ax.spines[:].set_color("#333333")
        ax.legend(loc="upper left", fontsize=9)

        plt.tight_layout()
        output_path = DATA_DIR / f"progress_{nickname}.png"
        fig.savefig(output_path, dpi=100, facecolor=fig.get_facecolor())
        plt.close(fig)

        return str(output_path)

    except Exception as exc:
        print(f"[ERROR] generate_progress_chart: {exc}")
        return ""


def generate_leaderboard_chart(all_scores: list[dict]) -> str:
    """
    Generates a horizontal bar chart of the top-10 players by best score.

    Groups records by nickname, takes each player's maximum score,
    selects the top 10, and saves the image to ``data/leaderboard.png``.

    Args:
        all_scores: List of all score dicts (from
                    :func:`utils.database.get_all_scores`).

    Returns:
        Absolute path string to the saved PNG, or empty string on error.
    """
    try:
        import pandas as pd
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        if not all_scores:
            print("[ERROR] generate_leaderboard_chart: empty scores list")
            return ""

        df = pd.DataFrame(all_scores)
        top = (
            df.groupby("nickname")["score"]
            .max()
            .sort_values(ascending=True)  # ascending so highest is at top of hbar
            .tail(10)
        )

        plt.style.use("dark_background")
        fig, ax = plt.subplots(figsize=(10, 6))

        bars = ax.barh(top.index.tolist(), top.values.tolist(), color=_BAR_COLOR)
        ax.bar_label(bars, fmt="%d", padding=4, color="white", fontsize=9)

        ax.set_title("Top 10 Leaderboard", fontsize=14, color="white")
        ax.set_xlabel("Best Score", color="grey")
        ax.tick_params(colors="grey")
        ax.spines[:].set_color("#333333")

        plt.tight_layout()
        output_path = DATA_DIR / "leaderboard.png"
        fig.savefig(output_path, dpi=100, facecolor=fig.get_facecolor())
        plt.close(fig)

        return str(output_path)

    except Exception as exc:
        print(f"[ERROR] generate_leaderboard_chart: {exc}")
        return ""


def get_stats_summary(scores: list[dict]) -> dict[str, Any]:
    """
    Computes aggregate statistics from a list of score records.

    Uses Pandas for efficient grouping / aggregation.

    Args:
        scores: List of score dicts (any subset of the players table).

    Returns:
        Dict with keys:
            total_games         (int)
            avg_score           (float)
            max_score           (int)
            best_player         (str)  – nickname with the highest score
            most_common_weather (str)  – most frequent weather_condition
        All values are zero / empty strings when *scores* is empty.
    """
    empty_result: dict[str, Any] = {
        "total_games": 0,
        "avg_score": 0.0,
        "max_score": 0,
        "best_player": "",
        "most_common_weather": "",
    }

    if not scores:
        return empty_result

    try:
        import pandas as pd

        df = pd.DataFrame(scores)

        total_games: int = len(df)
        avg_score: float = round(float(df["score"].mean()), 2)
        max_score: int = int(df["score"].max())

        best_player_row = df.loc[df["score"].idxmax()]
        best_player: str = str(best_player_row["nickname"])

        if "weather_condition" in df.columns and df["weather_condition"].notna().any():
            most_common_weather: str = str(
                df["weather_condition"].value_counts().idxmax()
            )
        else:
            most_common_weather = "N/A"

        return {
            "total_games": total_games,
            "avg_score": avg_score,
            "max_score": max_score,
            "best_player": best_player,
            "most_common_weather": most_common_weather,
        }

    except Exception as exc:
        print(f"[ERROR] get_stats_summary: {exc}")
        return empty_result
