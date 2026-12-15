
import sys
import os
import time
import random
import shutil
import tty
import termios
import select
from collections import deque

# ==========================================
# PAC-MAN 2.0 - IPHONE MEGA ARCADE
# ==========================================

WALL = "🟦"
PELLET = "💎"
POWER = "💠"
PLAYER = "🌕"
GHOSTS = ["👻", "👻", "👻", "👻"]

ROWS = 25
COLS = 31
GHOST_COUNT = 4
FRAME_DELAY = 0.14


def make_maze():
    maze = [["#" for _ in range(COLS)] for _ in range(ROWS)]

    start = (1, 1)
    maze[1][1] = " "

    stack = [start]
    visited = {start}

    directions = [(0, 2), (0, -2), (2, 0), (-2, 0)]

    while stack:
        r, c = stack[-1]
        choices = []

        for dr, dc in directions:
            nr, nc = r + dr, c + dc

            if 1 <= nr < ROWS - 1 and 1 <= nc < COLS - 1:
                if (nr, nc) not in visited:
                    choices.append((nr, nc, dr, dc))

        if choices:
            nr, nc, dr, dc = random.choice(choices)
            maze[r + dr // 2][c + dc // 2] = " "
            maze[nr][nc] = " "
            visited.add((nr, nc))
            stack.append((nr, nc))
        else:
            stack.pop()

    # Add extra passages to make the maze more open.
    for _ in range(55):
        r = random.randrange(1, ROWS - 1)
        c = random.randrange(1, COLS - 1)

        if maze[r][c] == "#":
            maze[r][c] = " "

    # Turn all walkable cells into collectible gems.
    for r in range(ROWS):
        for c in range(COLS):
            if maze[r][c] == " ":
                maze[r][c] = "."

    maze[1][1] = " "
    return maze


def can_move(maze, r, c):
    return (
        0 <= r < ROWS
        and 0 <= c < COLS
        and maze[r][c] != "#"
    )


def find_path(maze, start, target):
    queue = deque([(start, [])])
    visited = {start}

    while queue:
        pos, path = queue.popleft()

        if pos == target:
            return path

        r, c = pos

        for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nr, nc = r + dr, c + dc
            nxt = (nr, nc)

            if can_move(maze, nr, nc) and nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, path + [nxt]))

    return []


def setup_level():
    maze = make_maze()

    # Put power pellets in distant corners.
    power_positions = [
        (1, COLS - 2),
        (ROWS - 2, 1),
        (ROWS - 2, COLS - 2)
    ]

    for r, c in power_positions:
        maze[r][c] = "o"

    player = (1, 1)

    # Pick ghost positions far from Pac-Man.
    spaces = [
        (r, c)
        for r in range(1, ROWS - 1)
        for c in range(1, COLS - 1)
        if maze[r][c] != "#" and (r, c) != player
    ]

    spaces.sort(
        key=lambda p: abs(p[0] - 1) + abs(p[1] - 1),
        reverse=True
    )

    ghost_starts = spaces[:GHOST_COUNT]

    return maze, player, ghost_starts[:], ghost_starts


def get_key():
    if not select.select([sys.stdin], [], [], 0)[0]:
        return ""

    ch = sys.stdin.read(1)

    if ch == "\x1b":
        if select.select([sys.stdin], [], [], 0.02)[0]:
            ch += sys.stdin.read(1)

            if select.select([sys.stdin], [], [], 0.02)[0]:
                ch += sys.stdin.read(1)

        return {
            "\x1b[A": "w",
            "\x1b[B": "s",
            "\x1b[C": "d",
            "\x1b[D": "a"
        }.get(ch, "")

    return ch.lower()


def camera(player, width, height):
    r, c = player

    top = max(0, min(ROWS - height, r - height // 2))
    left = max(0, min(COLS - width, c - width // 2))

    return top, left


def draw(maze, player, ghosts, score, high, lives,
         level, power_timer, width, height):

    top, left = camera(player, width, height)

    lines = [
        "🌕 PAC-MAN 2.0",
        "SCORE: {}  BEST: {}".format(score, high),
        "LIVES: {}  LEVEL: {}".format("❤️" * lives, level),
        "POWER: {}".format("ON 💠" if power_timer > 0 else "OFF"),
        ""
    ]

    for r in range(top, min(top + height, ROWS)):
        row = []

        for c in range(left, min(left + width, COLS)):
            pos = (r, c)

            if pos == player:
                symbol = PLAYER
            elif pos in ghosts:
                symbol = GHOSTS[ghosts.index(pos)]
            elif maze[r][c] == "#":
                symbol = WALL
            elif maze[r][c] == ".":
                symbol = PELLET
            elif maze[r][c] == "o":
                symbol = POWER
            else:
                symbol = "  "

            row.append(symbol)

        lines.append("".join(row))

    lines.extend([
        "",
        "WASD / ARROWS = MOVE",
        "Q = QUIT"
    ])

    # Keep the entire frame within the terminal.
    terminal_width = shutil.get_terminal_size((40, 24)).columns
    terminal_height = shutil.get_terminal_size((40, 24)).lines

    output = ["\033[H"]

    for line in lines[:terminal_height]:
        # Our emoji maze is deliberately narrower than the screen.
        output.append("\033[2K" + line[:terminal_width - 1] + "\n")

    output.append("\033[J")

    sys.stdout.write("".join(output))
    sys.stdout.flush()


def main():
    terminal = shutil.get_terminal_size((40, 24))

    # Two terminal columns per emoji cell.
    view_width = max(7, min(15, (terminal.columns - 2) // 2))
    view_height = max(7, min(13, terminal.lines - 10))

    score = 0
    high_score = 0
    lives = 3
    level = 1
    power_timer = 0
    direction = (0, 0)
    tick = 0

    maze, player, ghosts, ghost_starts = setup_level()

    old_settings = termios.tcgetattr(sys.stdin)

    try:
        tty.setcbreak(sys.stdin.fileno())

        sys.stdout.write("\033[2J\033[H\033[?25l")
        sys.stdout.flush()

        while lives > 0:
            key = get_key()

            if key == "q":
                break

            moves = {
                "w": (-1, 0),
                "s": (1, 0),
                "a": (0, -1),
                "d": (0, 1)
            }

            if key in moves:
                direction = moves[key]

            # Player movement
            dr, dc = direction
            nr = player[0] + dr
            nc = player[1] + dc

            if can_move(maze, nr, nc):
                player = (nr, nc)

            # Collect gems and power pellets
            r, c = player

            if maze[r][c] == ".":
                score += 10
                maze[r][c] = " "

            elif maze[r][c] == "o":
                score += 50
                maze[r][c] = " "
                power_timer = 60

            if power_timer > 0:
                power_timer -= 1

            # Ghost AI: chase or flee.
            tick += 1

            if tick % 2 == 0:
                for i in range(len(ghosts)):
                    ghost = ghosts[i]
                    route = find_path(maze, ghost, player)

                    if not route:
                        continue

                    if power_timer > 0:
                        gr, gc = ghost
                        choices = []

                        for ar, ac in [
                            (0, 1), (0, -1), (1, 0), (-1, 0)
                        ]:
                            nr, nc = gr + ar, gc + ac

                            if can_move(maze, nr, nc):
                                choices.append((nr, nc))

                        if choices:
                            ghosts[i] = max(
                                choices,
                                key=lambda p:
                                abs(p[0] - player[0]) +
                                abs(p[1] - player[1])
                            )
                    else:
                        ghosts[i] = route[0]

            # Collision detection
            for i, ghost in enumerate(ghosts):
                if ghost == player:
                    if power_timer > 0:
                        score += 200
                        ghosts[i] = ghost_starts[i]
                    else:
                        lives -= 1
                        player = (1, 1)
                        ghosts = ghost_starts[:]
                        direction = (0, 0)
                        power_timer = 0
                        time.sleep(0.5)
                        break

            high_score = max(high_score, score)

            # Check level completion
            remaining = sum(
                row.count(".") + row.count("o")
                for row in maze
            )

            if remaining == 0:
                level += 1
                maze, player, ghosts, ghost_starts = setup_level()
                direction = (0, 0)
                power_timer = 0

            draw(
                maze, player, ghosts,
                score, high_score, lives,
                level, power_timer,
                view_width, view_height
            )

            time.sleep(FRAME_DELAY)

    finally:
        termios.tcsetattr(
            sys.stdin,
            termios.TCSADRAIN,
            old_settings
        )
        sys.stdout.write("\033[?25h\033[0m\n")
        sys.stdout.flush()

    print("🌕 GAME OVER!")
    print("FINAL SCORE:", score)
    print("HIGH SCORE:", high_score)


if __name__ == "__main__":
    main()
