"""Experiments for the report (win rates, strength, pruning, depth, weights).

    python experiments.py winrates   # Easy vs Medium, Easy vs Hard, Medium vs Hard
    python experiments.py strength   # Hard vs Random and Hard vs Greedy
    python experiments.py pruning    # nodes per move with / without alpha-beta
    python experiments.py depth      # depth reached by the Hard AI
    python experiments.py weights    # a position where a weight changes the decision
    python experiments.py all

Useful options: --games 50  --time 2.0  --positions 20  --depth 3
Games last a while (the Hard AI thinks 2 s per move); use --games 10 to test quickly
or --workers 4 to play games in parallel.
Charts are saved as PNG files if matplotlib is installed.
"""
import argparse
import multiprocessing
import random
import statistics
import time
from functools import partial

import ai
from game import Game

OPENING_PLIES = 4        # random pawn moves at the start so that games differ
MAX_PLIES = 300          # a game that lasts longer counts as a draw


def players(hard_time):
    return {'Random': ai.random_ai, 'Greedy': ai.greedy_ai, 'Easy': ai.greedy_ai,
            'Medium': ai.medium_ai, 'Hard': partial(ai.hard_ai, time_limit=hard_time)}


# ---------------------------------------------------------------- playing games
def play_game(ai_players, seed):
    """ai_players = [function for player 0, function for player 1].
    Returns the winner (0 or 1), or None for a draw."""
    random.seed(seed)
    game = Game()
    for _ in range(OPENING_PLIES):
        game.do(('move',) + random.choice(game.pawn_moves(game.turn)))
    while game.winner is None and len(game.history) < MAX_PLIES:
        game.do(ai_players[game.turn](game))
    return game.winner


def play_one(job):
    """One game of the match (a separate function so it can run in a worker process)."""
    a_name, b_name, a_first, seed, hard_time = job
    table = players(hard_time)
    a, b = table[a_name], table[b_name]
    return play_game([a, b] if a_first else [b, a], seed)


def match(a_name, b_name, args):
    """Play args.games games of a against b, alternating sides.
    Game pairs share the same opening. Returns (a wins, b wins, draws)."""
    jobs = [(a_name, b_name, i % 2 == 0, i // 2, args.time) for i in range(args.games)]
    if args.workers > 1:
        with multiprocessing.Pool(args.workers) as pool:
            winners = pool.map(play_one, jobs, chunksize=1)
    else:
        winners = [play_one(job) for job in jobs]
    a_wins = b_wins = draws = 0
    for job, winner in zip(jobs, winners):
        a_first = job[2]
        if winner is None:
            draws += 1
        elif (winner == 0) == a_first:
            a_wins += 1
        else:
            b_wins += 1
    return a_wins, b_wins, draws


def save_bar_chart(filename, title, labels, series, ylabel):
    """series = {name: list of values}. Skipped if matplotlib is missing."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('(matplotlib not installed, chart skipped)')
        return
    width = 0.8 / len(series)
    for k, (name, values) in enumerate(series.items()):
        xs = [i + k * width for i in range(len(labels))]
        plt.bar(xs, values, width, label=name)
    plt.xticks([i + 0.4 - width / 2 for i in range(len(labels))], labels)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.savefig(filename, dpi=150, bbox_inches='tight')
    plt.close()
    print(f'chart saved: {filename}')


# ---------------------------------------------------------------- experiments
def run_matches(pairs, args, chart_name=None):
    labels, first_rates, second_rates = [], [], []
    print(f'{"Match":<20}{"Wins A":>8}{"Wins B":>8}{"Draws":>7}{"A win %":>9}{"B win %":>9}')
    for a, b in pairs:
        a_wins, b_wins, draws = match(a, b, args)
        print(f'{a + " vs " + b:<20}{a_wins:>8}{b_wins:>8}{draws:>7}'
              f'{100 * a_wins / args.games:>9.1f}{100 * b_wins / args.games:>9.1f}')
        labels.append(f'{a} vs {b}')
        first_rates.append(100 * a_wins / args.games)
        second_rates.append(100 * b_wins / args.games)
    if chart_name:
        save_bar_chart(chart_name, f'Win rate ({args.games} games each, sides alternating)',
                       labels, {'First AI': first_rates, 'Second AI': second_rates}, 'Win %')
    return first_rates


def winrates(args):
    run_matches([('Easy', 'Medium'), ('Easy', 'Hard'), ('Medium', 'Hard')],
                args, 'winrates.png')


def strength(args):
    print('Targets: Hard beats Random in >= 90% and Greedy in >= 70% of games')
    rates = run_matches([('Hard', 'Random'), ('Hard', 'Greedy')], args, 'strength.png')
    print(f'Hard vs Random: {rates[0]:.1f}%  (target 90%)  '
          f'Hard vs Greedy: {rates[1]:.1f}%  (target 70%)')


def sample_positions(count):
    """Mid-game positions made by random play (always the same ones)."""
    positions = []
    for i in range(count):
        random.seed(1000 + i)
        game = Game()
        for _ in range(8 + i % 10):
            if game.winner is None:
                game.do(ai.random_ai(game))
        positions.append(game)
    return positions


def pruning(args):
    positions = sample_positions(args.positions)
    plain, pruned, t_plain, t_pruned = [], [], [], []
    for game in positions:
        for prune, nodes, times in ((False, plain, t_plain), (True, pruned, t_pruned)):
            info = {}
            start = time.time()
            ai.minimax_ai(game, args.depth, prune, info=info)
            times.append(time.time() - start)
            nodes.append(info['nodes'])
    p, q = statistics.mean(plain), statistics.mean(pruned)
    print(f'Depth {args.depth}, {len(positions)} positions')
    print(f'{"":<18}{"avg nodes/move":>16}{"avg seconds":>13}')
    print(f'{"minimax":<18}{p:>16.0f}{statistics.mean(t_plain):>13.2f}')
    print(f'{"alpha-beta":<18}{q:>16.0f}{statistics.mean(t_pruned):>13.2f}')
    print(f'Alpha-beta searches {100 * (1 - q / p):.1f}% fewer nodes')
    save_bar_chart('pruning.png', f'Nodes searched per move (depth {args.depth})',
                   ['minimax', 'alpha-beta'], {'avg nodes': [p, q]}, 'Nodes')


def depth_reached(args):
    positions = sample_positions(args.positions)
    depths, nodes = [], []
    for game in positions:
        info = {}
        ai.hard_ai(game, args.time, info=info)
        depths.append(info['depth'])
        nodes.append(info['nodes'])
    print(f'Hard AI, {args.time}s per move, {len(positions)} positions')
    print(f'average depth {statistics.mean(depths):.2f} '
          f'(min {min(depths)}, max {max(depths)}), average nodes {statistics.mean(nodes):.0f}')


def weights_example(args):
    """Find positions where changing one weight changes the chosen move."""
    base = ai.DEFAULT_WEIGHTS
    variants = [dict(base, walls=0), dict(base, walls=8), dict(base, mobility=5)]
    found = 0
    for game in sample_positions(60):
        if game.winner is not None:
            continue
        default_move = ai.minimax_ai(game, args.depth, True, base)
        for changed in variants:
            move = ai.minimax_ai(game, args.depth, True, changed)
            if move != default_move:
                diff = {k: v for k, v in changed.items() if v != base[k]}
                print(f'pawns {game.pawns}, walls left {game.walls_left}, '
                      f'{len(game.walls)} walls on board, player {game.turn} to move')
                print(f'  weights {base}  ->  {default_move}')
                print(f'  weights {diff} changed  ->  {move}')
                found += 1
                break
        if found == 3:
            return
    if not found:
        print('no difference found, try --depth 4')


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('experiment',
                        choices=['winrates', 'strength', 'pruning', 'depth', 'weights', 'all'])
    parser.add_argument('--games', type=int, default=50, help='games per match')
    parser.add_argument('--time', type=float, default=2.0, help='Hard AI seconds per move')
    parser.add_argument('--workers', type=int, default=1,
                        help='games played in parallel (use at most cores - 1)')
    parser.add_argument('--positions', type=int, default=20, help='positions for pruning/depth')
    parser.add_argument('--depth', type=int, default=3, help='search depth for pruning/weights')
    args = parser.parse_args()

    runs = {'winrates': winrates, 'strength': strength, 'pruning': pruning,
            'depth': depth_reached, 'weights': weights_example}
    for name in (runs if args.experiment == 'all' else [args.experiment]):
        print(f'\n=== {name} ===')
        runs[name](args)


if __name__ == '__main__':
    main()
