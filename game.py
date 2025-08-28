import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple, Optional

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception as exc:  
    print("tkinter is required to run this game.")
    raise


GRID_SIZE = 20  # pixels per cell
GRID_WIDTH = 30  # cells
GRID_HEIGHT = 20  # cells
INITIAL_SNAKE_LENGTH = 4


@dataclass
class Point:
    x: int
    y: int

    def to_pixels(self) -> Tuple[int, int, int, int]:
        left = self.x * GRID_SIZE
        top = self.y * GRID_SIZE
        right = left + GRID_SIZE
        bottom = top + GRID_SIZE
        return left, top, right, bottom


class SnakeGame:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Snake game but better")

        canvas_width = GRID_WIDTH * GRID_SIZE
        canvas_height = GRID_HEIGHT * GRID_SIZE
        self.canvas = tk.Canvas(root, width=canvas_width, height=canvas_height, bg="#151515", highlightthickness=0)
        self.canvas.pack()

        self.status_var = tk.StringVar()
        self.status_label = tk.Label(root, textvariable=self.status_var, anchor="w")
        self.status_label.pack(fill="x")

        # Controls row
        self.controls_frame = tk.Frame(root)
        self.controls_frame.pack(fill="x")
        self.restart_button = tk.Button(self.controls_frame, text="Restart", command=self._reset)
        self.restart_button.pack(side="left", padx=4, pady=4)

        self.high_score_file = Path(__file__).parent / ".snake_high_score"
        self.high_score = self._load_high_score()

        self.pause = False
        self.game_over = False
        self.speed_ms = 120  # will be adjusted by difficulty
        self.difficulty = "Easy"
        self.direction = Point(1, 0)  # start moving right
        self.pending_direction: Optional[Point] = None
        self.snake: List[Point] = []
        self.food: Optional[Point] = None
        self.obstacles: List[Point] = []
        self.score = 0

        self._build_menu()
        self._reset()
        self._bind_events()
        self._tick()

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        game_menu = tk.Menu(menubar, tearoff=0)
        game_menu.add_command(label="New Game", command=self._reset)
        game_menu.add_separator()
        game_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="Game", menu=game_menu)

        difficulty_menu = tk.Menu(menubar, tearoff=0)
        for name, speed in ("Easy", 160), ("Normal", 120), ("Hard", 80), ("Insane", 55):
            difficulty_menu.add_command(label=name, command=lambda n=name, s=speed: self._set_difficulty(n, s))
        menubar.add_cascade(label="Difficulty", menu=difficulty_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Controls", command=self._show_controls)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    def _show_controls(self) -> None:
        messagebox.showinfo(
            "Controls",
            "Arrow keys / WASD: Move\nP: Pause/Resume\nN or R: Restart\nQ or Esc: Quit",
        )

    def _set_difficulty(self, name: str, speed_ms: int) -> None:
        self.difficulty = name
        self.speed_ms = speed_ms
        self._update_status()

    def _bind_events(self) -> None:
        self.root.bind("<Left>", lambda e: self._queue_direction(Point(-1, 0)))
        self.root.bind("<Right>", lambda e: self._queue_direction(Point(1, 0)))
        self.root.bind("<Up>", lambda e: self._queue_direction(Point(0, -1)))
        self.root.bind("<Down>", lambda e: self._queue_direction(Point(0, 1)))

        self.root.bind("a", lambda e: self._queue_direction(Point(-1, 0)))
        self.root.bind("d", lambda e: self._queue_direction(Point(1, 0)))
        self.root.bind("w", lambda e: self._queue_direction(Point(0, -1)))
        self.root.bind("s", lambda e: self._queue_direction(Point(0, 1)))

        self.root.bind("p", lambda e: self._toggle_pause())
        self.root.bind("P", lambda e: self._toggle_pause())
        self.root.bind("n", lambda e: self._reset())
        self.root.bind("N", lambda e: self._reset())
        self.root.bind("r", lambda e: self._reset())
        self.root.bind("R", lambda e: self._reset())
        self.root.bind("q", lambda e: self.root.destroy())
        self.root.bind("Q", lambda e: self.root.destroy())
        self.root.bind("<Escape>", lambda e: self.root.destroy())

    def _queue_direction(self, next_dir: Point) -> None:
        if self.game_over or self.pause:
            return
        # prevent reversing directly
        if (next_dir.x == -self.direction.x and next_dir.y == -self.direction.y):
            return
        self.pending_direction = next_dir

    def _reset(self) -> None:
        self.canvas.delete("all")
        self.game_over = False
        self.pause = False
        self.direction = Point(1, 0)
        self.pending_direction = None
        self.score = 0
        self.snake = [Point(GRID_WIDTH // 2 - i, GRID_HEIGHT // 2) for i in range(INITIAL_SNAKE_LENGTH)]
        self.obstacles = self._generate_obstacles()
        self.food = self._place_food()
        self._draw_grid()
        self._update_status()

    def _generate_obstacles(self) -> List[Point]:
        obstacles: List[Point] = []
        # simple border obstacles example: none; use sparse obstacles inside
        random.seed()
        count = (GRID_WIDTH * GRID_HEIGHT) // 40  # density
        forbidden = { (p.x, p.y) for p in self.snake }
        while len(obstacles) < count:
            x = random.randint(1, GRID_WIDTH - 2)
            y = random.randint(1, GRID_HEIGHT - 2)
            if (x, y) in forbidden:
                continue
            # avoid clustering near snake start
            if abs(x - GRID_WIDTH // 2) < 4 and abs(y - GRID_HEIGHT // 2) < 3:
                continue
            obstacles.append(Point(x, y))
            forbidden.add((x, y))
        return obstacles

    def _place_food(self) -> Point:
        occupied = { (p.x, p.y) for p in self.snake }
        occupied.update({ (o.x, o.y) for o in self.obstacles })
        while True:
            x = random.randint(0, GRID_WIDTH - 1)
            y = random.randint(0, GRID_HEIGHT - 1)
            if (x, y) not in occupied:
                return Point(x, y)

    def _draw_grid(self) -> None:
        # optional subtle grid lines
        for i in range(GRID_WIDTH + 1):
            x = i * GRID_SIZE
            self.canvas.create_line(x, 0, x, GRID_HEIGHT * GRID_SIZE, fill="#1f1f1f")
        for j in range(GRID_HEIGHT + 1):
            y = j * GRID_SIZE
            self.canvas.create_line(0, y, GRID_WIDTH * GRID_SIZE, y, fill="#1f1f1f")

    def _update_status(self) -> None:
        self.status_var.set(
            f"Score: {self.score}   High: {self.high_score}   Difficulty: {self.difficulty}   "+
            ("PAUSED" if self.pause else "")
        )

    def _toggle_pause(self) -> None:
        if self.game_over:
            return
        self.pause = not self.pause
        self._update_status()

    def _tick(self) -> None:
        if not self.pause and not self.game_over:
            self._step()
        self.root.after(self.speed_ms, self._tick)

    def _step(self) -> None:
        if self.pending_direction is not None:
            self.direction = self.pending_direction
            self.pending_direction = None

        new_head = Point(self.snake[0].x + self.direction.x, self.snake[0].y + self.direction.y)

        # wrap around the board for a friendlier experience
        new_head.x %= GRID_WIDTH
        new_head.y %= GRID_HEIGHT

        # collisions
        if any(part.x == new_head.x and part.y == new_head.y for part in self.snake):
            self._end_game("You ran into yourself!")
            return
        if any(obs.x == new_head.x and obs.y == new_head.y for obs in self.obstacles):
            self._end_game("You hit an obstacle!")
            return

        self.snake.insert(0, new_head)
        if self.food and new_head.x == self.food.x and new_head.y == self.food.y:
            self.score += 10
            self.food = self._place_food()
        else:
            self.snake.pop()

        self._redraw()
        self._update_status()

    def _redraw(self) -> None:
        self.canvas.delete("seg")
        # draw obstacles
        for o in self.obstacles:
            self._draw_cell(o, fill="#444444", tag="seg")
        # draw food
        if self.food:
            self._draw_cell(self.food, fill="#e63946", tag="seg")
        # draw snake
        for i, part in enumerate(self.snake):
            color = "#06d6a0" if i == 0 else "#118ab2"
            self._draw_cell(part, fill=color, tag="seg")

    def _draw_cell(self, p: Point, fill: str, tag: str) -> None:
        l, t, r, b = p.to_pixels()
        self.canvas.create_rectangle(l + 1, t + 1, r - 1, b - 1, fill=fill, outline="#0f0f0f", tags=(tag,))

    def _end_game(self, reason: str) -> None:
        self.game_over = True
        if self.score > self.high_score:
            self.high_score = self.score
            self._save_high_score(self.high_score)
        self._update_status()
        self._overlay_text(f"Game Over\n{reason}\nScore: {self.score}")

    def _overlay_text(self, text: str) -> None:
        self.canvas.create_rectangle(0, 0, GRID_WIDTH * GRID_SIZE, GRID_HEIGHT * GRID_SIZE, fill="#000000", stipple="gray50", outline="")
        self.canvas.create_text(
            (GRID_WIDTH * GRID_SIZE) // 2,
            (GRID_HEIGHT * GRID_SIZE) // 2,
            text=text,
            fill="#ffffff",
            font=("Helvetica", 16, "bold"),
            justify="center",
        )

    def _load_high_score(self) -> int:
        try:
            return int(self.high_score_file.read_text().strip())
        except Exception:
            return 0

    def _save_high_score(self, score: int) -> None:
        try:
            self.high_score_file.write_text(str(score))
        except Exception:
            pass


def main() -> int:
    root = tk.Tk()
    game = SnakeGame(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


