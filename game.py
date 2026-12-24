"""Quoridor rules and game state. No UI and no AI code lives here.

A move is a tuple:
    ('move', row, col)          move the pawn to square (row, col)
    ('wall', 'H' or 'V', r, c)  place a wall

Wall anchor (r, c), with r and c in 0..7, is the corner shared by the squares
(r, c), (r, c+1), (r+1, c) and (r+1, c+1):
    'H' wall: lies below row r and covers columns c and c+1.
    'V' wall: lies right of column c and covers rows r and r+1.
"""
from collections import Counter, deque

SIZE = 9
WALLS_PER_PLAYER = 10
START = [(8, 4), (0, 4)]      # player 0 starts at the bottom, player 1 at the top
GOAL_ROW = [0, 8]             # player 0 walks up, player 1 walks down
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def on_board(cell):
    return 0 <= cell[0] < SIZE and 0 <= cell[1] < SIZE


def wall_edges(wall):
    """The two square-to-square edges a wall blocks (stored in both directions)."""
    orientation, r, c = wall
    if orientation == 'H':
        pairs = [((r, c), (r + 1, c)), ((r, c + 1), (r + 1, c + 1))]
    else:
        pairs = [((r, c), (r, c + 1)), ((r + 1, c), (r + 1, c + 1))]
    return pairs + [(b, a) for a, b in pairs]


class Game:
    def __init__(self):
        self.pawns = list(START)
        self.walls_left = [WALLS_PER_PLAYER, WALLS_PER_PLAYER]
        self.walls = set()      # placed walls as (orientation, r, c)
        self.blocked = set()    # blocked edges as (square, square)
        self.turn = 0
        self.winner = None
        self.history = []       # (move, player, old pawn square), used by undo()
        self.seen = Counter({self.key(): 1})   # how often each position has occurred

    def copy(self):
        """Independent copy of the position (without history), used by the AI."""
        g = Game()
        g.pawns = list(self.pawns)
        g.walls_left = list(self.walls_left)
        g.walls = set(self.walls)
        g.blocked = set(self.blocked)
        g.turn = self.turn
        g.winner = self.winner
        g.seen = Counter(self.seen)
        return g

    def key(self):
        """Identifies the position (pawns, walls, whose turn) to detect repetitions."""
        return (tuple(self.pawns), frozenset(self.walls), self.turn)

    def is_repetition(self):
        """True if the current position has already occurred before."""
        return self.seen[self.key()] > 1

    # ------------------------------------------------------------ walls
    def _add_wall(self, wall):
        self.walls.add(wall)
        self.blocked.update(wall_edges(wall))

    def _remove_wall(self, wall):
        self.walls.remove(wall)
        self.blocked.difference_update(wall_edges(wall))

    def wall_fits(self, wall):
        """True if the wall is on the board and does not overlap or cross another wall."""
        orientation, r, c = wall
        if not (0 <= r < SIZE - 1 and 0 <= c < SIZE - 1):
            return False
        if wall in self.walls:
            return False
        other = 'V' if orientation == 'H' else 'H'
        if (other, r, c) in self.walls:                        # crossing
            return False
        dr, dc = (0, 1) if orientation == 'H' else (1, 0)
        if (orientation, r - dr, c - dc) in self.walls:        # overlapping
            return False
        if (orientation, r + dr, c + dc) in self.walls:
            return False
        return True

    def wall_distances(self, wall):
        """Put the wall down temporarily and return both players' shortest path
        lengths, or None if it would completely block a player (path rule).
        The wall must already fit (see wall_fits)."""
        self._add_wall(wall)
        dists = (self.path_length(0), self.path_length(1))
        self._remove_wall(wall)
        return None if None in dists else dists

    def wall_problem(self, wall):
        """Why the player to move cannot place this wall, or None if it is legal."""
        if self.walls_left[self.turn] == 0:
            return "No walls left"
        if not self.wall_fits(wall):
            return "Walls cannot overlap or cross"
        if self.wall_distances(wall) is None:
            return "That wall blocks a path"
        return None

    # ------------------------------------------------------------ paths
    def can_step(self, a, b):
        """One orthogonal step from a to b: on the board and no wall between."""
        return on_board(b) and (a, b) not in self.blocked

    def shortest_path(self, player):
        """BFS from the player's pawn to the goal row (pawns are ignored).
        Returns the list of squares, or None if there is no path."""
        start, goal = self.pawns[player], GOAL_ROW[player]
        parent = {start: None}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell[0] == goal:
                path = []
                while cell is not None:
                    path.append(cell)
                    cell = parent[cell]
                return path[::-1]
            for dr, dc in DIRECTIONS:
                nxt = (cell[0] + dr, cell[1] + dc)
                if nxt not in parent and self.can_step(cell, nxt):
                    parent[nxt] = cell
                    queue.append(nxt)
        return None

    def path_length(self, player):
        path = self.shortest_path(player)
        return None if path is None else len(path) - 1

    # ------------------------------------------------------------ moves
    def pawn_moves(self, player):
        """Squares the player's pawn can move to, including jumps."""
        me, opp = self.pawns[player], self.pawns[1 - player]
        moves = []
        for dr, dc in DIRECTIONS:
            front = (me[0] + dr, me[1] + dc)
            if not self.can_step(me, front):
                continue
            if front != opp:
                moves.append(front)
                continue
            behind = (front[0] + dr, front[1] + dc)
            if self.can_step(front, behind):
                moves.append(behind)                          # straight jump
            else:
                for sr, sc in ((dc, dr), (-dc, -dr)):         # diagonal jump
                    side = (front[0] + sr, front[1] + sc)
                    if self.can_step(front, side):
                        moves.append(side)
        return moves

    def is_legal(self, move):
        if self.winner is not None:
            return False
        if move[0] == 'move':
            return (move[1], move[2]) in self.pawn_moves(self.turn)
        return self.wall_problem(move[1:]) is None

    def useful_walls(self):
        """Legal walls that lengthen the opponent's shortest path, best first.
        Used by the AI to keep the number of wall moves small."""
        me, opp = self.turn, 1 - self.turn
        if self.walls_left[me] == 0:
            return []
        path = self.shortest_path(opp)
        old_length = len(path) - 1
        candidates = set()
        for a, b in zip(path, path[1:]):          # walls that cut one step of that path
            if a[0] != b[0]:
                r = min(a[0], b[0])
                candidates |= {('H', r, a[1]), ('H', r, a[1] - 1)}
            else:
                c = min(a[1], b[1])
                candidates |= {('V', a[0], c), ('V', a[0] - 1, c)}
        scored = []
        for wall in candidates:
            if not self.wall_fits(wall):
                continue
            dists = self.wall_distances(wall)
            if dists is not None and dists[opp] > old_length:
                scored.append((dists[opp] - dists[me], wall))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [wall for _, wall in scored]

    # ------------------------------------------------------------ play
    def do(self, move):
        """Play a move for the player whose turn it is (the move is not checked)."""
        player = self.turn
        self.history.append((move, player, self.pawns[player]))
        if move[0] == 'move':
            self.pawns[player] = (move[1], move[2])
            if move[1] == GOAL_ROW[player]:
                self.winner = player
        else:
            self._add_wall(move[1:])
            self.walls_left[player] -= 1
        self.turn = 1 - player
        self.seen[self.key()] += 1

    def undo(self):
        self.seen[self.key()] -= 1
        move, player, old_square = self.history.pop()
        if move[0] == 'move':
            self.pawns[player] = old_square
        else:
            self._remove_wall(move[1:])
            self.walls_left[player] += 1
        self.turn = player
        self.winner = None
