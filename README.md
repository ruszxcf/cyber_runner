# Cyber-Steppe Runner 🌾⚡

## Description

Cyber-Steppe Runner is a 2D infinite side-scroller set in a neon-lit Kazakhstani steppe. Dodge cacti and birds, survive as long as possible, and watch your speed increase over time. Weather fetched live from OpenWeatherMap dynamically adjusts gameplay difficulty!

## Technologies

| Library     | Purpose                              |
|-------------|--------------------------------------|
| `pygame`    | Game loop, rendering, input          |
| `requests`  | Live weather from OpenWeatherMap     |
| `pandas`    | Score analytics & aggregation        |
| `matplotlib`| Progress and leaderboard charts      |
| `sqlite3`   | Persistent score storage (built-in)  |
| `unittest`  | Unit test suite (built-in)           |

## Installation & Running

```bash
git clone https://github.com/yourname/cyber_runner.git
cd cyber_runner

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate       # Windows
source venv/bin/activate    # Mac / Linux

pip install -r requirements.txt
python main.py
```

## Getting a Weather API Key

1. Register free at [https://openweathermap.org/api](https://openweathermap.org/api)
2. Go to **API keys** in your account dashboard
3. Copy your key and paste it into `data/settings.json` under `"weather_api_key"`
4. Set `"city"` to your city name (default: `"Astana"`)

> If you leave the key as `"demo"` the game runs offline with clear-sky defaults.

## Running Tests

```bash
python -m unittest tests/test_logic.py -v
```

## Project Structure

```
cyber_runner/
├── main.py               # Entry point – pygame game loop, Player, Obstacle, Game
├── requirements.txt      # pip dependencies
├── README.md
├── data/
│   ├── settings.json     # All tunable game constants & API config
│   └── scores.db         # SQLite database (auto-created on first run)
├── assets/
│   └── README_assets.txt # Placeholder for future sprites/sounds
├── utils/
│   ├── __init__.py
│   ├── database.py       # SQLite CRUD: save/load scores, history, top-10
│   ├── api_weather.py    # OpenWeatherMap fetch + gameplay effect modifiers
│   └── stats.py          # Pandas analytics + Matplotlib chart generation
└── tests/
    └── test_logic.py     # unittest suite: physics, DB, weather API, collision
```

## Weather Effects

| Condition      | Effect on gameplay                                        |
|----------------|-----------------------------------------------------------|
| ☀️ Clear        | No change                                                 |
| 🌧️ Rain/Drizzle | Speed −15 %, wet ground visual                            |
| ❄️ Snow         | Speed −25 %, gravity −10 %, snow particle effect          |
| 💨 Wind > 15 m/s| Speed +20 %, "strong wind" flag                           |
| 💨 Wind 10-15   | Speed −10 %, "strong wind" flag                           |
| ⛈️ Thunderstorm | Speed −30 %, dark sky background                          |

## Controls

| Key              | Action                            |
|------------------|-----------------------------------|
| `SPACE` / `↑`    | Jump (double-press not supported) |
| `ENTER`          | Restart after Game Over           |
| `ESC`            | Show leaderboard & exit           |
