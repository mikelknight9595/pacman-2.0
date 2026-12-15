
import os
import sys
import time
import random
import shutil
import tty
import termios
import select
from collections import deque

# ISH PAC-MAN MEGA ARCADE
# Controls: WASD or arrow keys | Q quits

WALL = "🟦"
PELLET = "💎"
POWER = "💠"
PAC = "🌕"
GHOSTS = ["👻", "👻", "👻", "👻"]

LEVEL = [
"###############################",
"#........#.........#..........#",
"#.####.#.#.#####.#.#.#######..#",
"#......#...#.....#...#.........#",
"######.#####.###.#####.#########",
"#......#.....#.#.....#.........#",
"#.####.#.#####.#####.#.#######.#",
"#.#....#.......#.....#.......#.#",
"#.#.##########.#.###########.#.#",
"#.#............#.............#.#",
"#.############.#############.#.#",
"#.............. ..............#.#",
"#####.#######.###.#######.#####.#",
"#.....#.....#...#...#.....#.....#",
"#.#####.###.#####.###.#####.###.#",
"#.......#.....#.....#.....#.....#",
"#######.#####.#.#####.#####.#####",
"#.......#.....#.....#.....#.....#",
"#.#####.#.#########.#.#####.###.#",
"#.....#.#.....#.....#.....#.....#",
"#####.#.#####.#.#########.#.#####",
"#.....#.......#...........#.....#",
"#.#########.#####.#########.###.#",
"#...............................#",
"###############################"
]

ROWS = len(LEVEL)
COLS = len(LEVEL[0])

def make_maze():
    maze = []
    for row in LEVEL:
        row = row.ljust(COLS, "#")[:COLS]
        maze.append(list(row))
    return maze

def clear():
    print("\033[H", end="")

def get_key():
    if select.select([sys.stdin], [], [], 0)[0]:
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            if select.select([sys.stdin], [], [], 0.01)[0]:
                ch += sys.stdin.read(1)
                if select.select([sys.stdin], [], [], 0.01)[0]:
                    ch += sys.stdin.read(1)
            return {
                "\x1b[A": "w",
                "\x1b[B": "s",
                "\x1b[C": "d",
                "\x1b[D": "a"
            }.get(ch, "")
        return ch.lower()
    return ""

def walkable(maze, r, c):
    return 0 <= r < ROWS and 0 <= c < COLS and maze[r][c] != "#"

def pathfind(maze, start, target):
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        pos, path = queue.popleft()
        if pos == target:
            return path
        r, c = pos
        for dr, dc in [(0,1),(0,-1),(1,0),(-1,0)]:
            nxt = (r+dr, c+dc)
            if nxt not in seen and walkable(maze, *nxt):
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))
    return []

def draw(maze, player, ghosts, score, lives, level, powered, high):
    screen = []
    for r in range(ROWS):
        line = []
        for c in range(COLS):
            pos = (r,c)
            if pos == player:
                line.append(PAC)
            elif pos in ghosts:
                line.append(GHOSTS[ghosts.index(pos)])
            elif maze[r][c] == "#":
                line.append(WALL)
            elif maze[r][c] == ".":
                line.append(PELLET)
            elif maze[r][c] == "o":
                line.append(POWER)
            else:
                line.append("  ")
        screen.append("".join(line))
    clear()
    print("\n".join(screen))
    print(f"\n SCORE: {score}   HIGH: {high}   LIVES: {'❤️ '*lives}")
    print(f" LEVEL: {level}   POWER: {'ON ⚡' if powered else 'OFF'}")
    print(" WASD / ARROWS to move | Q to quit")

def main():
    maze = make_maze()
    player = (1,1)
    ghost_starts = [(11,14),(11,15),(12,14),(12,15)]
    ghosts = ghost_starts[:]
    score = 0
    lives = 3
    level = 1
    powered = 0
    high = 0
    direction = (0,0)

    for r in range(ROWS):
        for c in range(COLS):
            if maze[r][c] == " ":
                maze[r][c] = "."

    for r,c in [(1,1),(1,COLS-2),(ROWS-2,1),(ROWS-2,COLS-2)]:
        maze[r][c] = "o"

    old_settings = termios.tcgetattr(sys.stdin)
    try:
        tty.setcbreak(sys.stdin.fileno())
        print("\033[2J\033[?25l", end="")
        while lives > 0:
            key = get_key()
            if key == "q":
                break

            moves = {
                "w": (-1,0), "s": (1,0),
                "a": (0,-1), "d": (0,1)
            }
            if key in moves:
                direction = moves[key]

            dr, dc = direction
            nr, nc = player[0]+dr, player[1]+dc

            if walkable(maze, nr, nc):
                player = (nr,nc)

            cell = maze[player[0]][player[1]]
            if cell == ".":
                score += 10
                maze[player[0]][player[1]] = " "
            elif cell == "o":
                score += 50
                maze[player[0]][player[1]] = " "
                powered = 45

            if powered > 0:
                powered -= 1

            for i, ghost in enumerate(ghosts):
                if random.random() < 0.8:
                    route = pathfind(maze, ghost, player)
                    if route:
                        if powered and random.random() < 0.65:
                            options = []
                            gr,gc = ghost
                            for ar,ac in [(0,1),(0,-1),(1,0),(-1,0)]:
                                p = (gr+ar,gc+ac)
                                if walkable(maze,*p):
                                    options.append(p)
                            if options:
                                ghosts[i] = random.choice(options)
                        else:
                            ghosts[i] = route[0]

            for i, ghost in enumerate(ghosts):
                if ghost == player:
                    if powered:
                        score += 200
                        ghosts[i] = ghost_starts[i]
                    else:
                        lives -= 1
                        player = (1,1)
                        ghosts = ghost_starts[:]
                        powered = 0
                        time.sleep(0.8)
                        break

            high = max(high, score)

            remaining = sum(row.count(".") + row.count("o") for row in maze)
            if remaining == 0:
                level += 1
                maze = make_maze()
                player = (1,1)
                ghosts = ghost_starts[:]
                powered = 0

            draw(maze, player, ghosts, score, lives, level, powered, high)
            time.sleep(0.12)

    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        print("\033[?25h\033[0m")

    print("\nGAME OVER!")
    print(f"FINAL SCORE: {score}")
    print(f"HIGH SCORE: {high}")

if __name__ == "__main__":
    main()
