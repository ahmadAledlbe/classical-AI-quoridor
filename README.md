# Quoridor with Classical AI (CSE472s, Fall 2026)

Two-player Quoridor on a 9x9 board with a Pygame interface and three computer levels.

**Demo video:** <paste link here>

## Screenshots
<add screenshots here>

## Install and run
```
pip install -r requirements.txt
python main.py
```
Python 3.9+ is required.

## Controls
- Pick a mode in the menu: Human vs Human, or Human vs Computer (Easy / Medium / Hard).
- **Move:** click a square marked with a dot.
- **Wall:** hover over a gap between squares (pale = legal, red = illegal) and click.
- **U** undo, **R** reset, **Esc** back to the menu (the buttons on the right do the same).
- In Human vs Computer you play Blue (bottom) and move first.

## Project structure
| File | Purpose |
|---|---|
| `game.py` | Rules, state, BFS path rule, jumps, undo (no UI, no AI) |
| `ai.py` | Evaluation function, minimax, alpha-beta, iterative deepening, the three levels |
| `gui.py` | Pygame menu, board, mouse controls |
| `main.py` | Entry point |
| `experiments.py` | Win rates, strength, pruning and depth experiments for the report |
| `test_game.py` | Unit tests (`python -m unittest -v`) |

## AI levels
- **Easy:** greedy, steps along the shortest path (`random_ai` is also available).
- **Medium:** minimax, fixed depth 3.
- **Hard:** minimax + alpha-beta + iterative deepening, 2 s per move, with move ordering
  (previous best move first, pawn moves toward the goal, then walls that lengthen the opponent's path most).
- **Evaluation:** `10 * (opponent path - my path) + 2 * (my walls - opponent walls) + 0.5 * (my moves - opponent moves)`.
  Weights are in `ai.DEFAULT_WEIGHTS`.
- To keep the search small, the AI only considers walls that lengthen the opponent's shortest path.

## Experiments
```
python experiments.py winrates   # Easy/Medium/Hard matches
python experiments.py strength   # Hard vs Random and vs Greedy
python experiments.py pruning    # nodes with / without alpha-beta
python experiments.py depth      # depth reached by Hard
python experiments.py weights    # example where a weight changes the decision
```
Add `--games 10` for a quick test, or `--workers 4` to play games in parallel (use at most cores - 1). Charts are saved as PNG files.
