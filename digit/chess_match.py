"""A game of chess between the user and Digit: whose turn it is, what Digit says and where it stands.

chess_board.py draws the board, and chess_brains.py finds Digit's moves. The game is saved
after every move, so it goes on after closing the board or Digit. Finished games are added to
chess_games.pgn, which any chess program can open.
"""
import json
import os
import random
import re
import time
from pathlib import Path

import chess
import chess.pgn
from PyQt6.QtCore import QObject, QPoint, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QCursor
from PyQt6.QtWidgets import QApplication

import chess_brains
from chess_board import BoardWindow

SAVED_GAME = Path("chess_game.json") # In the folder Digit runs in, like its other memories
FINISHED_GAMES = Path("chess_games.pgn")
IDLE_SECONDS = 1200 # Without a move for this long, Digit goes back to its own life
JUDGE_RATING = 1900 # How well the player sees who is ahead that Digit's reactions follow
CLOSE_TO_BOARD = 10 # Pixels between Digit and the board

LINES = {
    "start": [("happy", "The board is set. I've been looking forward to this."), ("happy", "Okay, human. Show me what you've got."),
              ("happy", "Good luck! You go first at being nervous."), ("happy", "Let's play! May the best brain win.")],
    "resume": [("happy", "Here's our game, right where we left it."), ("happy", "Back to the battlefield! I didn't move anything. Promise.")],
    "blunder": [("happy", "Oh, thank you! Was that on purpose?"), ("surprised", "Wait, are you sure about that one?"),
                ("happy", "I'll pretend I didn't see that. But I did."), ("happy", "Ooh. That's going to hurt.")],
    "good": [("surprised", "Ouch. That was a really good move."), ("surprised", "Hey! I had plans there."), ("surprised", "Okay, I didn't see that coming."),
             ("sad", "Hmm. That one hurts.")],
    "took queen": [("happy", "*cheers* I got your queen!"), ("happy", "Your queen looks good on my side.")],
    "lost queen": [("sad", "My queen! We were so close."), ("surprised", "Not my queen!")],
    "check": [("happy", "Check!"), ("happy", "Check. Mind your king!"), ("happy", "Check! No pressure.")],
    "checked": [("surprised", "Eek, check!"), ("surprised", "Hey, leave my king alone!")],
    "castle": [("relaxed", "My king moves into its castle. Cozy."), ("relaxed", "Castling. Safety first.")],
    "en passant": [("happy", "En passant! Yes, that's a real rule."), ("surprised", "En passant. Fancy!")],
    "promotion": [("happy", "*cheers* A new queen! Pawns can dream, too."), ("happy", "My little pawn grew up!")],
    "user promotion": [("surprised", "Your pawn made it all the way. Respect."), ("surprised", "Uh-oh. That pawn just got an upgrade.")],
    "waiting": [("relaxed", "Take your time. I don't age."), ("relaxed", "I'm fine here. Just counting pixels.")],
    "undo": [("happy", "Okay, I'll forget I saw that."), ("happy", "Fine, take it back. My lips are sealed.")],
    "user mates": [("surprised", "Checkmate! You beat me. I need a moment, and maybe a new processor."), ("surprised", "Checkmate. Well played! I'm blaming the taskbar.")],
    "digit mates": [("happy", "*cheers* Checkmate! Good game, human."), ("happy", "*cheers* Checkmate! I'll try to be humble about it. I'll fail.")],
    "draw": [("relaxed", "A draw! We're equally brilliant.")],
    "resigned": [("happy", "I accept your surrender. Good game!"), ("happy", "Good game! You fought well.")],
}
ENDINGS = {chess.Termination.STALEMATE: "Stalemate, so it's a draw. You can't move, but you're not in check.",
           chess.Termination.INSUFFICIENT_MATERIAL: "It's a draw. Nobody has enough pieces left to win.",
           chess.Termination.THREEFOLD_REPETITION: "It's a draw. We've had this position three times now.",
           chess.Termination.FIFTY_MOVES: "It's a draw. Fifty moves without a capture or a pawn move."}
PIECES = {"pawn": chess.PAWN, "knight": chess.KNIGHT, "night": chess.KNIGHT, "horse": chess.KNIGHT, "bishop": chess.BISHOP, "rook": chess.ROOK,
          "castle": chess.ROOK, "tower": chess.ROOK, "queen": chess.QUEEN, "king": chess.KING}
NUMBERS = ["one", "two", "three", "four", "five", "six", "seven", "eight"]
START = r"(?:(?:so|well|yes|yeah|sure|okay|ok|now|and|then|please|let's|let us|can we|can you|could you|i want to|i'd like to|do you want to|want to|wanna|how about|will you)[\s,]+)*"
GAME = r"(?:(?:a|an|the|our|my|another|new|real|legit|quick|game|round|match|of|some)\s+)*chess(?:\s*(?:game|match|board))?"
PLAY = re.compile(rf"{START}(?:(?:play|start|set up|setup|open|have|do|try|bring up|show me|get out|continue|resume|finish|go on with|go back to)\s+)?(?:up\s+)?{GAME}"
                  r"(?:\s+(?:up|with (?:me|you)|together|again|against (?:me|you)))*", re.IGNORECASE)
RESIGN = re.compile(r"(?:i )?(?:resign|give up|surrender)(?: the game)?|you win", re.IGNORECASE)
UNDO = re.compile(r"(?:can i |let me |i want to |please )*(?:take (?:that|it|my move|my last move|the move)?\s*back(?: (?:my|that|the) (?:last )?move)?|undo(?: (?:that|it|my move|my last move|the last move|that move))?)", re.IGNORECASE)
HINT = re.compile(r"(?:(?:can i (?:have|get)|give me|i need|show me)?\s*(?:a|another)?\s*hint|what (?:should|would) (?:i|you) (?:play|do|move)|help(?: me)?|what's (?:the|my) best move)", re.IGNORECASE)
DRAW = re.compile(r"(?:(?:do you want|want|how about|can we (?:call it|have|agree to)|let's (?:call it|agree to)|i offer(?: you)?|offer)\s+)?a? ?draw", re.IGNORECASE)
NEW = re.compile(r"(?:let's |can we )?(?:start |play )?(?:a )?(?:new (?:game|match)|start over|rematch)", re.IGNORECASE)
CLOSE = re.compile(r"(?:let's |can we |please )?(?:stop|pause|quit|end|close|put away)(?: (?:playing|it|this|the game|the board|chess|playing chess|the chess board|the chess game|for now|now))*", re.IGNORECASE)
WINNING = re.compile(r"who(?:'s| is) (?:winning|ahead|better)|what's the score|how (?:is|are) (?:the game|it|we|i|you) (?:going|doing)", re.IGNORECASE)


def asks_to_play(text):
    return bool(PLAY.fullmatch(text))


def read_move(text, board):
    """The moves that a text such as "e4", "Nf3", "knight takes d5" or "castle" can mean, or None if it isn't one."""
    plain = text.strip().rstrip(".!?")
    for parse in (board.parse_san, board.parse_uci):
        for form in (plain, plain[:1].upper() + plain[1:]):
            try: return [parse(form)]
            except ValueError: pass
    said = re.sub(r"[^\w\s-]", " ", plain.lower())
    said = re.sub(r"^(?:(?:i|i'll|i will|let me|my|move|play|the|okay|ok|and|then|now|put|take)\s+)+(?=\S+\s|[a-h]\s?[1-8])", lambda m: "takes " if "take" in m[0].split() else "", said)
    if re.fullmatch(r"(?:o-o(?:-o)?|0-0(?:-0)?|(?:i )?castl(?:e|es|ing)(?: (?:on the )?(?:king|queen|short|long|left|right)(?:s)?(?: ?side)?)?)", said):
        moves = [move for move in board.legal_moves if board.is_castling(move)]
        if re.search(r"queen|long|-[o0]-", said): moves = [move for move in moves if board.is_queenside_castling(move)]
        elif re.search(r"king|short|^[o0]-[o0]$", said): moves = [move for move in moves if board.is_kingside_castling(move)]
        return moves
    said = re.sub(rf"\b([a-h])[\s-]+({'|'.join(NUMBERS)})\b", lambda m: m[1] + str(NUMBERS.index(m[2]) + 1), said)
    said = re.sub(r"\b([a-h])[\s-]+([1-8])\b", r"\1\2", said) # Speech recognition writes "e 4"
    word = rf"(?:{'|'.join(PIECES)})"
    match = re.fullmatch(rf"(?:(?P<piece>{word})\s+)?(?:(?:on|from|at)\s+)?(?:(?P<start>[a-h][1-8]|[a-h](?=\s))\s*)?(?:(?:pawn|piece)\s+)?(?P<takes>takes|captures|x)?\s*(?:(?:goes|moves)\s+)?(?:(?:to|on|the)\s+)*"
                         rf"(?:(?P<end>[a-h][1-8])|(?(takes)(?P<victim>{word})|(?!)))(?:\s+(?:and\s+)?(?:(?:promotes?|becomes?|makes?|equals)\s+)?(?:(?:to|a|an)\s+)*(?P<promotion>queen|rook|bishop|knight))?(?:\s+(?:check|checkmate|please))?", said)
    if not match: return None
    moves = []
    for move in board.legal_moves:
        kind = board.piece_type_at(move.from_square)
        if match["piece"] and kind != PIECES[match["piece"]]: continue
        if match["start"] and not chess.square_name(move.from_square).startswith(match["start"]): continue
        if match["end"] and chess.square_name(move.to_square) != match["end"]: continue
        if match["victim"] and board.piece_type_at(move.to_square) != PIECES[match["victim"]]: continue
        if move.promotion and move.promotion != PIECES[match["promotion"] or "queen"]: continue
        moves.append(move)
    if len(moves) > 1 and not match["piece"] and not match["start"]: # "e4" means the pawn
        moves = [move for move in moves if board.piece_type_at(move.from_square) == chess.PAWN] or moves
    return moves


def how_it_ended(board):
    """An Outcome, or None. Repetition and the 50-move rule count without anyone claiming them."""
    outcome = board.outcome()
    if outcome: return outcome
    if board.is_repetition(3): return chess.Outcome(chess.Termination.THREEFOLD_REPETITION, None)
    if board.is_fifty_moves(): return chess.Outcome(chess.Termination.FIFTY_MOVES, None)
    return None


class Thinker(QThread):
    """Finds Digit's move, and how good the user's last one was, in the background."""
    done = pyqtSignal(object, dict) # The position it was asked about, and the result

    def __init__(self, board, brain, maia, kind="move"):
        super().__init__()
        self.board, self.brain, self.maia, self.kind = board, brain, maia, kind

    def run(self):
        found = {"kind": self.kind}
        try:
            if self.kind == "hint":
                found["move"] = self.maia.ask(self.board, 2600)[0][0][0]
            elif self.kind == "judge": # Only how well the user stands
                found["user"] = self.maia.ask(self.board, JUDGE_RATING)[1]
            else:
                found["move"] = self.brain.choose(self.board.copy())
                try:
                    found["digit"] = self.maia.ask(self.board, JUDGE_RATING)[1]
                    after = self.board.copy()
                    after.push(found["move"])
                    if not after.is_game_over(): found["user"] = self.maia.ask(after, JUDGE_RATING)[1]
                except chess_brains.BrainMissing:
                    pass # Digit's own brain also plays without the trained one
        except Exception as e:
            print(f"Chess Brain Error: {e}")
            found["error"] = str(e)
        self.done.emit(self.board, found)


class ChessMatch(QObject):
    TICK_MS = 300

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.maia = chess_brains.Maia()
        self.window = None
        self.board = chess.Board()
        self.user_color = chess.WHITE
        self.result = "" # Such as "1-0" once the game is over
        self.ending = "" # What the board says about that
        self.playing = False # A game has started, and isn't over
        self.thinkers = []
        self.answer_waiting = None # Digit's move, until it has "thought" long enough
        self.stands = None # How well the user stood before their move, from 0 to 1
        self.last_move_time = time.monotonic()
        self.last_words = 0 # The move number when Digit last said something
        self.was_patient = False
        self.scans = 0 # Which way a character with a scanner points its beam while its piece floats
        self.side = None # Digit stands to the left (-1) or right (1) of the board
        self.pause = QTimer(self)
        self.pause.setSingleShot(True)
        self.pause.timeout.connect(self.play_answer)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # --- What the rest of Digit asks ---

    @property
    def is_open(self):
        return self.window is not None and self.window.isVisible() and not self.window.isMinimized()

    @property
    def active(self):
        """True while Digit has to stay with the game, instead of doing something by itself."""
        return self.is_open and self.playing and time.monotonic() - self.last_move_time < IDLE_SECONDS

    @property
    def watching(self):
        """Which way the board is, or None while Digit looks at something else."""
        if not self.active or self.pet.is_walking or self.pet.talk_timer.isActive() or self.scans: return None
        return self.towards_board()

    def towards_board(self):
        if not self.window: return 0
        return 1 if self.window.geometry().center().x() > self.pet.x_pos + self.pet.wide / 2 else -1

    def describe(self):
        """For the chat model, which can't see the board."""
        if not self.active: return ""
        stands = "" if self.stands is None else " You're winning." if self.stands < 0.35 else " The user is winning." if self.stands > 0.65 else " It's about even."
        return f" You're playing chess against the user right now, move {self.board.fullmove_number}.{stands}"

    # --- Starting, saving and ending ---

    def open(self, new=False, color=None):
        """Shows the board, with the saved game if there is one. Returns "start" or "resume"."""
        first = self.window is None
        if first:
            self.window = BoardWindow(self.pet.config.get("pet_name", "Digit"))
            self.window.view.moved.connect(self.user_moves)
            self.window.closed.connect(self.put_away)
            self.window.asked.connect(self.do)
        if self.window.isMinimized(): self.window.showNormal()
        self.build_menu()
        if not self.window.isVisible():
            self.window.place_on(QApplication.screenAt(QCursor.pos()) or self.pet.current_screen())
        resumes = not new and (self.playing or self.load())
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.timer.start(self.TICK_MS)
        if resumes:
            self.last_move_time = time.monotonic()
            self.window.view.show_position(self.board, self.user_color)
            self.go_on()
        else:
            self.new_game(color)
        return "resume" if resumes else "start"

    def new_game(self, color=None):
        """color is the user's. Without one, they take turns: White first, then whatever they didn't have."""
        self.forget_thoughts()
        if color is None:
            color = chess.WHITE if not self.board.move_stack and not self.result else not self.user_color
        self.board, self.user_color, self.result, self.ending = chess.Board(), color, "", ""
        self.playing, self.stands, self.last_words, self.was_patient = True, None, 0, False
        self.last_move_time = time.monotonic()
        self.save()
        view = self.window.view
        view.show_position(self.board, self.user_color)
        view.set_up()
        self.go_on(1500)

    def save(self):
        details = {"moves": [move.uci() for move in self.board.move_stack], "user": chess.COLOR_NAMES[self.user_color]}
        part = SAVED_GAME.with_suffix(".part")
        try:
            part.write_text(json.dumps(details), encoding="utf-8")
            os.replace(part, SAVED_GAME)
        except OSError as e:
            print(f"Chess Save Error: {e}")

    def load(self):
        """Brings back the unfinished game. Returns False if there is none."""
        try:
            saved = json.loads(SAVED_GAME.read_text(encoding="utf-8"))
            board = chess.Board()
            for move in saved["moves"]: board.push(board.parse_uci(move))
            user_color = saved["user"] == "white"
        except FileNotFoundError:
            return False
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"Chess Load Error: {e}")
            return False
        if how_it_ended(board): return False
        self.board, self.user_color, self.playing = board, user_color, True
        self.result, self.ending, self.stands = "", "", None
        self.last_words = board.ply()
        return True

    def put_away(self):
        """The user closed the board. The game stays saved."""
        self.forget_thoughts()
        self.timer.stop()
        self.maia.session = None # Gives the memory back
        if self.playing and self.board.move_stack:
            self.pet.say("I'll keep our game safe. Say chess when you want to go on.", "relaxed")
        self.pet.carry_on()

    def shut_down(self):
        self.forget_thoughts()
        for thinker in self.thinkers: thinker.wait()
        if self.window:
            self.window.closed.disconnect()
            self.window.close()

    def finish(self, result, ending, event, text=None):
        self.result, self.ending, self.playing = result, ending, False
        self.forget_thoughts()
        self.write_down()
        users = "draw" if result == "1/2-1/2" else "won" if (result == "1-0") == (self.user_color == chess.WHITE) else "lost"
        self.pet.core.diary.note_chess(users, self.board.fullmove_number - (self.board.turn == chess.WHITE), mate="mates" in event, gave_up=event == "resigned")
        SAVED_GAME.unlink(missing_ok=True)
        self.show()
        won, lost, drawn = self.count_results()
        if won + lost + drawn > 1: score = f" That's {won} for you, {lost} for me" + (f" and {drawn} drawn." if drawn else ".")
        else: score = ""
        emotion, line = self.pet.banter.pick(LINES[event])
        text = f"{text or line}{score} Again?"
        self.pet.change_happiness(5)
        self.pet.chat_bubble.add_remark(text)
        self.pet.say(text, emotion)
        self.pet.chat_bubble.games.offer = "chess" # What "yes" starts now

    def write_down(self):
        """Adds the game to chess_games.pgn."""
        game = chess.pgn.Game.from_board(self.board)
        digit = f"{self.pet.config.get('pet_name', 'Digit')} ({self.brain_name()})"
        white, black = ("You", digit) if self.user_color == chess.WHITE else (digit, "You")
        game.headers.update({"Event": "Desktop chess", "Site": "Here", "Date": time.strftime("%Y.%m.%d"), "Round": "-",
                             "White": white, "Black": black, "Result": self.result, "Termination": self.ending})
        try:
            with open(FINISHED_GAMES, "a", encoding="utf-8") as file: print(game, file=file, end="\n\n")
        except OSError as e:
            print(f"Chess Save Error: {e}")

    @staticmethod
    def count_results():
        """How many finished games the user won, lost and drew."""
        try: text = FINISHED_GAMES.read_text(encoding="utf-8")
        except OSError: return 0, 0, 0
        won = lost = drawn = 0
        for white, result in re.findall(r'\[White "(.*?)"\].*?\[Result "(.*?)"\]', text, re.DOTALL):
            if result == "1/2-1/2": drawn += 1
            elif (result == "1-0") == (white == "You"): won += 1
            else: lost += 1
        return won, lost, drawn

    # --- The brain, chosen in Settings or in the board's menu ---

    def brain(self):
        return chess_brains.make(self.pet.config, self.maia)

    def brain_name(self):
        return chess_brains.describe(self.pet.config)

    def build_menu(self):
        menu = self.window.new_menu
        menu.clear()
        for title, color in (("Play White", chess.WHITE), ("Play Black", chess.BLACK)):
            menu.addAction(title).triggered.connect(lambda _, c=color: self.new_game(c))
        menu.addAction("Surprise me").triggered.connect(lambda: self.new_game(random.choice(chess.COLORS)))
        menu.addSeparator()
        group = QActionGroup(menu)
        now = chess_brains.current(self.pet.config)
        for title, choice in chess_brains.choices():
            action = QAction(title, menu, checkable=True)
            action.setChecked(choice == now)
            action.triggered.connect(lambda _, c=choice: self.choose_brain(c))
            group.addAction(action)
            menu.addAction(action)

    def choose_brain(self, choice):
        """Changes who the user plays against, also in the middle of a game."""
        chess_brains.set_current(self.pet.config, choice)
        self.pet.save_config()
        self.settings_changed()

    def settings_changed(self):
        if self.window:
            self.build_menu()
            self.show()

    # --- Turns ---

    def show(self, status=None):
        if not self.window: return
        digit = self.pet.config.get("pet_name", "Digit")
        if self.ending: status = self.ending
        elif status is None:
            mine = self.board.turn == self.user_color
            status = ("Your turn" if mine else f"{digit} is thinking...") + (". You're in check!" if mine and self.board.is_check() else "")
        self.window.show_state(self.board, self.user_color, f"{digit} · {self.brain_name()}", status, self.playing)

    def go_on(self, wait=0):
        """Lets whoever's turn it is move."""
        view = self.window.view
        mine = self.playing and self.board.turn == self.user_color
        view.allow(self.user_color if mine else None)
        self.show()
        if mine:
            if self.stands is None: self.think("judge")
        elif self.playing:
            self.pet.set_sprite("thinking")
            open_moves = self.board.legal_moves.count()
            quick = self.board.ply() < 8 or open_moves < 4
            self.pause.start(wait + round(1000 * (random.uniform(0.5, 1.2) if quick else random.uniform(0.9, 2.8))))
            self.think("move")

    def think(self, kind):
        thinker = Thinker(self.board.copy(), self.brain(), self.maia, kind)
        thinker.done.connect(self.thought)
        # A thread that is dropped while it runs would close all of Digit
        self.thinkers = [each for each in self.thinkers if not each.isFinished()] + [thinker]
        thinker.start()

    def forget_thoughts(self):
        self.pause.stop()
        self.answer_waiting = None
        self.scans = 0
        if self.window: self.window.view.end_flight()
        if self.pet.current_sprite_name == "thinking" and not self.pet.is_thinking(): self.pet.set_sprite(self.pet.resting_face())

    def thought(self, board, found):
        if not self.playing or board.move_stack != self.board.move_stack or board.fen() != self.board.fen(): return # The game went on without it
        if "error" in found:
            self.show("Digit's chess brain is missing. Choose another one under New game.")
            self.forget_thoughts()
        elif found["kind"] == "hint":
            self.window.view.show_hint(found["move"])
            self.show(f"Your turn. {self.board.san(found['move'])} looks good.")
        elif found["kind"] == "judge":
            self.stands = found["user"]
        else:
            self.answer_waiting = found
            self.play_answer()

    def play_answer(self):
        """Moves Digit's piece, once the move is found, the pause is over and Digit is there."""
        found, pet = self.answer_waiting, self.pet
        if found is None or self.pause.isActive() or not self.is_open: return
        if pet.is_dragged or pet.hide_game.active or not pet.is_steady() or pet.is_walking or self.window.view.setup:
            if time.monotonic() - self.last_move_time < 12 or pet.is_dragged or pet.hide_game.active: return # tick() tries again
        if pet.is_sleeping: pet.wake_up()
        self.answer_waiting = None
        self.comment_on_user(found)
        self.stands = found.get("user")
        pet.set_sprite(pet.resting_face())
        glow = pet.body.effects["scan"].get("color") if pet.has_effect("scan") else None
        if glow: self.scans = self.towards_board()
        move = found["move"]
        self.window.view.fly(move, 1.3 if glow else 0.5, lambda: self.digit_moved(move), glow)

    def digit_moved(self, move):
        self.scans = 0
        board, event = self.board, None
        if board.is_en_passant(move): event = "en passant"
        elif board.is_capture(move) and board.piece_type_at(move.to_square) == chess.QUEEN: event = "took queen"
        elif board.is_castling(move): event = "castle"
        elif move.promotion: event = "promotion"
        if not event and board.gives_check(move): event = "check"
        self.push(move)
        if self.playing and event: self.remark(event, sure=event != "castle")

    def user_moves(self, move):
        if not self.playing or self.board.turn != self.user_color or move not in self.board.legal_moves: return
        self.push(move)

    def push(self, move):
        noise = "chess_capture" if self.board.is_capture(move) else "chess_move"
        self.board.push(move)
        if how_it_ended(self.board): noise = "chess_end"
        elif self.board.is_check(): noise = "chess_check"
        self.pet.sounds.play(noise)
        self.last_move_time = time.monotonic()
        self.pet.last_activity_time = time.time()
        self.was_patient = False
        self.window.view.show_position(self.board)
        self.save()
        outcome = how_it_ended(self.board)
        if outcome is None:
            self.go_on()
        elif outcome.winner is None:
            self.finish("1/2-1/2", ENDINGS.get(outcome.termination, "It's a draw."), "draw", ENDINGS.get(outcome.termination))
        else:
            won = outcome.winner == self.user_color
            self.finish(outcome.result(), "Checkmate. You win!" if won else "Checkmate. Digit wins.", "user mates" if won else "digit mates")

    def comment_on_user(self, found):
        """Reacts to what the user just did, if that was something special."""
        if not self.board.move_stack: return
        move = self.board.peek()
        before = self.board.copy()
        before.pop()
        change = None
        if self.stands is not None and "digit" in found: change = (1 - found["digit"]) - self.stands
        if before.is_capture(move) and before.piece_type_at(move.to_square) == chess.QUEEN and (change is None or change > -0.1): self.remark("lost queen", sure=True)
        elif move.promotion: self.remark("user promotion", sure=True)
        elif change is not None and change < -0.22: self.remark("blunder")
        elif change is not None and change > 0.13: self.remark("good")
        elif self.board.is_check(): self.remark("checked")

    def panic(self, about, chance):
        """What Digit says if it loses its nerve, like C-3PO, or None. Only Digit's own body is a nervous robot."""
        return self.pet.banter.panic(about, chance) if "robot" in self.pet.effects_now() else None

    def opening_words(self):
        """Returns (emotion, line) for the start of a game."""
        hard = self.brain_name().endswith(("Strong", "Master"))
        return (self.panic("chess", 0.5) if hard else None) or self.pet.banter.pick(LINES["start"])

    def remark(self, event, sure=False):
        """Says something, but not after every move."""
        if not sure and self.board.ply() - self.last_words < 5: return
        self.last_words = self.board.ply()
        going_badly = event in ("lost queen", "good") and self.stands is not None and self.stands > 0.6
        emotion, line = (self.panic("doomed", 0.4) if going_badly else None) or self.pet.banter.pick(LINES[event])
        self.pet.say(line, emotion)

    # --- What the user asks for ---

    def do(self, wish):
        """One of the buttons, or the same in words. Returns what to say, or "" if that is said already."""
        self.last_move_time = time.monotonic()
        if wish == "undo":
            return self.take_back()
        if not self.playing: return "We're not in the middle of a game."
        if wish == "hint":
            if self.board.turn != self.user_color: return "It's my turn!"
            self.think("hint")
            return "Look at the green squares. That's all you get."
        if wish == "resign":
            self.finish("0-1" if self.user_color == chess.WHITE else "1-0", "You resigned. Digit wins.", "resigned")
            return ""
        if wish == "draw":
            if self.stands is not None and self.stands > 0.42 and self.board.fullmove_number >= 15:
                self.finish("1/2-1/2", "A draw, by agreement.", "draw")
                return ""
            text = "A draw? No way, this is getting good."
            self.show(f"{text} {'Your turn' if self.board.turn == self.user_color else ''}")
            return text
        return ""

    def take_back(self):
        if self.board.turn != self.user_color and not self.board.move_stack or not any(self.color_of(i) == self.user_color for i in range(self.board.ply())):
            return "There's nothing to take back yet."
        self.forget_thoughts()
        if not self.playing: # Goes on after the end
            self.playing, self.result, self.ending = True, "", ""
            self.drop_last_record()
        self.board.pop()
        while self.board.turn != self.user_color: self.board.pop()
        self.stands = None
        self.window.view.show_position(self.board)
        self.save()
        self.go_on()
        self.remark("undo")
        return ""

    @staticmethod
    def color_of(ply):
        return ply % 2 == 0

    @staticmethod
    def drop_last_record():
        """A game that goes on after its end isn't finished."""
        try:
            text = FINISHED_GAMES.read_text(encoding="utf-8")
            FINISHED_GAMES.write_text(text[:max(0, text.rfind("[Event "))], encoding="utf-8")
        except OSError as e:
            print(f"Chess Save Error: {e}")

    def answer(self, said):
        """What to say to a message about the game on the board, or None if it isn't about that.
        "" means that Digit has said it already."""
        if not self.is_open or self.pet.hide_game.active: return None
        if CLOSE.fullmatch(said):
            self.window.close()
            return ""
        if NEW.fullmatch(said):
            self.new_game()
            return self.opening_words()[1]
        if UNDO.fullmatch(said): return self.do("undo")
        if not self.playing: return None
        for pattern, wish in ((RESIGN, "resign"), (HINT, "hint"), (DRAW, "draw")):
            if pattern.fullmatch(said): return self.do(wish)
        if WINNING.fullmatch(said):
            if self.stands is None: return "Too early to say."
            return ("You are. For now." if self.stands > 0.62 else "Me! No offense." if self.stands < 0.38 else "It's about even. Exciting!")
        moves = read_move(said, self.board)
        if moves is None: return None
        if self.board.turn != self.user_color: return "Wait, it's my turn!"
        if len(moves) == 1:
            text = self.board.san(moves[0])
            self.user_moves(moves[0])
            return f"{text}. Got it." if self.playing else ""
        if not moves: return "That move isn't allowed. Try another one."
        starts = " or ".join(sorted({chess.square_name(move.from_square) for move in moves}))
        return f"Which one? The one on {starts}?"

    # --- Where Digit is ---

    def tick(self):
        pet = self.pet
        if not self.is_open: return
        if self.answer_waiting: self.play_answer()
        if not self.active or pet.hide_game.active: return
        waited = time.monotonic() - self.last_move_time
        if self.board.turn == self.user_color and waited > 150 and not self.was_patient and not pet.is_sleeping and not pet.chat_bubble.isVisible():
            self.was_patient = True
            self.remark("waiting", sure=True)
        self.stay_beside()

    def stay_beside(self):
        """Brings Digit next to the board, also after the user moved either of them."""
        pet = self.pet
        if (pet.is_dragged or pet.is_sleeping or pet.chat_bubble.isVisible() or pet.mischief.is_active or not pet.is_steady() or pet.wrap
                or pet.walk_goal is not None or pet.route or self.scans): return
        box = self.window.frameGeometry()
        screen = QApplication.screenAt(box.center())
        if screen is None: return
        x = self.spot(box, screen.geometry())
        if screen is not pet.current_screen():
            place = next(p for p in pet.places() if p.screen is screen)
            pet.travel(place, x)
        elif abs(x - pet.x_pos - pet.wide / 2) > max(20, 0.2 * pet.wide):
            if pet.walk_to(x): pet.pace = 1.7

    def spot(self, box, area):
        """The middle of Digit's place, on the side with more room. It keeps the side it has if it can."""
        pet = self.pet
        half = pet.side_room(QApplication.screenAt(box.center())) # Without the empty space beside the character
        room = {-1: box.left() - area.left(), 1: area.right() - box.right()}
        needs = 2 * half + CLOSE_TO_BOARD
        if self.side is None or room[self.side] < needs:
            here = 1 if pet.x_pos + pet.wide / 2 > box.center().x() else -1
            self.side = here if room[here] >= needs else max(room, key=room.get)
        x = box.right() + CLOSE_TO_BOARD + half if self.side == 1 else box.left() - CLOSE_TO_BOARD - half
        return max(area.left() + half, min(area.right() - half, x))
