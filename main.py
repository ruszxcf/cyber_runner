"""
main.py
-------
Cyber-Steppe Runner – main entry point.
A 2-D infinite side-scroller built with pygame.
"""

import json
import random
import sys
from pathlib import Path

import pygame

from utils.database import get_all_scores, get_top_scores, init_db, save_score
from utils.api_weather import apply_weather_effects, get_weather
from utils.stats import generate_progress_chart, get_stats_summary

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
WHITE   = (255, 255, 255)
BLACK   = (0,   0,   0)
GREEN   = (0,   255, 136)   # #00FF88
ORANGE  = (255, 107, 53)    # #FF6B35
RED     = (220, 50,  50)
YELLOW  = (255, 220, 0)
GREY    = (150, 150, 160)
DARK_BG = (26,  26,  46)    # #1A1A2E
DARKER  = (10,  10,  26)    # #0A0A1A
GROUND_COLOR = (42, 42, 62) # #2A2A3E
BLUE    = (80,  140, 255)


# ===========================================================================
# Player
# ===========================================================================

class Player:
    """The player character – a neon-green cyber-humanoid rectangle."""

    WIDTH  = 40
    HEIGHT = 60

    def __init__(self, x: int, y: int, gravity: float, jump_force: float) -> None:
        """
        Args:
            x, y:       Initial top-left position.
            gravity:    Downward acceleration per frame.
            jump_force: Negative velocity applied on jump.
        """
        self.x           = x
        self.y           = y
        self.width       = self.WIDTH
        self.height      = self.HEIGHT
        self.vel_y: float = 0.0
        self.is_jumping  = False
        self.is_alive    = True
        self._gravity    = gravity
        self._jump_force = jump_force

    # ------------------------------------------------------------------

    def jump(self) -> None:
        """Apply jump impulse when the player is on the ground."""
        if not self.is_jumping:
            self.vel_y      = self._jump_force
            self.is_jumping = True

    def update(self, ground_y: int) -> None:
        """Apply gravity and clamp the player to the ground."""
        self.vel_y += self._gravity
        self.y     += self.vel_y
        if self.y >= ground_y - self.height:
            self.y          = ground_y - self.height
            self.vel_y      = 0.0
            self.is_jumping = False

    def draw(self, screen: pygame.Surface) -> None:
        """Render the player body and 'eyes'."""
        body_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(screen, GREEN, body_rect, border_radius=4)
        # Visor / eyes
        eye_w, eye_h = 8, 6
        pygame.draw.rect(screen, WHITE,
                         pygame.Rect(self.x + 6,  self.y + 12, eye_w, eye_h))
        pygame.draw.rect(screen, WHITE,
                         pygame.Rect(self.x + 22, self.y + 12, eye_w, eye_h))
        # Outline glow
        pygame.draw.rect(screen, GREEN, body_rect, 2, border_radius=4)

    def get_rect(self) -> pygame.Rect:
        """Return bounding pygame.Rect for collision detection."""
        return pygame.Rect(self.x + 4, self.y + 4,
                           self.width - 8, self.height - 4)


# ===========================================================================
# Obstacle
# ===========================================================================

class Obstacle:
    """A cactus (ground) or bird (aerial) obstacle."""

    def __init__(self, x: int, ground_y: int, speed: float) -> None:
        """
        Args:
            x:        Spawn x position (right edge of screen).
            ground_y: Y coordinate of the ground line.
            speed:    Initial horizontal speed (pixels/frame).
        """
        self.type = "bird" if random.random() < 0.30 else "cactus"

        if self.type == "cactus":
            self.width  = random.randint(20, 40)
            self.height = random.randint(40, 80)
            self.y      = ground_y - self.height
        else:  # bird
            self.width  = 40
            self.height = 30
            self.y      = ground_y - random.randint(80, 160)

        self.x       = x
        self.speed   = speed

    # ------------------------------------------------------------------

    def update(self, speed: float) -> None:
        """Move obstacle leftward at *speed*."""
        self.x -= speed

    def draw(self, screen: pygame.Surface) -> None:
        """Render the obstacle."""
        if self.type == "cactus":
            # Body
            pygame.draw.rect(screen, (0, 180, 60),
                             pygame.Rect(self.x, self.y, self.width, self.height),
                             border_radius=3)
            # Triangle spike on top
            tip   = (self.x + self.width // 2, self.y - 14)
            left  = (self.x,                   self.y + 4)
            right = (self.x + self.width,       self.y + 4)
            pygame.draw.polygon(screen, (0, 200, 70), [tip, left, right])
        else:
            # Bird – orange diamond shape
            cx = self.x + self.width  // 2
            cy = self.y + self.height // 2
            hw = self.width  // 2
            hh = self.height // 2
            pts = [(cx, cy - hh), (cx + hw, cy),
                   (cx, cy + hh), (cx - hw, cy)]
            pygame.draw.polygon(screen, ORANGE, pts)
            pygame.draw.polygon(screen, (255, 160, 80), pts, 2)

    def get_rect(self) -> pygame.Rect:
        """Return bounding pygame.Rect (slightly inset for fairness)."""
        return pygame.Rect(self.x + 3, self.y + 3,
                           self.width - 6, self.height - 6)

    def is_off_screen(self) -> bool:
        """True when the obstacle has scrolled completely off the left edge."""
        return self.x + self.width < 0


# ===========================================================================
# Game
# ===========================================================================

class Game:
    """Main game controller – owns the loop, state, and all subsystems."""

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self) -> None:
        """Initialise pygame, load settings, fetch weather, set up state."""
        if not pygame.get_init():
            pygame.init()

        self.settings      = self.load_settings()
        self.weather       = get_weather(
            self.settings["city"], self.settings["weather_api_key"]
        )
        self.weather_effects = apply_weather_effects(self.weather, self.settings)

        # Override settings with weather-modified values
        effective = self.weather_effects

        self.WIDTH:  int = self.settings["window_width"]
        self.HEIGHT: int = self.settings["window_height"]
        self.FPS:    int = self.settings["fps"]
        self.GROUND: int = self.settings["ground_y"]

        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("⚡ Cyber-Steppe Runner")
        self.clock = pygame.time.Clock()

        # Fonts
        self.font_sm  = pygame.font.SysFont("monospace", 16)
        self.font_md  = pygame.font.SysFont("monospace", 22)
        self.font_lg  = pygame.font.SysFont("monospace", 48, bold=True)
        self.font_xl  = pygame.font.SysFont("monospace", 64, bold=True)

        init_db()

        self.nickname     = self.get_nickname()
        self._reset_state()

        # Snow particles (persistent positions)
        self._snow_pts = [(random.randint(0, self.WIDTH),
                           random.randint(0, self.HEIGHT))
                          for _ in range(60)]

    # ------------------------------------------------------------------

    def load_settings(self) -> dict:
        """
        Load data/settings.json relative to this file.
        Falls back to sane defaults if the file is missing or corrupt.
        """
        path = Path(__file__).parent / "data" / "settings.json"
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception as exc:
            print(f"[ERROR] load_settings: {exc} – using defaults")
            return {
                "gravity": 0.8, "jump_force": -15, "base_speed": 5,
                "max_speed": 20, "speed_increment": 0.002,
                "ground_y": 400, "player_x": 80,
                "window_width": 900, "window_height": 500, "fps": 60,
                "city": "Astana", "weather_api_key": "demo",
            }

    # ------------------------------------------------------------------

    def _reset_state(self) -> None:
        """Reset / initialise all mutable game-state variables."""
        eff = self.weather_effects
        self.current_speed: float = float(eff.get("base_speed",
                                                    self.settings["base_speed"]))
        self.score:    int   = 0
        self.distance: float = 0.0
        self.game_over        = False
        self.running          = True
        self.spawn_timer      = 60
        self.spawn_interval   = 60
        self.obstacles: list[Obstacle] = []

        self.player = Player(
            x          = self.settings["player_x"],
            y          = self.GROUND - Player.HEIGHT,
            gravity    = float(eff.get("gravity", self.settings["gravity"])),
            jump_force = float(self.settings["jump_force"]),
        )

    # ------------------------------------------------------------------
    # Nickname input screen
    # ------------------------------------------------------------------

    def get_nickname(self) -> str:
        """
        Display a full-screen text-input prompt and return the entered nickname.
        Minimum 1 character; Enter confirms.
        """
        nick = ""
        prompt_font = pygame.font.SysFont("monospace", 28, bold=True)
        sub_font    = pygame.font.SysFont("monospace", 18)
        cursor_vis  = True
        cursor_tick = 0

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN and len(nick) >= 1:
                        return nick
                    elif event.key == pygame.K_BACKSPACE:
                        nick = nick[:-1]
                    elif event.unicode.isprintable() and len(nick) < 16:
                        nick += event.unicode

            # Draw
            self.screen.fill(DARKER)
            self._draw_scanlines()

            title = self.font_xl.render("CYBER-STEPPE", True, GREEN)
            self.screen.blit(title,
                             title.get_rect(center=(self.WIDTH // 2, 130)))

            sub = sub_font.render("RUNNER  //  v1.0", True, GREY)
            self.screen.blit(sub, sub.get_rect(center=(self.WIDTH // 2, 175)))

            pygame.draw.line(self.screen, GREEN,
                             (self.WIDTH // 2 - 200, 195),
                             (self.WIDTH // 2 + 200, 195), 1)

            prompt = prompt_font.render("Enter Nickname:", True, WHITE)
            self.screen.blit(prompt,
                             prompt.get_rect(center=(self.WIDTH // 2, 250)))

            # Input box
            box = pygame.Rect(self.WIDTH // 2 - 160, 280, 320, 44)
            pygame.draw.rect(self.screen, (40, 40, 60), box, border_radius=6)
            pygame.draw.rect(self.screen, GREEN, box, 2, border_radius=6)

            cursor_tick += 1
            if cursor_tick >= 30:
                cursor_vis  = not cursor_vis
                cursor_tick = 0
            display = nick + ("|" if cursor_vis else " ")
            nick_surf = prompt_font.render(display, True, GREEN)
            self.screen.blit(nick_surf,
                             nick_surf.get_rect(center=(self.WIDTH // 2, 302)))

            hint = sub_font.render(
                "Press ENTER to start" if nick else "Type your name…", True, GREY
            )
            self.screen.blit(hint, hint.get_rect(center=(self.WIDTH // 2, 355)))

            pygame.display.flip()
            self.clock.tick(self.FPS)

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Main game loop."""
        try:
            while self.running:
                self.handle_events()
                if not self.game_over:
                    self.update()
                self.draw()
                self.clock.tick(self.FPS)
        finally:
            pygame.quit()

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def handle_events(self) -> None:
        """Process keyboard and window events."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_SPACE, pygame.K_UP):
                    self.player.jump()

                if self.game_over:
                    if event.key == pygame.K_RETURN:
                        self.restart()
                    elif event.key == pygame.K_ESCAPE:
                        self.show_stats()
                        self.running = False

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self) -> None:
        """Advance game state by one frame."""
        max_sp = float(self.settings["max_speed"])
        inc    = float(self.settings["speed_increment"])

        self.current_speed = min(self.current_speed + inc, max_sp)
        self.score         += 1
        self.distance      += self.current_speed / 60.0  # approx metres

        # Spawn obstacles
        self.spawn_timer -= 1
        if self.spawn_timer <= 0:
            self.spawn_obstacle()

        # Update / cull obstacles
        for obs in self.obstacles:
            obs.update(self.current_speed)
        self.obstacles = [o for o in self.obstacles if not o.is_off_screen()]

        # Animate snow
        if self.weather_effects.get("snow_effect"):
            self._snow_pts = [
                ((px + random.randint(-1, 1)) % self.WIDTH,
                 (py + 2) % self.HEIGHT)
                for px, py in self._snow_pts
            ]

        # Player physics
        self.player.update(self.GROUND)

        # Collision
        if self.check_collision():
            self.game_over = True
            save_score(
                self.nickname,
                self.score,
                self.distance,
                self.weather.get("condition", "Clear"),
            )

    # ------------------------------------------------------------------

    def spawn_obstacle(self) -> None:
        """Spawn a new obstacle and reset the spawn timer."""
        obs = Obstacle(self.WIDTH + 20, self.GROUND, self.current_speed)
        self.obstacles.append(obs)
        self.spawn_interval = max(20, 60 - self.score // 100)
        self.spawn_timer    = self.spawn_interval

    def check_collision(self) -> bool:
        """Return True if the player overlaps any obstacle."""
        pr = self.player.get_rect()
        return any(pr.colliderect(o.get_rect()) for o in self.obstacles)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self) -> None:
        """Render the full frame."""
        # Background
        bg_color = DARKER if self.weather_effects.get("dark_sky") else DARK_BG
        self.screen.fill(bg_color)

        self._draw_scanlines()
        self._draw_grid()

        # Weather particle effects
        if self.weather_effects.get("snow_effect"):
            for px, py in self._snow_pts:
                pygame.draw.circle(self.screen, WHITE, (px, py), 2)

        if self.weather_effects.get("wet_ground"):
            self._draw_wet_ground()

        # Ground
        pygame.draw.rect(
            self.screen, GROUND_COLOR,
            pygame.Rect(0, self.GROUND, self.WIDTH, self.HEIGHT - self.GROUND)
        )
        pygame.draw.line(self.screen, GREEN, (0, self.GROUND), (self.WIDTH, self.GROUND), 2)

        # Game objects
        for obs in self.obstacles:
            obs.draw(self.screen)
        self.player.draw(self.screen)

        # HUD
        self.draw_hud()

        if self.game_over:
            self.draw_game_over()

        pygame.display.flip()

    # ------------------------------------------------------------------

    def _draw_scanlines(self) -> None:
        """Subtle CRT scanline effect."""
        scan_surf = pygame.Surface((self.WIDTH, self.HEIGHT), pygame.SRCALPHA)
        for y in range(0, self.HEIGHT, 4):
            pygame.draw.line(scan_surf, (0, 0, 0, 30), (0, y), (self.WIDTH, y))
        self.screen.blit(scan_surf, (0, 0))

    def _draw_grid(self) -> None:
        """Perspective grid on the ground plane."""
        for x in range(0, self.WIDTH, 80):
            pygame.draw.line(self.screen, (40, 40, 60),
                             (x, self.GROUND), (x, self.HEIGHT), 1)
        for y in range(self.GROUND, self.HEIGHT, 20):
            pygame.draw.line(self.screen, (40, 40, 60),
                             (0, y), (self.WIDTH, y), 1)

    def _draw_wet_ground(self) -> None:
        """Blue shimmer lines on the ground to indicate wet surface."""
        for i in range(3):
            y = self.GROUND + 5 + i * 6
            pygame.draw.line(self.screen, (60, 100, 200),
                             (0, y), (self.WIDTH, y), 1)

    # ------------------------------------------------------------------

    def draw_hud(self) -> None:
        """Render the heads-up display (top-left info panel)."""
        y = 10
        def blit_line(text: str, color: tuple, dy: int = 22) -> None:
            nonlocal y
            surf = self.font_sm.render(text, True, color)
            self.screen.blit(surf, (10, y))
            y += dy

        blit_line(f"SCORE:  {self.score}",                      WHITE)
        blit_line(f"DIST:   {self.distance:.0f}m",              GREY)
        blit_line(f"SPD:    {self.current_speed:.1f}",          YELLOW)
        blit_line(f"PLAYER: {self.nickname}",                    GREEN)

        cond  = self.weather.get("condition", "?")
        temp  = self.weather.get("temperature", 0)
        w_color = self._weather_color(cond)
        blit_line(f"WEATHER:{cond} {temp:.0f}°C", w_color)

        if self.weather.get("is_default"):
            blit_line("(offline)", RED, dy=18)

        # Controls reminder (bottom-left)
        hint = self.font_sm.render("SPACE/↑ jump", True, (80, 80, 100))
        self.screen.blit(hint, (10, self.HEIGHT - 24))

    @staticmethod
    def _weather_color(condition: str) -> tuple:
        """Return a HUD colour based on the weather condition."""
        return {
            "Rain": BLUE, "Drizzle": BLUE, "Snow": WHITE,
            "Thunderstorm": (180, 100, 255), "Clear": YELLOW,
        }.get(condition, GREY)

    # ------------------------------------------------------------------

    def draw_game_over(self) -> None:
        """Semi-transparent game-over overlay."""
        overlay = pygame.Surface((self.WIDTH, self.HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        cx = self.WIDTH // 2

        go_surf = self.font_xl.render("GAME OVER", True, RED)
        self.screen.blit(go_surf, go_surf.get_rect(center=(cx, 160)))

        for i, (text, color) in enumerate([
            (f"Score:    {self.score}",          WHITE),
            (f"Distance: {self.distance:.0f}m",  GREY),
            ("",                                  WHITE),
            ("ENTER — play again",                GREEN),
            ("ESC   — leaderboard & quit",        YELLOW),
        ]):
            surf = self.font_md.render(text, True, color)
            self.screen.blit(surf, surf.get_rect(center=(cx, 250 + i * 32)))

    # ------------------------------------------------------------------

    def show_stats(self) -> None:
        """
        Full-screen leaderboard before quitting.
        Also triggers chart generation.
        """
        top     = get_top_scores(10)
        all_sc  = get_all_scores()
        summary = get_stats_summary(all_sc)

        # Generate charts (non-blocking – just prints path)
        chart_path = generate_progress_chart(self.nickname, all_sc)
        if chart_path:
            print(f"[INFO] Progress chart saved: {chart_path}")

        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    waiting = False
                if event.type == pygame.KEYDOWN:
                    waiting = False

            self.screen.fill(DARKER)
            cx = self.WIDTH // 2

            title = self.font_lg.render("LEADERBOARD", True, GREEN)
            self.screen.blit(title, title.get_rect(center=(cx, 40)))

            pygame.draw.line(self.screen, GREEN,
                             (cx - 250, 72), (cx + 250, 72), 1)

            # Header row
            hdr = self.font_sm.render(
                f"{'#':<3} {'NICKNAME':<16} {'SCORE':>7}", True, YELLOW
            )
            self.screen.blit(hdr, (cx - 180, 84))

            for rank, row in enumerate(top, start=1):
                color  = GREEN if row["nickname"] == self.nickname else WHITE
                line   = self.font_sm.render(
                    f"{rank:<3} {row['nickname'][:15]:<16} {row['score']:>7}", True, color
                )
                self.screen.blit(line, (cx - 180, 84 + rank * 24))

            # Summary stats
            y_st = 84 + 11 * 24 + 10
            pygame.draw.line(self.screen, GREY,
                             (cx - 250, y_st), (cx + 250, y_st), 1)
            stats_lines = [
                f"Total games: {summary['total_games']}",
                f"Avg score:   {summary['avg_score']:.0f}",
                f"Best player: {summary['best_player']}",
                f"Top weather: {summary['most_common_weather']}",
            ]
            for i, sl in enumerate(stats_lines):
                surf = self.font_sm.render(sl, True, GREY)
                self.screen.blit(surf, (cx - 180, y_st + 8 + i * 22))

            footer = self.font_sm.render("Press any key to exit", True, (80, 80, 100))
            self.screen.blit(footer, footer.get_rect(center=(cx, self.HEIGHT - 20)))

            pygame.display.flip()
            self.clock.tick(self.FPS)

    # ------------------------------------------------------------------

    def restart(self) -> None:
        """Reset the game state for a new run (same nickname)."""
        self._reset_state()


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    game = Game()
    game.run()
