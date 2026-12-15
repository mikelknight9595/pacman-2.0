
import os
import sys
import time
import random
import shutil
import tty
import termios
import select
from collections import deque

# ==========================================
# PAC-MAN 2.0 — IPHONE MEGA ARCADE
# ==========================================

WALL = "🟦"
PELLET = "💎"
POWER = "💠"
PAC = "🌕"
GHOST = ["👻", "👻", "👻", "👻"]

ROWS = 25
COLS = 31

def make_maze():
    maze = [["#" for _ in range(COLS)] for _ in range(ROWS)]

    start = (1, 1)
    maze[1][1] = " "

    stack = [start]
    visited = {start}

    directions = [(0, 2), (0, -2), (2, 0), (-2, 0)]

    while stack:
        r, c = stack[-1]
        options = []

        for dr, dc in directions:
            nr, nc = r + dr, c + dc

            if 1 <= nr < ROWS - 1 and 1 <= nc < COLS - 1:
                if (nr, nc) not in visited:
                    options.append((nr, nc, dr, dc))

        if options:
            nr, nc, dr, dc = random.choice(options)
            maze[r + dr // 2][c + dc // 2] = " "
            maze[nr][nc] = " "
            visited.add((nr, nc))
            stack.append((nr, nc))
        else:
            stack.pop()

    # Extra connecting passages
    for _ in range(45):
        r = random.randrange(1, ROWS - 1)
        c = random.randrange(1, COLS - 1)

        if maze[r][c] == "#":
            if random.random() < 0.5:
                maze[r][c] = " "

    # Fill all reachable spaces with gems
    for r in range(ROWS):
        for c in range(COLS):
            if maze[r][c] == " ":
                maze[r][c] = "."

    maze[1][1] = " "
    return maze


def walkable(maze, r, c):
    return (
        0 <= r < ROWS
        and 0 <= c < COLS
        and maze[r][c] != "#"
    )


def find_path(maze, start, target):
    queue = deque([(start, [])])
    seen = {start}

    while queue:
        pos, path = queue.popleft()

        if pos == target:
            return path

        r, c = pos

        for dr, dc in [(0,1), (0,-1), (1,0), (-1,0)]:
            nr, nc = r + dr, c + dc
            nxt = (nr, nc)

            if walkable(maze, nr, nc) and nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))

    return []


def get_ghost_starts(maze):
    center = (ROWS // 2, COLS // 2)

    spaces = [
        (r, c)
        for r in range(ROWS)
        for c in range(COLS)
        if walkable(maze, r, c)
        and (r, c) != (1, 1)
    ]

    spaces.sort(
        key=lambda p: abs(p[0] - center[0]) +
                      abs(p[1] - center[1])
    )

    chosen = []

    for pos in spaces:
        if all(
            abs(pos[0] - other[0]) +
            abs(pos[1] - other[1]) >= 2
            for other in chosen
        ):
            chosen.append(pos)

        if len(chosen) == 4:
            break

    return chosen


def camera_view(player, width, height):
    r, c = player

    top = max(0, min(ROWS - height, r - height // 2))
    left = max(0, min(COLS - width, c - width // 2))

    return top, left


def draw(maze, player, ghosts, score, lives,
         level, power_timer, high_score, width, height):

    top, left = camera_view(player, width, height)

    lines = []

    lines.append("🌕 PAC-MAN 2.0")
    lines.append(
        f"SCORE:{score}  HIGH:{high_score}"
    )
    lines.append(
        f"LIVES:{'❤️' * lives}  LV:{level}"
    )

    if power_timer > 0:
        lines.append("💠 POWER MODE ACTIVE!")

    lines.append("")

    for r in range(top, top + height):
        row = []

        for c in range(left, left + width):
            pos = (r, c)

            if pos == player:
                symbol = PAC
            elif pos in ghosts:
                symbol = GHOST[ghosts.index(pos)]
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

    lines.append("")
    lines.append("WASD / ARROWS = MOVE")
    lines.append("Q = QUIT")

    # Fixed screen update — no repeated scrolling
    output = "\033[H" + "\n".join(lines)
    sys.stdout.write(output)
    sys.stdout.flush()


def get_key():
    if select.select([sys.stdin], [], [], 0)[0]:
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

    return ""


def new_level():
    maze = make_maze()

    # Power pellets in distant reachable corners
    for r, c in [
        (1, COLS - 2),
        (ROWS - 2, 1),
        (ROWS - 2, COLS - 2)
    ]:
        maze[r][c] = "o"

    player = (1, 1)
    ghosts = get_ghost_starts(maze)

    return maze, player, ghosts, ghosts[:]


def main():
    term_width, term_height = shutil.get_terminal_size((40, 24))

    # Each emoji occupies approximately two terminal columns
    view_width = max(7, min(15, (term_width - 2) // 2))
    view_height = max(7, min(13, term_height - 9))

    score = 0
    high_score = 0
    lives = 3
    level = 1
    power_timer = 0
    tick = 0
    direction = (0, 0)

    maze, player, ghosts, ghost_starts = new_level()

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

            # Move Pac-Man
            dr, dc = direction
            nr = player[0] + dr
            nc = player[1] + dc

            if walkable(maze, nr, nc):
                player = (nr, nc)

            # Collect items
            r, c = player

            if maze[r][c] == ".":
                score += 10
                maze[r][c] = " "

            elif maze[r][c] == "o":
                score += 50
                maze[r][c] = " "
                power_timer = 50

            if power_timer > 0:
                power_timer -= 1

            # Ghost movement
            tick += 1

            if tick % 2 == 0:
                for i in range(len(ghosts)):
                    gr, gc = ghosts[i]

                    route = find_path(
                        maze, ghosts[i], player
                    )

                    if not route:
                        continue

                    if power_timer > 0:
                        options = []

                        for ar, ac in [
                            (0, 1), (0, -1),
                            (1, 0), (-1, 0)
                        ]:
                            p = (gr + ar, gc + ac)

                            if walkable(maze, *p):
                                options.append(p)

                        if options:
                            ghosts[i] = random.choice(options)
                    else:
                        ghosts[i] = route[0]

            # Ghost collisions
            for i in range(len(ghosts)):
                if ghosts[i] == player:
                    if power_timer > 0:
                        score += 200
                        ghosts[i] = ghost_starts[i]
                    else:
                        lives -= 1
                        player = (1, 1)
                        ghosts = ghost_starts[:]
                        power_timer = 0
                        direction = (0, 0)
                        time.sleep(0.5)
                        break

            high_score = max(high_score, score)

            # Level complete
            remaining = sum(
                row.count(".") + row.count("o")
                for row in maze
            )

            if remaining == 0:
                level += 1
                maze, player, ghosts, ghost_starts = new_level()
                direction = (0, 0)
                power_timer = 0

            draw(
                maze, player, ghosts,
                score, lives, level,
                power_timer, high_score,
                view_width, view_height
            )

            time.sleep(0.13)

    finally:
        termios.tcsetattr(
            sys.stdin, termios.TCSADRAIN, old_settings
        )
        sys.stdout.write("\033[?25h\033[0m\n")
        sys.stdout.flush()

    print("\n🌕 GAME OVER!")
    print(f"🏆 FINAL SCORE: {score}")
    print(f"⭐ HIGH SCORE: {high_score}")


if __name__ == "__main__":
    main()
