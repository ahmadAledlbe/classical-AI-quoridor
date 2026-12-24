"""Rule tests. Run with:  python -m unittest -v"""
import unittest

import ai
from game import Game


class RuleTests(unittest.TestCase):
    def test_start_position(self):
        g = Game()
        self.assertEqual(g.pawns, [(8, 4), (0, 4)])
        self.assertEqual(sorted(g.pawn_moves(0)), [(7, 4), (8, 3), (8, 5)])

    def test_straight_jump(self):
        g = Game()
        g.pawns = [(4, 4), (3, 4)]
        self.assertIn((2, 4), g.pawn_moves(0))

    def test_diagonal_jump_when_wall_behind_opponent(self):
        g = Game()
        g.pawns = [(4, 4), (3, 4)]
        g._add_wall(('H', 2, 4))                  # wall behind the opponent
        moves = g.pawn_moves(0)
        self.assertNotIn((2, 4), moves)
        self.assertIn((3, 3), moves)
        self.assertIn((3, 5), moves)

    def test_wall_blocks_pawn(self):
        g = Game()
        g._add_wall(('H', 7, 4))                  # wall above the pawn at (8, 4)
        self.assertNotIn((7, 4), g.pawn_moves(0))

    def test_overlap_and_cross_are_illegal(self):
        g = Game()
        g.do(('wall', 'H', 3, 3))
        g.do(('move', 1, 4))
        self.assertIsNotNone(g.wall_problem(('H', 3, 3)))   # same place
        self.assertIsNotNone(g.wall_problem(('H', 3, 4)))   # overlap
        self.assertIsNotNone(g.wall_problem(('V', 3, 3)))   # cross
        self.assertIsNone(g.wall_problem(('H', 3, 5)))      # next to it is fine

    def test_path_rule(self):
        g = Game()
        for wall in [('H', 3, 0), ('H', 3, 2), ('H', 3, 4), ('H', 3, 6), ('H', 4, 7)]:
            self.assertIsNone(g.wall_problem(wall))
            g.do(('wall',) + wall)
        # this last wall would seal the board in two halves
        self.assertEqual(g.wall_problem(('V', 3, 7)), "That wall blocks a path")

    def test_winner_and_undo(self):
        g = Game()
        g.pawns = [(1, 0), (0, 4)]
        g.do(('move', 0, 0))
        self.assertEqual(g.winner, 0)
        g.undo()
        self.assertIsNone(g.winner)
        self.assertEqual(g.pawns[0], (1, 0))

    def test_repetition_detected_and_undone(self):
        g = Game()
        for move in [('move', 7, 4), ('move', 1, 4), ('move', 8, 4), ('move', 0, 4)]:
            g.do(move)
        self.assertTrue(g.is_repetition())        # back to the start position
        g.undo()
        self.assertFalse(g.is_repetition())

    def test_ai_returns_legal_moves(self):
        g = Game()
        for level in ai.AI_LEVELS.values():
            self.assertTrue(g.is_legal(level(g)))

    def test_hard_ai_respects_time_limit(self):
        import time
        g = Game()
        start = time.time()
        move = ai.hard_ai(g, time_limit=0.3)
        self.assertLess(time.time() - start, 0.6)
        self.assertTrue(g.is_legal(move))


if __name__ == '__main__':
    unittest.main()
