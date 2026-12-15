
import sys
import time
import random
import shutil
import tty
import termios
import select
from collections import deque

# ==========================================
# PAC-MAN 2.0 - GHOST PERSONALITY EDITION
# ==========================================

ROWS, COLS = 25, 31
FRAME = 0.14

PAC = "🌕"
GHOSTS = ["👹", "🧞‍♀️", "👾", "👻"]
NAMES = ["BLINKY", "PINKY", "INKY", "CLYDE"]

WALL = "🟦"
GEM = "💎"
POWER = "💠"

DIRECTIONS = [(0, 1), (0, -1), (1, 0), (-1, 0)]

# ------------------------------------------
# MAZE GENERATOR
# ------------------------------------------

def make_maze():
    maze = [["#" for _ in range(COLS)] for _ in range(ROWS)]
    maze[1][1] = " "

    stack = [(1, 1)]
    visited = {(1, 1)}

    while stack:
        r, c = stack[-1]
        choices = []

        for dr, dc in DIRECTIONS:
            nr, nc = r + dr * 2, c + dc * 2

            if 1 <= nr < ROWS - 1 and 1 <= nc < COLS - 1:
                if (nr, nc) not in visited:
                    choices.append((nr, nc, dr, dc))

        if choices:
            nr, nc, dr, dc = random.choice(choices)
            maze[r + dr][c + dc] = " "
            maze[nr][nc] = " "
            visited.add((nr, nc))
            stack.append((nr, nc))
        else:
            stack.pop()

    # Add extra corridors
    for _ in range(55):
        r = random.randrange(1, ROWS - 1)
        c = random.randrange(1, COLS - 1)
        if maze[r][c] == "#":
            maze[r][c] = " "

    for r in range(ROWS):
        for c in range(COLS):
            if maze[r][c] == " ":
                maze[r][c] = "."

    maze[1][1] = " "
    return maze


def walkable(maze, pos):
    r, c = pos
    return 0 <= r < ROWS and 0 <= c < COLS and maze[r][c] != "#"


def neighbors(maze, pos):
    r, c = pos
    return [
        (r + dr, c + dc)
        for dr, dc in DIRECTIONS
        if walkable(maze, (r + dr, c + dc))
    ]


def distance(maze, start, target):
    if start == target:
        return 0

    queue = deque([(start, 0)])
    seen = {start}

    while queue:
        pos, dist = queue.popleft()

        for nxt in neighbors(maze, pos):
            if nxt == target:
                return dist + 1
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, dist + 1))

    return 999


def shortest_step(maze, start, target):
    queue = deque([(start, [])])
    seen = {start}

    while queue:
        pos, path = queue.popleft()

        if pos == target:
            return path[0] if path else start

        for nxt in neighbors(maze, pos):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))

    return start


# ------------------------------------------
# GHOST PERSONALITIES
# ------------------------------------------

def ghost_move(index, maze, ghost, player, direction,
               blinky, frightened):

    options = neighbors(maze, ghost)

    if not options:
        return ghost

    # Avoid immediately reversing direction when possible.
    if len(options) > 1 and ghost == previous_positions[index]:
        pass

    # POWER MODE: everybody panics and runs away.
    if frightened:
        return max(
            options,
            key=lambda p: (
                distance(maze, p, player) + random.random() * 4
            )
        )

    # BLINKY: aggressive, but occasionally distracted.
    if index == 0:
        if random.random() < 0.16:
            return random.choice(options)

        return shortest_step(maze, ghost, player)

    # PINKY: tries to predict where Pac-Man is going.
    if index == 1:
        if random.random() < 0.30:
            return random.choice(options)

        dr, dc = direction
        target = (
            max(1, min(ROWS - 2, player[0] + dr * 4)),
            max(1, min(COLS - 2, player[1] + dc * 4))
        )

        if not walkable(maze, target):
            target = player

        if random.random() < 0.15:
            return random.choice(options)

        return shortest_step(maze, ghost, target)

    # INKY: explores and occasionally attempts an ambush.
    if index == 2:
        if random.random() < 0.72:
            return random.choice(options)

        target = blinky

        if random.random() < 0.5:
            dr, dc = direction
            target = (
                max(1, min(ROWS - 2, player[0] + dr * 3)),
                max(1, min(COLS - 2, player[1] + dc * 3))
            )

            if not walkable(maze, target):
                target = player

        return shortest_step(maze, ghost, target)

    # CLYDE: gets nervous when Pac-Man comes close.
    if index == 3:
        dist = distance(maze, ghost, player)

        if dist < 7:
            if random.random() < 0.75:
                return max(
                    options,
                    key=lambda p: distance(maze, p, player)
                )

            return random.choice(options)

        if random.random() < 0.65:
            return random.choice(options)

        return shortest_step(maze, ghost, player)

    return random.choice(options)


previous_positions = []


# ------------------------------------------
# LEVEL SETUP
# ------------------------------------------

def setup_level():
    maze = make_maze()

    player = (1, 1)

    spaces = [
        (r, c)
        for r in range(1, ROWS - 1)
        for c in range(1, COLS - 1)
        if maze[r][c] != "#" and (r, c) != player
    ]

    # Spawn ghosts far away from Pac-Man.
    spaces.sort(
        key=lambda p: distance(maze, player, p),
        reverse=True
    )

    starts = spaces[:4]

    for r, c in [
        (1, COLS - 2),
        (ROWS - 2, 1),
        (ROWS - 2, COLS - 2)
    ]:
        maze[r][c] = "o"

    return maze, player, starts[:], starts


# ------------------------------------------
# INPUT
# ------------------------------------------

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


# ------------------------------------------
# DISPLAY
# ------------------------------------------

def draw(maze, player, ghosts, score, high, lives,
         level, power, width, height, message):

    top = max(0, min(ROWS - height, player[0] - height // 2))
    left = max(0, min(COLS - width, player[1] - width // 2))

    lines = [
        "🌕 PAC-MAN 2.0",
        "SCORE:{} BEST:{}".format(score, high),
        "LIVES:{} LEVEL:{}".format("❤️" * lives, level),
        "POWER:{}".format("ACTIVE 💠" if power else "OFF"),
        message,
        ""
    ]

    for r in range(top, min(top + height, ROWS)):
        row = []

        for c in range(left, min(left + width, COLS)):
            pos = (r, c)

            if pos == player:
                symbol = PAC
            elif pos in ghosts:
                symbol = GHOSTS[ghosts.index(pos)]
            elif maze[r][c] == "#":
                symbol = WALL
            elif maze[r][c] == ".":
                symbol = GEM
            elif maze[r][c] == "o":
                symbol = POWER
            else:
                symbol = "  "

            row.append(symbol)

        lines.append("".join(row))

    lines.extend(["", "WASD / ARROWS: MOVE", "Q: QUIT"])

    height_limit = shutil.get_terminal_size((40, 24)).lines

    sys.stdout.write("\033[H")

    for line in lines[:height_limit]:
        sys.stdout.write("\033[2K" + line + "\n")

    sys.stdout.write("\033[J")
    sys.stdout.flush()


# ------------------------------------------
# GAME ENGINE
# ------------------------------------------

def main():
    global previous_positions

    terminal = shutil.get_terminal_size((40, 24))

    width = max(7, min(15, (terminal.columns - 2) // 2))
    height = max(7, min(12, terminal.lines - 10))

    score = 0
    high = 0
    lives = 3
    level = 1
    power_timer = 0
    direction = (0, 0)
    tick = 0
    grace = 0
    message = "GOOD LUCK!"

    maze, player, ghosts, starts = setup_level()
    previous_positions = ghosts[:]

    old_settings = termios.tcgetattr(sys.stdin)

    try:
        tty.setcbreak(sys.stdin.fileno())

        sys.stdout.write("\033[2J\033[H\033[?25l")
        sys.stdout.flush()

        while lives > 0:
            tick += 1
            key = get_key()

            if key == "q":
                break

            controls = {
                "w": (-1, 0),
                "s": (1, 0),
                "a": (0, -1),
                "d": (0, 1)
            }

            if key in controls:
                direction = controls[key]

            # Pac-Man moves at a steady pace.
            if tick % 2 == 0:
                nr = player[0] + direction[0]
                nc = player[1] + direction[1]

                if walkable(maze, (nr, nc)):
                    player = (nr, nc)

            # Collect gems.
            r, c = player

            if maze[r][c] == ".":
                score += 10
                maze[r][c] = " "
                message = "+10 GEMS!"

            elif maze[r][c] == "o":
                score += 50
                maze[r][c] = " "
                power_timer = 65
                message = "GHOSTS ARE SCARED!"

            if power_timer > 0:
                power_timer -= 1

            # Ghosts move every 3 ticks.
            if tick % 3 == 0:
                old_positions = ghosts[:]

                for i in range(len(ghosts)):
                    ghosts[i] = ghost_move(
                        i,
                        maze,
                        ghosts[i],
                        player,
                        direction,
                        ghosts[0],
                        power_timer > 0
                    )

                previous_positions = old_positions

            # Brief protection after losing a life.
            if grace > 0:
                grace -= 1

            # Ghost collision.
            if grace == 0:
                for i, ghost in enumerate(ghosts):
                    if ghost == player:
                        if power_timer > 0:
                            score += 200
                            ghosts[i] = starts[i]
                            message = "GHOST EATEN! +200"
                        else:
                            lives -= 1
                            player = (1, 1)
                            ghosts = starts[:]
                            direction = (0, 0)
                            power_timer = 0
                            grace = 18
                            message = "OUCH! TAKE A BREATHER!"
                            break

            high = max(high, score)

            # New level.
            remaining = sum(
                row.count(".") + row.count("o")
                for row in maze
            )

            if remaining == 0:
                level += 1
                maze, player, ghosts, starts = setup_level()
                direction = (0, 0)
                power_timer = 0
                grace = 15
                message = "LEVEL {}!".format(level)
                previous_positions = ghosts[:]

            draw(
                maze, player, ghosts,
                score, high, lives, level,
                power_timer > 0,
                width, height, message
            )

            time.sleep(FRAME)

    finally:
        termios.tcsetattr(
            sys.stdin, termios.TCSADRAIN, old_settings
        )
        sys.stdout.write("\033[?25h\033[0m\n")
        sys.stdout.flush()

    print("GAME OVER!")
    print("FINAL SCORE:", score)
    print("HIGH SCORE:", high)


if __name__ == "__main__":
    main()
