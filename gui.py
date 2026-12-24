"""Pygame interface: menu, board drawing and mouse controls."""
import math
import threading

import pygame

import ai
from game import Game, SIZE

# ---- layout
CELL, GAP, MARGIN = 54, 12, 30
BOARD = SIZE * CELL + (SIZE - 1) * GAP
PANEL_X = MARGIN * 2 + BOARD
PANEL_W = 236
WIDTH, HEIGHT = PANEL_X + PANEL_W + 14, BOARD + MARGIN * 2

# ---- players: player 0 (Blue, bottom) moves first; in Human vs Computer the computer is Red
NAMES = ['Blue', 'Red']
HUMAN, COMPUTER = 0, 1

# ---- colours: a walnut board with maple walls, on a plain grey table
TABLE = (226, 225, 220)
INK = (38, 36, 34)
MUTED = (108, 104, 98)
RULE = (188, 185, 178)
BOARD_COLOR = (66, 43, 30)       # also the grooves between squares
CELL_COLOR = (143, 98, 64)
CELL_EDGE = (162, 115, 78)
WALL_COLOR = (232, 201, 142)
WALL_EDGE = (166, 128, 76)
BAD_COLOR = (206, 72, 58)
PAWN_COLORS = [(46, 95, 148), (170, 55, 45)]
WHITE = (250, 248, 243)

UI_FONTS = 'segoeui,helveticaneue,helvetica,liberationsans,dejavusans'
TITLE_FONTS = 'georgia,liberationserif,dejavuserif'

ALL_WALLS = [(o, r, c) for o in 'HV' for r in range(SIZE - 1) for c in range(SIZE - 1)]


# ---------------------------------------------------------------- geometry
def cell_rect(cell):
    return pygame.Rect(MARGIN + cell[1] * (CELL + GAP), MARGIN + cell[0] * (CELL + GAP), CELL, CELL)


def wall_rect(wall):
    orientation, r, c = wall
    x, y = MARGIN + c * (CELL + GAP), MARGIN + r * (CELL + GAP)
    if orientation == 'H':
        return pygame.Rect(x, y + CELL, 2 * CELL + GAP, GAP)
    return pygame.Rect(x + CELL, y, GAP, 2 * CELL + GAP)


def cell_at(pos):
    """The square under the mouse, or None (the gaps between squares are not squares)."""
    col, dx = divmod(pos[0] - MARGIN, CELL + GAP)
    row, dy = divmod(pos[1] - MARGIN, CELL + GAP)
    if 0 <= row < SIZE and 0 <= col < SIZE and dx < CELL and dy < CELL:
        return (row, col)
    return None


def wall_at(pos):
    """The wall whose slot is under the mouse, or None."""
    hits = [w for w in ALL_WALLS if wall_rect(w).collidepoint(pos)]
    if not hits:
        return None
    return min(hits, key=lambda w: math.dist(wall_rect(w).center, pos))


def font(size, bold=False, names=UI_FONTS):
    return pygame.font.SysFont(names, size, bold=bold)


def draw_wall(screen, rect):
    """A wooden wall piece with a small shadow, so it looks like it sits in the groove."""
    pygame.draw.rect(screen, (35, 22, 15), rect.move(2, 3), border_radius=2)
    pygame.draw.rect(screen, WALL_COLOR, rect, border_radius=2)
    pygame.draw.rect(screen, WALL_EDGE, rect, 1, border_radius=2)


def make_pawn(color, radius):
    """A pawn seen from above, drawn large and scaled down to get smooth edges."""
    k = 4
    size = (radius * 2 + 6) * k
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    c, r = size // 2 - 2 * k, radius * k
    pygame.draw.circle(surface, (0, 0, 0, 80), (c + 3 * k, c + 4 * k), r)
    pygame.draw.circle(surface, [v * 2 // 3 for v in color], (c, c), r)
    pygame.draw.circle(surface, color, (c, c), r - 2 * k)
    pygame.draw.circle(surface, [min(255, v + 45) for v in color], (c - r // 4, c - r // 4), r // 3)
    return pygame.transform.smoothscale(surface, (size // k, size // k))


class Button:
    """A plain list row: label on the left, keyboard shortcut on the right."""

    def __init__(self, rect, label, action, key='', note='', enabled=lambda: True):
        self.rect, self.label, self.action = pygame.Rect(rect), label, action
        self.key, self.note, self.enabled = key, note, enabled

    def hovered(self):
        return self.enabled() and self.rect.collidepoint(pygame.mouse.get_pos())

    def draw(self, screen, label_font, small):
        hover = self.hovered()
        if hover:
            pygame.draw.rect(screen, WHITE, self.rect, border_radius=3)
        pygame.draw.line(screen, RULE, self.rect.bottomleft, self.rect.bottomright)
        label = label_font.render(self.label, True, INK if self.enabled() else RULE)
        y = self.rect.y + 16 if self.note else self.rect.centery
        screen.blit(label, label.get_rect(midleft=(self.rect.x + 8, y)))
        if self.note:
            note = small.render(self.note, True, MUTED)
            screen.blit(note, note.get_rect(midleft=(self.rect.x + 8, self.rect.y + 39)))
        if self.key:
            key = small.render(self.key, True, MUTED if self.enabled() else RULE)
            screen.blit(key, key.get_rect(midright=(self.rect.right - 8, self.rect.centery)))


# ---------------------------------------------------------------- application
class App:
    def __init__(self):
        pygame.display.init()    # display and fonts only, no audio needed
        pygame.font.init()
        pygame.display.set_caption('Quoridor')
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.font = font(17)
        self.bold = font(19, bold=True)
        self.small = font(14)
        self.title = font(58, names=TITLE_FONTS)
        self.pawns = [make_pawn(color, CELL // 2 - 9) for color in PAWN_COLORS]
        self.cursor = None

        self.state = 'menu'          # 'menu' or 'game'
        self.game = Game()
        self.ai_name = None          # None = Human vs Human, else 'Easy' / 'Medium' / 'Hard'
        self.job = None              # the computer's move while it is thinking
        self.message = ''

        modes = [('Two players', None, 'Take turns on this computer'),
                 ('Easy computer', 'Easy', 'Walks the shortest path'),
                 ('Medium computer', 'Medium', 'Looks a few moves ahead'),
                 ('Hard computer', 'Hard', 'Searches for about 2 seconds a move')]
        self.menu_buttons = [
            Button((70, 210 + 58 * i, 340, 56), label, lambda m=mode: self.start(m), note=note)
            for i, (label, mode, note) in enumerate(modes)]
        x, y = PANEL_X, HEIGHT // 2 + 8
        self.game_buttons = [
            Button((x, y, PANEL_W, 34), 'Undo move', self.undo, 'U',
                   enabled=lambda: self.job is None and bool(self.game.history)),
            Button((x, y + 36, PANEL_W, 34), 'New game', self.reset, 'R'),
            Button((x, y + 72, PANEL_W, 34), 'Back to menu', self.open_menu, 'Esc')]

    # ------------------------------------------------------------ actions
    def start(self, ai_name):
        self.ai_name = ai_name
        self.reset()
        self.state = 'game'

    def reset(self):
        self.game = Game()
        self.job = None              # a computer still thinking is ignored
        self.message = ''

    def open_menu(self):
        self.job = None
        self.state = 'menu'

    def undo(self):
        """Take back the last move (in Human vs Computer: back to the human's turn)."""
        if self.job is not None:
            return
        if self.game.history:
            self.game.undo()
        if self.ai_name and self.game.turn != HUMAN and self.game.history:
            self.game.undo()
        self.message = ''

    def human_can_play(self):
        return (self.state == 'game' and self.game.winner is None and self.job is None
                and (self.ai_name is None or self.game.turn == HUMAN))

    def on_click(self, pos):
        buttons = self.menu_buttons if self.state == 'menu' else self.game_buttons
        for button in buttons:
            if button.rect.collidepoint(pos):
                button.action()
                return
        if not self.human_can_play():
            return
        cell = cell_at(pos)
        if cell:
            if cell in self.game.pawn_moves(self.game.turn):
                self.game.do(('move',) + cell)
                self.message = ''
            else:
                self.message = 'Invalid move'
            return
        wall = wall_at(pos)
        if wall:
            problem = self.game.wall_problem(wall)
            if problem:
                self.message = problem
            else:
                self.game.do(('wall',) + wall)
                self.message = ''

    def update_ai(self):
        """Run the computer's turn in a thread so the window stays responsive."""
        if self.state != 'game' or self.ai_name is None or self.game.winner is not None:
            return
        if self.job is None and self.game.turn == COMPUTER:
            job = {'move': None}
            self.job = job
            choose = ai.AI_LEVELS[self.ai_name]
            snapshot = self.game.copy()
            threading.Thread(target=lambda: job.update(move=choose(snapshot)), daemon=True).start()
        elif self.job is not None and self.job['move'] is not None:
            move, self.job = self.job['move'], None
            self.game.do(move)

    # ------------------------------------------------------------ drawing
    def text(self, string, fnt, pos, color=INK):
        self.screen.blit(fnt.render(string, True, color), pos)

    def draw_menu(self):
        self.text('Quoridor', self.title, (70, 62))
        self.text('Reach the far side before your opponent does.', self.font, (72, 140), MUTED)
        for button in self.menu_buttons:
            button.draw(self.screen, self.bold, self.small)
        self.text('Click a marked square to move, or a groove to place a wall.',
                  self.small, (72, HEIGHT - 70), MUTED)

        # a small arrangement of pieces on a corner of the board
        board = pygame.Rect(470, 150, 300, 300)
        pygame.draw.rect(self.screen, BOARD_COLOR, board, border_radius=4)
        step = CELL + GAP
        x, y = board.x + 24, board.y + 24
        for r in range(4):
            for c in range(4):
                self.draw_square(pygame.Rect(x + c * step, y + r * step, CELL, CELL))
        draw_wall(self.screen, pygame.Rect(x + step, y + step + CELL, 2 * CELL + GAP, GAP))
        draw_wall(self.screen, pygame.Rect(x + 2 * step + CELL, y + 2 * step, GAP, 2 * CELL + GAP))
        for player, (r, c) in enumerate([(2, 1), (1, 2)]):
            center = (x + c * step + CELL // 2, y + r * step + CELL // 2)
            self.screen.blit(self.pawns[player], self.pawns[player].get_rect(center=center))

    def draw_square(self, rect):
        pygame.draw.rect(self.screen, CELL_COLOR, rect, border_radius=2)
        pygame.draw.line(self.screen, CELL_EDGE, (rect.x + 2, rect.y), (rect.right - 3, rect.y))

    def draw_board(self):
        frame = pygame.Rect(MARGIN - 16, MARGIN - 16, BOARD + 32, BOARD + 32)
        pygame.draw.rect(self.screen, BOARD_COLOR, frame, border_radius=4)
        # coloured strips mark the side each player is trying to reach
        for player, y in enumerate((frame.y + 6, frame.bottom - 10)):
            pygame.draw.rect(self.screen, PAWN_COLORS[player], (MARGIN, y, BOARD, 4))
        for r in range(SIZE):
            for c in range(SIZE):
                self.draw_square(cell_rect((r, c)))
        for wall in self.game.walls:
            draw_wall(self.screen, wall_rect(wall))

        mouse = pygame.mouse.get_pos()
        moves = self.game.pawn_moves(self.game.turn) if self.human_can_play() else []
        for move in moves:
            rect = cell_rect(move)
            if rect.collidepoint(mouse):
                pygame.draw.rect(self.screen, WALL_COLOR, rect, 3, border_radius=2)
            pygame.draw.circle(self.screen, WALL_COLOR, rect.center, 6)

        if self.human_can_play() and cell_at(mouse) is None:   # wall preview
            wall = wall_at(mouse)
            if wall:
                rect = wall_rect(wall)
                ghost = pygame.Surface(rect.size, pygame.SRCALPHA)
                ok = self.game.wall_problem(wall) is None
                ghost.fill((*(WALL_COLOR if ok else BAD_COLOR), 150 if ok else 210))
                self.screen.blit(ghost, rect)

        for player, cell in enumerate(self.game.pawns):
            center = cell_rect(cell).center
            if player == self.game.turn and self.game.winner is None:
                pygame.draw.circle(self.screen, WHITE, center, CELL // 2 - 4, 2)
            self.screen.blit(self.pawns[player], self.pawns[player].get_rect(center=center))

    def player_label(self, player):
        if self.ai_name:
            return f'{self.ai_name} computer' if player == COMPUTER else 'You'
        return NAMES[player]

    def draw_player(self, player, y):
        """Name plus the walls still in hand, shown as pieces in a rack."""
        x, g = PANEL_X, self.game
        if player == g.turn and g.winner is None:
            pygame.draw.rect(self.screen, PAWN_COLORS[player], (x - 12, y, 4, 82))
        self.screen.blit(self.pawns[player], (x - 2, y - 4))
        self.text(self.player_label(player), self.bold, (x + 44, y + 4))
        left = g.walls_left[player]
        self.text(f'{left} wall{"" if left == 1 else "s"} left', self.small, (x + 44, y + 28), MUTED)
        for i in range(10):
            slot = pygame.Rect(x + 8 + i * 22, y + 54, 8, 28)
            if i < left:
                pygame.draw.rect(self.screen, WALL_COLOR, slot, border_radius=2)
                pygame.draw.rect(self.screen, WALL_EDGE, slot, 1, border_radius=2)
            else:
                pygame.draw.rect(self.screen, RULE, slot, 1, border_radius=2)

    def status(self):
        g = self.game
        if g.winner is not None:
            return 'You win!' if self.player_label(g.winner) == 'You' else f'{self.player_label(g.winner)} wins!'
        if self.job is not None:
            return 'Computer is thinking...'
        return 'Your turn' if self.ai_name else f"{NAMES[g.turn]}'s turn"

    def draw_panel(self):
        # each player sits on the same side of the screen as their pawn starts
        self.draw_player(1, MARGIN)
        self.draw_player(0, HEIGHT - MARGIN - 82)
        self.text(self.status(), self.bold, (PANEL_X, HEIGHT // 2 - 68))
        words, lines = self.message.split(), ['']
        for word in words:
            trial = f'{lines[-1]} {word}'.strip()
            if self.font.size(trial)[0] > PANEL_W and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = trial
        for i, line in enumerate(lines):
            self.text(line, self.font, (PANEL_X, HEIGHT // 2 - 40 + 21 * i), PAWN_COLORS[1])
        for button in self.game_buttons:
            button.draw(self.screen, self.font, self.small)

    def draw_winner_banner(self):
        box = pygame.Rect(0, 0, 340, 100)
        box.center = (MARGIN + BOARD // 2, MARGIN + BOARD // 2)
        pygame.draw.rect(self.screen, TABLE, box, border_radius=3)
        pygame.draw.rect(self.screen, PAWN_COLORS[self.game.winner], (box.x, box.y, box.w, 6))
        for string, fnt, dy, color in ((self.status(), self.bold, -8, INK),
                                       ('Press R to play again', self.small, 22, MUTED)):
            label = fnt.render(string, True, color)
            self.screen.blit(label, label.get_rect(center=(box.centerx, box.centery + dy)))

    def update_cursor(self):
        """Show a hand over anything that can be clicked."""
        mouse = pygame.mouse.get_pos()
        buttons = self.menu_buttons if self.state == 'menu' else self.game_buttons
        hand = any(b.hovered() for b in buttons)
        if not hand and self.human_can_play():
            cell = cell_at(mouse)
            if cell:
                hand = cell in self.game.pawn_moves(self.game.turn)
            else:
                wall = wall_at(mouse)
                hand = wall is not None and self.game.wall_problem(wall) is None
        cursor = pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
        if cursor != self.cursor:
            self.cursor = cursor
            try:
                pygame.mouse.set_cursor(cursor)
            except pygame.error:     # some systems have no system cursors
                pass

    def draw(self):
        self.screen.fill(TABLE)
        if self.state == 'menu':
            self.draw_menu()
        else:
            self.draw_board()
            self.draw_panel()
            if self.game.winner is not None:
                self.draw_winner_banner()
        self.update_cursor()
        pygame.display.flip()

    # ------------------------------------------------------------ main loop
    def run(self):
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.on_click(event.pos)
                if event.type == pygame.KEYDOWN and self.state == 'game':
                    if event.key == pygame.K_u:
                        self.undo()
                    elif event.key == pygame.K_r:
                        self.reset()
                    elif event.key == pygame.K_ESCAPE:
                        self.open_menu()
            self.update_ai()
            self.draw()
            clock.tick(30)
