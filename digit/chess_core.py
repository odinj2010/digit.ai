"""Digit's own chess brain, which starts out knowing only the rules and learns by playing itself.

It is a small neural network that guesses who will win from a position. To move, Digit looks a few
moves ahead and picks what the network likes best. To learn, it plays both sides, then corrects each
guess towards what it thought a move later and how the game ended (temporal difference learning).
It also studies the finished games against the user. Nobody tells it what a queen is worth.

Everything it knows is in the folder chess_core/. As a program (python chess_core.py FOLDER GAMES),
this file trains until its input is closed. chess_training.py in Digit starts and stops that.
"""
import json
import os
import random
import sys
import threading
import time
from pathlib import Path

import chess
import numpy as np

FOLDER = Path("chess_core") # In the folder Digit runs in, because each Digit learns by itself
WIDE, NARROW = 128, 32 # Neurons in the two layers
UNEVEN = 0.7 # The share of practice games that start with missing pieces
LOOK_BACK = 0.8 # How much the end of a game counts for the guesses before it, compared to the next guess
RATE = 0.002 # How big the first corrections are
LONGEST_GAME = 220 # Moves of both sides together. Then it's a draw
SAVE_SECONDS = 20
SPREAD = 0.3 # How freely it picks among good moves while it learns
NONE = 768 # A row of zeros


def empty_network(seed=None):
    rng = np.random.default_rng(seed)
    return {"a": np.vstack([rng.normal(0, 0.04, (768, WIDE)), np.zeros((1, WIDE))]).astype(np.float32), "a0": np.full(WIDE, 0.1, np.float32),
            "b": rng.normal(0, 0.08, (WIDE, NARROW)).astype(np.float32), "b0": np.full(NARROW, 0.1, np.float32),
            "c": rng.normal(0, 0.05, NARROW).astype(np.float32)}


def rows_of(board, color):
    """The network's inputs that are on: which kind of piece stands where, seen from one color's side."""
    flip = 0 if color == chess.WHITE else 56
    rows = []
    for mine, offset in ((color, 0), (not color, 384)):
        own = board.occupied_co[mine]
        for kind, squares in enumerate((board.pawns, board.knights, board.bishops, board.rooks, board.queens, board.kings)):
            rows += [offset + 64 * kind + (square ^ flip) for square in chess.scan_forward(squares & own)]
    return rows


def _sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


class Network:
    def __init__(self, numbers=None):
        self.numbers = numbers or empty_network()

    def guess(self, sums):
        """From the sums of the first layer: the chance to win, for the side that just moved."""
        n = self.numbers
        middle = np.maximum(sums, 0) @ n["b"] + n["b0"]
        return _sigmoid(np.maximum(middle, 0) @ n["c"])

    def after(self, board, moves):
        """How good each move is for the side to move, without looking further."""
        a, color = self.numbers["a"], board.turn
        flip = 0 if color == chess.WHITE else 56
        changes = []
        kind_at, passing = board.piece_type_at, board.ep_square
        for move in moves:
            start, end = move.from_square, move.to_square
            kind = kind_at(start)
            gone = kind_at(end)
            taken = NONE if gone is None else 384 + 64 * (gone - 1) + (end ^ flip)
            rook_to = rook_from = NONE
            if kind == chess.PAWN and end == passing and gone is None and (start - end) % 8:
                taken = 384 + ((end + (-8 if color == chess.WHITE else 8)) ^ flip)
            elif kind == chess.KING and abs(start - end) == 2:
                rook_from, rook_to = (end + 1, end - 1) if end > start else (end - 2, end + 1)
                rook_from, rook_to = 192 + (rook_from ^ flip), 192 + (rook_to ^ flip)
            changes.append((64 * ((move.promotion or kind) - 1) + (end ^ flip), rook_to, 64 * (kind - 1) + (start ^ flip), taken, rook_from))
        changes = np.array(changes)
        now = a[rows_of(board, color)].sum(0) + self.numbers["a0"]
        return self.guess(now + a[changes[:, :2]].sum(1) - a[changes[:, 2:]].sum(1))

    def learn(self, inputs, goals, state, rate):
        """One step of Adam. inputs are rows of zeros and ones, goals what the guesses should have been."""
        n = self.numbers
        first = inputs @ n["a"][:768] + n["a0"]
        first_on = np.maximum(first, 0)
        second = first_on @ n["b"] + n["b0"]
        second_on = np.maximum(second, 0)
        wrong = _sigmoid(second_on @ n["c"]) - goals
        size = len(goals)
        back = np.outer(wrong, n["c"]) * (second > 0) / size
        back_first = back @ n["b"].T * (first > 0)
        steps = {"c": second_on.T @ wrong / size, "b": first_on.T @ back, "b0": back.sum(0), "a": np.vstack([inputs.T @ back_first, np.zeros((1, WIDE), np.float32)]), "a0": back_first.sum(0)}
        state["steps"] = state.get("steps", 0) + 1
        fix = np.sqrt(1 - 0.999 ** state["steps"]) / (1 - 0.9 ** state["steps"])
        for name, step in steps.items():
            speed = state.setdefault("m" + name, np.zeros_like(step))
            power = state.setdefault("v" + name, np.zeros_like(step))
            speed += 0.1 * (step - speed)
            power += 0.001 * (step * step - power)
            n[name] -= (rate * fix * speed / (np.sqrt(power) + 1e-8)).astype(np.float32)
        return float(np.mean(wrong * wrong))


# --- Playing ---

MATE = 2.0 # Better than any guess


class OutOfTime(Exception):
    pass


class OwnBrain:
    def __init__(self, folder=None, seconds=1.2, deepest=4, network=None, rng=random):
        self.network = network or Network(load(folder or FOLDER)[0])
        self.seconds, self.deepest, self.random = seconds, deepest, rng

    def choose(self, board):
        """The best move after looking as far ahead as the time allows."""
        board = board.copy(stack=8)
        moves = list(board.legal_moves)
        if len(moves) == 1: return moves[0]
        guesses = self.network.after(board, moves)
        moves = [moves[i] for i in np.argsort(-guesses)]
        self.end = time.monotonic() + self.seconds
        best = moves[0]
        try:
            for depth in range(1, self.deepest + 1):
                scores, highest = {}, -MATE - 1
                for move in moves:
                    board.push(move)
                    try: scores[move] = -self.look(board, depth - 1, -MATE - 1, -highest + 0.004)
                    finally: board.pop()
                    highest = max(highest, scores[move])
                near = [move for move in moves if scores[move] >= highest - 0.003] # So it doesn't always play the same
                best = self.random.choice(near)
                moves.sort(key=lambda move: -scores[move])
                if highest > 1: break
        except OutOfTime:
            pass
        return best

    def look(self, board, depth, low, high):
        """How good the position is for the side to move, from -1 to 1, or about MATE."""
        if time.monotonic() > self.end: raise OutOfTime
        moves = list(board.legal_moves)
        if not moves: return -MATE + board.ply() * 0.001 if board.is_check() else 0.0 # The sooner, the worse
        if board.is_insufficient_material() or board.halfmove_clock >= 100 or board.is_repetition(2): return 0.0
        guesses = self.network.after(board, moves) * 2 - 1
        order = np.argsort(-guesses)
        if depth <= 0:
            # Quiet moves count as they are. After a capture, the other side may take back
            best = -MATE
            for i in order:
                if not board.is_capture(moves[i]):
                    best = max(best, float(guesses[i]))
                    break
            if best >= high or depth < -3: return max(best, float(guesses[order[0]])) if depth < -3 else best
            for i in order:
                if guesses[i] <= max(best, low): break
                if not board.is_capture(moves[i]): continue
                board.push(moves[i])
                try: best = max(best, min(float(guesses[i]), -self.look(board, depth - 1, -high, -max(low, best))))
                finally: board.pop()
                if best >= high: break
            return best if best > -MATE else float(guesses[order[0]])
        best = -MATE - 1
        for i in order:
            board.push(moves[i])
            try: best = max(best, -self.look(board, depth - 1, -high, -max(low, best)))
            finally: board.pop()
            if best >= high: break
        return best


# --- Learning ---

def uneven_start(rng):
    """A board where each side is missing some pieces. Such games end in checkmate more often, so there is more to learn."""
    while True:
        board = chess.Board()
        for color in chess.COLORS:
            missing = rng.random() * rng.random()
            for square in chess.scan_forward(board.occupied_co[color] & ~board.kings):
                if rng.random() < missing: board.remove_piece_at(square)
        board.castling_rights = board.clean_castling_rights()
        board.turn = rng.choice(chess.COLORS)
        if board.is_valid(): return board


def play_itself(network, rng, mistakes):
    """One quick game against itself. Returns the inputs and guesses after each move, and the result for the side that began."""
    board, seen, guesses = uneven_start(rng) if rng.random() < UNEVEN else chess.Board(), [], []
    for _ in range(rng.randint(0, 8)): # So that no two games are the same
        moves = list(board.legal_moves)
        if not moves: return [], [], 0.5
        board.push(rng.choice(moves))
    start_turn = board.turn
    while len(seen) < LONGEST_GAME:
        moves = list(board.legal_moves)
        if not moves: break
        good = network.after(board, moves)
        choice = None
        if board.king(not board.turn) is not None:
            for i in np.argsort(-good)[:12] if len(moves) > 12 else range(len(moves)):
                if board.gives_check(moves[i]):
                    board.push(moves[i])
                    mates = not any(board.generate_legal_moves())
                    board.pop()
                    if mates: choice = i
                    if mates: break
        if choice is None:
            if rng.random() < mistakes: choice = rng.randrange(len(moves))
            else:
                likely = np.exp((good - good.max()) / max(0.002, SPREAD * float(good.std())))
                choice = int(np.searchsorted(np.cumsum(likely), rng.random() * likely.sum()))
        choice = min(int(choice), len(moves) - 1)
        color = board.turn
        guesses.append(float(good[choice]))
        board.push(moves[choice])
        seen.append(rows_of(board, color))
        if board.halfmove_clock >= 100 or board.is_insufficient_material() or board.halfmove_clock > 7 and board.is_repetition(3): break
    white = 0.5
    if board.is_checkmate(): white = 0.0 if board.turn == chess.WHITE else 1.0
    return seen, guesses, white if start_turn == chess.WHITE else 1 - white


def goals_of(guesses, first_mover):
    """What each guess should have been. first_mover is the result for whoever made the first of these moves."""
    goals = [0.0] * len(guesses)
    result = first_mover if len(guesses) % 2 else 1 - first_mover # For whoever moved last
    goal = result
    for i in reversed(range(len(guesses))):
        if i < len(guesses) - 1: goal = 1 - ((1 - LOOK_BACK) * guesses[i + 1] + LOOK_BACK * goals[i + 1])
        goals[i] = goal
    return goals


def study(network, moves, white):
    """Like play_itself(), for a game that was played already."""
    board, seen, guesses = chess.Board(), [], []
    for move in moves:
        color = board.turn
        guesses.append(float(network.after(board, [move])[0]))
        board.push(move)
        seen.append(rows_of(board, color))
    return seen, guesses, white


class Trainer:
    KEPT = 60000 # Positions to learn from again
    BATCH = 512

    def __init__(self, network, facts, seed=None):
        self.network, self.facts = network, facts
        self.random = random.Random(seed)
        self.state = {}
        self.rows, self.goals = [], []

    def add(self, seen, guesses, first_mover):
        self.rows += [np.array(rows, np.int16) for rows in seen]
        self.goals += goals_of(guesses, first_mover)
        if len(self.rows) > self.KEPT * 1.2:
            self.rows, self.goals = self.rows[-self.KEPT:], self.goals[-self.KEPT:]

    def step(self):
        """Plays a game and learns from it and some older ones."""
        played = self.facts["games"]
        seen, guesses, result = play_itself(self.network, self.random, 0.04 if played < 20000 else 0.02)
        self.add(seen, guesses, result)
        self.facts["games"] += 1
        self.facts["positions"] += len(seen)
        self.owed = getattr(self, "owed", 0) + len(seen) * 2 # Each position is used about twice
        while self.owed >= self.BATCH and len(self.rows) >= 4 * self.BATCH:
            self.owed -= self.BATCH
            self.learn_batch(max(0.0002, RATE / (1 + played / 30000)))

    def learn_batch(self, rate):
        picks = [self.random.randrange(len(self.rows)) for _ in range(self.BATCH)]
        inputs = np.zeros((self.BATCH, 768), np.float32)
        for i, pick in enumerate(picks): inputs[i, self.rows[pick]] = 1
        return self.network.learn(inputs, np.array([self.goals[pick] for pick in picks], np.float32), self.state, rate)


# --- What it keeps ---

def new_facts():
    return {"games": 0, "positions": 0, "seconds": 0.0, "studied": 0, "untested": 0.0, "strength": UNTRAINED, "history": [[0, shown_level(UNTRAINED)]]}


def load(folder=FOLDER):
    """The network's numbers (None for a new one) and the facts about its learning."""
    folder = Path(folder)
    facts = new_facts()
    try: facts.update(json.loads((folder / "facts.json").read_text(encoding="utf-8")))
    except FileNotFoundError: pass
    except (OSError, ValueError) as e: print(f"Chess Core Load Error: {e}")
    try:
        with np.load(folder / "network.npz") as file:
            numbers = {name: file[name].copy() for name in ("a", "a0", "b", "b0", "c")}
        if numbers["a"].shape != (769, WIDE) or numbers["b"].shape != (WIDE, NARROW): raise ValueError("another size")
        return numbers, facts
    except FileNotFoundError: return None, new_facts()
    except Exception as e:
        print(f"Chess Core Load Error: {e}")
        return None, new_facts()


def _put_in_place(new, old):
    """Windows refuses while Digit reads the old file, which only takes a moment."""
    for attempt in range(20):
        try: return os.replace(new, old)
        except PermissionError:
            if attempt == 19: raise
            time.sleep(0.1)


def save(folder, network, facts):
    """Each file is replaced at once, so stopping in the middle can't break it."""
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    with open(folder / "network.part", "wb") as file: np.savez(file, **network.numbers)
    _put_in_place(folder / "network.part", folder / "network.npz")
    (folder / "facts.part").write_text(json.dumps(facts), encoding="utf-8")
    _put_in_place(folder / "facts.part", folder / "facts.json")


def load_facts(folder=None):
    facts = new_facts()
    try: facts.update(json.loads((Path(folder or FOLDER) / "facts.json").read_text(encoding="utf-8")))
    except (OSError, ValueError): pass
    return facts


# --- Its level ---

# Opponents for the tests: (how good they are, the trained brain's rating, how often it moves at random instead).
# The ones below 600 were measured by letting each play the next, 36 games each.
OPPONENTS = [(-157, 600, 1.0), (-78, 600, 0.8), (76, 600, 0.6), (294, 600, 0.4), (511, 600, 0.2), (600, 600, 0.0), (900, 900, 0.0),
             (1200, 1200, 0.0), (1500, 1500, 0.0), (1900, 1900, 0.0)]
TEST_GAMES = 14
UNTRAINED = -30.0 # Measured before the first game. Looking ahead already helps a little
FIRST_TEST, NEXT_TEST = 180, 1200 # Seconds of practice


def shown_level(strength):
    """For the user: 100 is someone who moves at random, and 600 a beginner. From there on it's the usual rating."""
    if strength >= 600: return round(strength)
    return round(100 + max(0, strength + 157) * 500 / 757)


def strength_from(results, before):
    """The most likely strength after [(opponent's strength, score)], starting from what it was before."""
    possible = np.arange(-400, 2400, 5.0)
    fits = -((possible - before) / 350) ** 2 / 2
    for other, score in results:
        expected = np.clip(1 / (1 + 10 ** ((other - possible) / 400)), 1e-6, 1 - 1e-6)
        fits += score * np.log(expected) + (1 - score) * np.log(1 - expected)
    return float(possible[np.argmax(fits)])


def test_level(network, before, rng, has_to_stop=lambda: False, games=TEST_GAMES):
    """Plays against the trained brain, weakened if needed. Returns the strength, or None if there was no time."""
    import chess_brains
    maia, results, now = chess_brains.Maia(), [], before
    brain = OwnBrain(network=network, seconds=0.25)
    for game in range(games):
        strength, rating, luck = min(OPPONENTS, key=lambda each: abs(each[0] - now))
        opponent = chess_brains.HumanBrain(maia, "Beginner", rng)
        opponent.rating = rating
        board, color = chess.Board(), game % 2 == 0
        while not board.is_game_over() and board.ply() < 200 and not board.is_repetition(3):
            if has_to_stop(): return None
            if board.turn == color: move = brain.choose(board)
            else: move = rng.choice(list(board.legal_moves)) if rng.random() < luck else opponent.choose(board)
            board.push(move)
        score = 0.5 if not board.is_checkmate() else float(board.turn != color)
        results.append((strength, score))
        now = strength_from(results, before)
    return now


# --- Practicing, as a program of its own ---

def study_games(trainer, path):
    """Learns from the finished games against the user that it hasn't seen yet."""
    import chess.pgn
    try: file = open(path, encoding="utf-8")
    except OSError: return
    with file:
        games = 0
        while True:
            game = chess.pgn.read_game(file)
            if game is None: break
            games += 1
            result = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(game.headers.get("Result"))
            moves = list(game.mainline_moves())
            if games <= trainer.facts["studied"] or result is None or len(moves) < 10 or "FEN" in game.headers: continue
            for _ in range(10): # Rarer than its own games, so each counts more
                trainer.add(*study(trainer.network, moves, result))
                if len(trainer.rows) >= trainer.BATCH: trainer.learn_batch(0.0003)
    trainer.facts["studied"] = games


def practice(folder, has_to_stop, longest=None):
    """Learns until it has to stop."""
    numbers, facts = load(folder)
    network = Network(numbers)
    trainer = Trainer(network, facts)
    study_games(trainer, Path(folder).parent / "chess_games.pgn")
    began = saved = counted = time.monotonic()
    while not has_to_stop() and (longest is None or time.monotonic() - began < longest):
        if facts["untested"] > (FIRST_TEST if len(facts["history"]) < 2 else NEXT_TEST):
            strength = test_level(network, facts["strength"], trainer.random, has_to_stop)
            if strength is not None:
                facts["strength"], facts["untested"] = strength, 0.0
                facts["history"] = thin_out(facts["history"] + [[facts["games"], shown_level(strength)]])
            counted = time.monotonic() # A test isn't practice
        trainer.step()
        now = time.monotonic()
        if now - saved > SAVE_SECONDS:
            facts["seconds"] += now - counted
            facts["untested"] += now - counted
            saved = counted = now
            save(folder, network, facts)
    facts["seconds"] += time.monotonic() - counted
    save(folder, network, facts)


def thin_out(history, most=300):
    """Keeps the curve short by dropping every second old point."""
    return history if len(history) <= most else history[:most // 2:2] + history[most // 2:]


def main():
    ends = threading.Event()

    def wait_for_the_end():
        sys.stdin.buffer.read() # Until Digit closes it, or is gone
        ends.set()
    threading.Thread(target=wait_for_the_end, daemon=True).start()
    practice(Path(sys.argv[1]), ends.is_set)


if __name__ == "__main__":
    main()
