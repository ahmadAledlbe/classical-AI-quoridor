"""Computer players.

    Easy   greedy_ai   (random_ai is also provided, used in the experiments)
    Medium medium_ai   minimax, fixed depth 3
    Hard   hard_ai     minimax + alpha-beta + iterative deepening, 2 s per move

Every AI takes a Game and returns a legal move. They work on a copy, so the
game passed in is never changed.
"""
import random
import time

from game import GOAL_ROW

WIN = 10000                    # score of a won game
INF = float('inf')
MAX_DEPTH = 20
DEFAULT_WEIGHTS = {'path': 10, 'walls': 2, 'mobility': 0.5}


# ---------------------------------------------------------------- evaluation
def evaluate(game, me, weights):
    """Score of the position for player `me` (higher is better for `me`).

    path      opponent's shortest path minus mine (the main feature)
    walls     my walls left minus the opponent's (a wall in hand is worth something)
    mobility  my number of pawn moves minus the opponent's
    """
    opp = 1 - me
    score = weights['path'] * (game.path_length(opp) - game.path_length(me))
    score += weights['walls'] * (game.walls_left[me] - game.walls_left[opp])
    score += weights['mobility'] * (len(game.pawn_moves(me)) - len(game.pawn_moves(opp)))
    return score


# ---------------------------------------------------------------- search
class TimeUp(Exception):
    """Raised inside a search when the time limit is over."""


class Search:
    """Settings and counters shared by all nodes of one search."""

    def __init__(self, prune, weights, deadline=None):
        self.prune = prune            # True: alpha-beta, False: plain minimax
        self.weights = weights
        self.deadline = deadline      # time.time() value, or None for no limit
        self.nodes = 0

    def tick(self):
        self.nodes += 1
        if self.deadline is not None and time.time() > self.deadline:
            raise TimeUp


def ordered_moves(game):
    """Legal moves worth searching, best guesses first (good ordering = more pruning):
    pawn moves toward the goal, then walls that hurt the opponent the most."""
    player = game.turn
    goal = GOAL_ROW[player]
    steps = sorted(game.pawn_moves(player), key=lambda cell: abs(cell[0] - goal))
    return ([('move', r, c) for r, c in steps]
            + [('wall',) + wall for wall in game.useful_walls()])


def minimax(game, depth, alpha, beta, me, search):
    """Minimax value for player `me`; `me` maximizes and the opponent minimizes.
    With search.prune the alpha-beta cut-offs are used."""
    search.tick()
    if game.winner is not None:                  # prefer quick wins, slow losses
        return (WIN + depth) if game.winner == me else -(WIN + depth)
    if game.is_repetition():                     # repeating a position counts as a draw,
        return 0                                 # so the side that is ahead avoids it
    if depth == 0:
        return evaluate(game, me, search.weights)

    maximizing = game.turn == me
    best = -INF if maximizing else INF
    for move in ordered_moves(game):
        game.do(move)
        score = minimax(game, depth - 1, alpha, beta, me, search)
        game.undo()
        if maximizing:
            best = max(best, score)
            alpha = max(alpha, best)
        else:
            best = min(best, score)
            beta = min(beta, best)
        if search.prune and beta <= alpha:
            break
    return best


def root_search(game, depth, search, moves):
    """Try every move in `moves` and return (best move, its score)."""
    me = game.turn
    best_move, best_score = moves[0], -INF
    for move in moves:
        game.do(move)
        score = minimax(game, depth - 1, best_score, INF, me, search)
        game.undo()
        if score > best_score:
            best_move, best_score = move, score
    return best_move, best_score


# ---------------------------------------------------------------- the AI levels
def random_ai(game):
    """Random pawn move; with 20% chance a random legal wall instead."""
    player = game.turn
    if game.walls_left[player] > 0 and random.random() < 0.2:
        for _ in range(20):
            wall = (random.choice('HV'), random.randrange(8), random.randrange(8))
            if game.wall_problem(wall) is None:
                return ('wall',) + wall
    return ('move',) + random.choice(game.pawn_moves(player))


def greedy_ai(game):
    """Easy: step to the square with the shortest remaining path (ties are random)."""
    game = game.copy()
    player = game.turn
    best, best_length = [], INF
    for cell in game.pawn_moves(player):
        game.do(('move',) + cell)
        length = game.path_length(player)
        game.undo()
        if length < best_length:
            best, best_length = [cell], length
        elif length == best_length:
            best.append(cell)
    return ('move',) + random.choice(best)


def minimax_ai(game, depth=3, prune=False, weights=None, info=None):
    """Fixed-depth minimax. `info`, if given, receives the node count."""
    game = game.copy()
    search = Search(prune, weights or DEFAULT_WEIGHTS)
    move, _ = root_search(game, depth, search, ordered_moves(game))
    if info is not None:
        info['nodes'] = search.nodes
    return move


def medium_ai(game, depth=3, weights=None, info=None):
    """Medium: plain minimax (no pruning), fixed depth."""
    return minimax_ai(game, depth, False, weights, info)


def hard_ai(game, time_limit=2.0, weights=None, info=None):
    """Hard: alpha-beta + iterative deepening inside a time limit.
    `info`, if given, receives the depth reached and the node count."""
    game = game.copy()
    search = Search(True, weights or DEFAULT_WEIGHTS, time.time() + time_limit)
    moves = ordered_moves(game)
    best, depth = moves[0], 0               # a legal move is ready even if time runs out
    try:
        while depth < MAX_DEPTH:
            move, score = root_search(game, depth + 1, search, moves)
            best, depth = move, depth + 1
            moves.remove(move)
            moves.insert(0, move)           # search the best move first at the next depth
            if abs(score) >= WIN:           # forced win or loss found, no need to go deeper
                break
    except TimeUp:
        pass                                # keep the result of the last finished depth
    if info is not None:
        info.update(depth=depth, nodes=search.nodes)
    return best


AI_LEVELS = {'Easy': greedy_ai, 'Medium': medium_ai, 'Hard': hard_ai}
