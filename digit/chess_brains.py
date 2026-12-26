"""What chooses Digit's chess moves. Each brain has choose(board) and judge(board), and chess_match.py uses either.

HumanBrain is Maia-3, a network trained on millions of games between people. It answers "what would
someone with this rating play here?", so its mistakes are human ones, unlike those of a strong
engine that throws in random blunders. It runs on the processor and takes a few milliseconds.
"""
import random

import chess
import numpy as np

import core
import paths

MAIA_FILE = paths.MODELS / "chess" / "maia3-5m.fp32.onnx"

# Name: (rating it plays like, how freely it picks among the likely moves)
LEVELS = {
    "Beginner": (600, 1.0),
    "Easy": (900, 0.9),
    "Casual": (1200, 0.8),
    "Skilled": (1500, 0.7),
    "Strong": (1900, 0.5),
    "Master": (2600, 0.0),
}
DEFAULT_LEVEL = "Easy"
UNLIKELY = 0.03 # Moves this much rarer than the best one are never played


class BrainMissing(Exception):
    """The file or package it needs isn't there."""


def _moves_as_numbers(board):
    """Each legal move with its place in Maia's answer. Maia always sees the board from the side that moves."""
    flip = 0 if board.turn == chess.WHITE else 56
    moves = list(board.legal_moves)
    places = []
    for move in moves:
        start, end = move.from_square ^ flip, move.to_square ^ flip
        if move.promotion:
            places.append(4096 + 32 * chess.square_file(start) + 4 * chess.square_file(end) + "qrbn".index(chess.piece_symbol(move.promotion)))
        else:
            places.append(64 * start + end)
    return moves, places


def _picture(board):
    """One board as 64 squares with 12 kinds of pieces, the side that moves first."""
    flip = 0 if board.turn == chess.WHITE else 56
    tokens = np.zeros((64, 12), np.float32)
    for square, piece in board.piece_map().items():
        tokens[square ^ flip, piece.piece_type - 1 + (0 if piece.color == board.turn else 6)] = 1
    return tokens


class Maia:
    """The network itself. Loaded when it is first needed."""

    def __init__(self, path=MAIA_FILE):
        self.path = path
        self.session = None

    def load(self):
        if self.session: return
        try:
            import onnxruntime
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 2 # Leaves the rest to the user's other programs
            options.enable_cpu_mem_arena = False # Gives memory back after each answer
            self.session = onnxruntime.InferenceSession(str(self.path), options, providers=["CPUExecutionProvider"])
        except Exception as e:
            raise BrainMissing(f"The trained chess brain didn't load: {e}") from e

    def ask(self, board, rating, other_rating=None):
        """Returns [(move, how likely)] with the likeliest first, and how well the side to move stands, from 0 to 1."""
        self.load()
        moves, places = _moves_as_numbers(board)
        likely, result = self.session.run(["logits_move", "logits_value"], {
            "tokens": _picture(board)[None],
            "elo_self": np.array([rating], np.float32), "elo_oppo": np.array([other_rating or rating], np.float32)})
        likely = _shares(likely[0][places])
        lose, draw, win = _shares(result[0])
        return sorted(zip(moves, likely.tolist()), key=lambda pair: -pair[1]), float(win + draw / 2)


def _shares(numbers):
    numbers = np.exp(numbers - numbers.max())
    return numbers / numbers.sum()


class HumanBrain:
    """The trained brain, at one of LEVELS."""

    def __init__(self, maia, level=DEFAULT_LEVEL, rng=random):
        self.maia, self.random = maia, rng
        self.level = level if level in LEVELS else DEFAULT_LEVEL
        self.rating, self.freedom = LEVELS[self.level]

    def choose(self, board):
        ranked, _ = self.maia.ask(board, self.rating)
        if not self.freedom: return ranked[0][0]
        ranked = [(move, share) for move, share in ranked if share >= UNLIKELY * ranked[0][1]]
        return self.random.choices([move for move, _ in ranked], [share ** (1 / self.freedom) for _, share in ranked])[0]


# --- Which brain is chosen in the config ---

TRAINED, OWN = "trained", "own"
OWN_NAME = core.NAME # What Digit's own brain is called everywhere the user sees it


def has_own():
    try:
        import chess_core
    except ImportError:
        return False
    return True


def choices():
    """[(title, choice)] for menus and Settings. A choice is a level's name, or OWN."""
    trained = [(f"{level} (plays like {rating})", level) for level, (rating, _) in LEVELS.items()]
    return trained + ([(f"{OWN_NAME} (Digit's own brain, still learning)", OWN)] if has_own() else [])


def current(config):
    if config.get("chess_brain", TRAINED) == OWN and has_own(): return OWN
    level = config.get("chess_level", DEFAULT_LEVEL)
    return level if level in LEVELS else DEFAULT_LEVEL


def set_current(config, choice):
    config["chess_brain"] = OWN if choice == OWN else TRAINED
    if choice != OWN: config["chess_level"] = choice


def describe(config):
    choice = current(config)
    return OWN_NAME if choice == OWN else f"Trained brain, {choice}"


def make(config, maia):
    choice = current(config)
    if choice == OWN:
        import chess_core
        return chess_core.OwnBrain()
    return HumanBrain(maia, choice)
