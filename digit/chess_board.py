"""The chess board window: draws the position, and turns clicks and drags into legal moves.

It knows nothing about Digit or who plays. chess_match.py listens to its signals.
The pieces are Colin M.L. Burnett's, from the chess package.
"""
import math
import random

import chess
import chess.svg
from PyQt6.QtCore import QByteArray, QElapsedTimer, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QRadialGradient
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QTextEdit, QVBoxLayout, QWidget

LIGHT, DARK = QColor("#d9e4ee"), QColor("#6f8fae")
FRAME = QColor("#1d2733")
LAST_MOVE = QColor(99, 236, 255, 95)
CHOSEN = QColor(255, 214, 80, 150)
HINT = QColor(120, 230, 120, 150)
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
STYLE = """
QWidget#chess { background: #1d2733; }
QLabel { color: #dbe7f3; }
QTextEdit { background: #16202b; color: #b9cbdc; border: none; border-radius: 6px; padding: 4px; }
QPushButton { background: #2c3b4c; color: #e8f1fa; border: none; border-radius: 6px; padding: 6px 12px; }
QPushButton:hover { background: #3a4f66; }
QPushButton:disabled { color: #66788a; }
QPushButton::menu-indicator { width: 0; }
"""


class BoardView(QWidget):
    moved = pyqtSignal(chess.Move)
    FRAME_MS = 16

    def __init__(self, parent=None):
        super().__init__(parent)
        self.board = chess.Board()
        self.bottom = chess.WHITE # The color at the bottom
        self.may_move = None # The color the user may move now, or None
        self.chosen = None # The square of the piece the user picked up
        self.dragging = False
        self.was_chosen = False # Before this press, so a second click lets go
        self.mouse = QPointF()
        self.press = QPointF()
        self.hint = None
        self.flight = None # The piece on its way: (move, glow color or None, seconds, what to do then)
        self.setup = None # How long each piece waits before it drops in, while the board is being set up
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.pictures = {}
        self.drawers = {symbol: QSvgRenderer(QByteArray(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">{chess.svg.PIECES[symbol]}</svg>'.encode()))
            for symbol in "KQRBNPkqrbnp"}
        self.setMouseTracking(True)
        self.setMinimumSize(280, 280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    # --- Where things are ---

    def sizeHint(self): return QSize(520, 520)

    @property
    def square(self):
        return (min(self.width(), self.height()) - 2 * self.margin) / 8

    @property
    def margin(self):
        return max(14, min(self.width(), self.height()) // 28)

    def corner(self):
        side = 8 * self.square
        return (self.width() - side) / 2, (self.height() - side) / 2

    def rect_of(self, square):
        x, y = chess.square_file(square), chess.square_rank(square)
        if self.bottom == chess.WHITE: y = 7 - y
        else: x = 7 - x
        left, top = self.corner()
        return QRectF(left + x * self.square, top + y * self.square, self.square, self.square)

    def square_at(self, point):
        left, top = self.corner()
        x, y = math.floor((point.x() - left) / self.square), math.floor((point.y() - top) / self.square)
        if not (0 <= x < 8 and 0 <= y < 8): return None
        return chess.square(x, 7 - y) if self.bottom == chess.WHITE else chess.square(7 - x, y)

    def picture(self, symbol, size):
        ratio = self.devicePixelRatioF()
        key = symbol, round(size * ratio)
        if key not in self.pictures:
            if len(self.pictures) > 60: self.pictures.clear() # The window was resized
            pixmap = QPixmap(key[1], key[1])
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            self.drawers[symbol].render(painter)
            painter.end()
            pixmap.setDevicePixelRatio(ratio)
            self.pictures[key] = pixmap
        return self.pictures[key]

    # --- What chess_match.py uses ---

    def show_position(self, board, bottom=None):
        self.end_flight()
        self.board = board.copy()
        if bottom is not None: self.bottom = bottom
        self.hint = None
        self.let_go()

    def set_up(self):
        """Lets the pieces drop onto the board, one after the other."""
        self.setup = {square: 0.03 * i for i, square in enumerate(random.sample(list(self.board.piece_map()), len(self.board.piece_map())))}
        self.clock.start()
        self.timer.start(self.FRAME_MS)

    def allow(self, color):
        """Lets the user move this color, or nobody (None)."""
        self.may_move = color
        if color is None: self.let_go()
        self.update()

    def show_hint(self, move):
        self.hint = move
        self.update()

    def fly(self, move, seconds, then, glow=None):
        """Moves a piece across the board, then calls then(). With a glow it floats."""
        self.end_flight()
        self.let_go()
        self.setup = None
        self.flight = (move, glow, seconds, then)
        self.clock.start()
        self.timer.start(self.FRAME_MS)

    def end_flight(self):
        """Forgets a piece on its way, without calling then()."""
        self.flight = None

    def tick(self):
        seconds = self.clock.elapsed() / 1000
        if self.setup and seconds > max(self.setup.values()) + 0.3: self.setup = None
        if self.flight and seconds >= self.flight[2]:
            then, self.flight = self.flight[3], None
            then()
        if not self.flight and not self.setup: self.timer.stop()
        self.update()

    def let_go(self):
        self.chosen, self.dragging = None, False
        self.update()

    # --- The mouse ---

    def goals(self):
        """The squares the chosen piece can go to."""
        if self.chosen is None: return set()
        return {move.to_square for move in self.board.legal_moves if move.from_square == self.chosen}

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            self.let_go()
            return
        self.press = self.mouse = event.position()
        square = self.square_at(event.position())
        if square is None or self.may_move is None:
            self.let_go()
            return
        if self.chosen is not None and square in self.goals():
            self.make(self.chosen, square)
            return
        self.was_chosen = square == self.chosen
        self.chosen = square if self.board.color_at(square) == self.may_move else None
        self.dragging = self.chosen is not None
        self.update()

    def mouseMoveEvent(self, event):
        self.mouse = event.position()
        square = self.square_at(self.mouse)
        mine = square is not None and self.may_move is not None and self.board.color_at(square) == self.may_move
        self.setCursor(Qt.CursorShape.PointingHandCursor if mine or square in self.goals() else Qt.CursorShape.ArrowCursor)
        if self.dragging: self.update()

    def mouseReleaseEvent(self, event):
        if not self.dragging: return
        self.dragging = False
        square = self.square_at(event.position())
        if square in self.goals():
            self.make(self.chosen, square)
        elif square == self.chosen and self.was_chosen:
            self.let_go()
        self.update() # Otherwise it stays chosen, for a click on the goal

    def make(self, start, end):
        moves = [move for move in self.board.legal_moves if move.from_square == start and move.to_square == end]
        self.let_go()
        if len(moves) > 1: # A pawn reaches the other side
            names = {chess.QUEEN: "Queen", chess.ROOK: "Rook", chess.BISHOP: "Bishop", chess.KNIGHT: "Knight"}
            menu = QMenu(self)
            for kind, name in names.items():
                action = menu.addAction(name)
                action.setIcon(self.icon(chess.Piece(kind, self.board.turn).symbol()))
                action.setData(chess.Move(start, end, kind))
            before = self.board.fen()
            chosen = menu.exec(self.mapToGlobal(self.rect_of(end).bottomLeft().toPoint()))
            if chosen is None or self.may_move is None or self.board.fen() != before: return
            moves = [chosen.data()]
        self.moved.emit(moves[0])

    def icon(self, symbol):
        from PyQt6.QtGui import QIcon
        return QIcon(self.picture(symbol, 28))

    # --- Drawing ---

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), FRAME)
        self.draw_squares(painter)
        self.draw_pieces(painter)
        painter.end()

    def draw_squares(self, painter):
        last = self.board.peek() if self.board.move_stack else None
        goals = self.goals()
        checked = self.board.king(self.board.turn) if self.board.is_check() else None
        letters = QFont(painter.font())
        letters.setPixelSize(max(9, round(self.margin * 0.62)))
        painter.setFont(letters)
        for square in chess.SQUARES:
            box = self.rect_of(square)
            painter.fillRect(box, DARK if (chess.square_file(square) + chess.square_rank(square)) % 2 == 0 else LIGHT)
            if last and square in (last.from_square, last.to_square): painter.fillRect(box, LAST_MOVE)
            if self.hint and square in (self.hint.from_square, self.hint.to_square): painter.fillRect(box, HINT)
            if square == self.chosen: painter.fillRect(box, CHOSEN)
            if square == checked:
                red = QRadialGradient(box.center(), box.width() * 0.7)
                red.setColorAt(0, QColor(255, 40, 40, 230))
                red.setColorAt(1, QColor(255, 40, 40, 0))
                painter.fillRect(box, red)
            if square in goals:
                painter.setPen(Qt.PenStyle.NoPen)
                if self.board.piece_at(square):
                    painter.setPen(QPen(QColor(20, 40, 60, 120), box.width() * 0.07))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(box.adjusted(*(box.width() * 0.06 * k for k in (1, 1, -1, -1))))
                else:
                    painter.setBrush(QColor(20, 40, 60, 110))
                    painter.drawEllipse(box.center(), box.width() * 0.15, box.width() * 0.15)
        painter.setPen(QColor("#8fa6bb"))
        left, top = self.corner()
        for i in range(8):
            file = "abcdefgh"[i if self.bottom == chess.WHITE else 7 - i]
            rank = str(8 - i if self.bottom == chess.WHITE else i + 1)
            painter.drawText(QRectF(left + i * self.square, top + 8 * self.square, self.square, self.margin), Qt.AlignmentFlag.AlignCenter, file)
            painter.drawText(QRectF(left - self.margin, top + i * self.square, self.margin, self.square), Qt.AlignmentFlag.AlignCenter, rank)

    def draw_pieces(self, painter):
        seconds = self.clock.elapsed() / 1000 if self.clock.isValid() else 0
        flying = self.flight[0] if self.flight else None
        moving = {flying.from_square: flying.to_square} if flying else {}
        if flying and self.board.is_castling(flying): # The rook goes along
            rank = chess.square_rank(flying.from_square)
            start, end = (7, 5) if self.board.is_kingside_castling(flying) else (0, 3)
            moving[chess.square(start, rank)] = chess.square(end, rank)
        on_top = []
        for square, piece in self.board.piece_map().items():
            box = self.rect_of(square)
            if square in moving:
                on_top.append((square, piece))
                continue
            if self.dragging and square == self.chosen:
                painter.setOpacity(0.3)
                self.put(painter, piece, box)
                painter.setOpacity(1)
                continue
            if self.setup:
                share = max(0, min(1, (seconds - self.setup.get(square, 0)) / 0.3))
                if share == 0: continue
                painter.setOpacity(share)
                box.translate(0, -self.square * 0.7 * (1 - share) ** 2)
            self.put(painter, piece, box)
            painter.setOpacity(1)
        for square, piece in on_top:
            _, glow, length, _ = self.flight
            share = max(0, min(1, seconds / length))
            eased = share * share * (3 - 2 * share)
            start, end = self.rect_of(square), self.rect_of(moving[square])
            box = start.translated((end.center() - start.center()) * eased)
            lift = min(1, 5 * share, 5 * (1 - share))
            if glow:
                middle = box.center()
                light = QRadialGradient(middle, self.square * 0.85)
                bright, clear = QColor(glow), QColor(glow)
                bright.setAlphaF(0.85 * lift)
                clear.setAlphaF(0)
                light.setColorAt(0, bright)
                light.setColorAt(1, clear)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(light)
                painter.drawEllipse(middle, self.square * 0.85, self.square * 0.85)
                box.translate(0, -self.square * 0.16 * lift)
            grow = self.square * 0.06 * lift
            self.put(painter, piece, box.adjusted(-grow, -grow, grow, grow))
        if self.dragging and self.chosen is not None:
            piece = self.board.piece_at(self.chosen)
            size = self.square * 1.12
            if piece: self.put(painter, piece, QRectF(self.mouse.x() - size / 2, self.mouse.y() - size / 2, size, size))

    def put(self, painter, piece, box):
        painter.drawPixmap(box, self.picture(piece.symbol(), self.square * 1.12), QRectF())


class BoardWindow(QWidget):
    is_like_a_program = True # For front.py

    closed = pyqtSignal()
    asked = pyqtSignal(str) # "new", "undo", "hint", "draw", "resign"

    def __init__(self, name="Digit"):
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("chess")
        self.setWindowTitle(f"Chess with {name}")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(STYLE)
        self.view = BoardView()
        self.opponent, self.user, self.status = QLabel(), QLabel(), QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.moves = QTextEdit()
        self.moves.setReadOnly(True)
        self.moves.setFixedWidth(140)
        self.moves.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.new_menu, self.more_menu = QMenu(self), QMenu(self)
        self.btn_new = QPushButton("New game")
        self.btn_new.setMenu(self.new_menu)
        self.btn_undo = QPushButton("Take back")
        self.btn_undo.clicked.connect(lambda: self.asked.emit("undo"))
        self.btn_hint = QPushButton("Hint")
        self.btn_hint.clicked.connect(lambda: self.asked.emit("hint"))
        self.btn_draw = QPushButton("Draw?")
        self.btn_draw.clicked.connect(lambda: self.asked.emit("draw"))
        self.btn_resign = QPushButton("Resign")
        self.btn_resign.clicked.connect(lambda: self.asked.emit("resign"))
        buttons = QHBoxLayout()
        for button in (self.btn_new, self.btn_undo, self.btn_hint, self.btn_draw, self.btn_resign): buttons.addWidget(button)

        left = QVBoxLayout()
        left.addWidget(self.opponent)
        left.addWidget(self.view, 1)
        left.addWidget(self.user)
        right = QVBoxLayout()
        right.addWidget(self.moves, 1)
        middle = QHBoxLayout()
        middle.addLayout(left, 1)
        middle.addLayout(right)
        everything = QVBoxLayout(self)
        everything.setContentsMargins(10, 8, 10, 10)
        everything.addLayout(middle, 1)
        everything.addWidget(self.status)
        everything.addLayout(buttons)

    def show_state(self, board, user_color, opponent, status, playing):
        """Everything around the board."""
        taken = {color: [] for color in chess.COLORS}
        for color in chess.COLORS:
            for kind, count in ((chess.QUEEN, 1), (chess.ROOK, 2), (chess.BISHOP, 2), (chess.KNIGHT, 2), (chess.PAWN, 8)):
                missing = max(0, count - len(board.pieces(kind, color)))
                taken[color] += [chess.Piece(kind, color).unicode_symbol()] * missing
        material = {color: sum(value * len(board.pieces(kind, color)) for kind, value in VALUES.items()) for color in chess.COLORS}
        for label, name, color in ((self.opponent, opponent, not user_color), (self.user, "You", user_color)):
            ahead = material[color] - material[not color]
            label.setText(f"<b>{name}</b> &nbsp; <span style='color:#9db4c9'>{''.join(taken[not color])}{f' +{ahead}' if ahead > 0 else ''}</span>")
        self.status.setText(status)
        replay, lines = board.root(), []
        for move in board.move_stack:
            text = replay.san(move)
            if replay.turn == chess.WHITE or not lines: lines.append(f"{replay.fullmove_number}. {'' if replay.turn == chess.WHITE else '... '}{text}")
            else: lines[-1] += f"&nbsp; {text}"
            replay.push(move)
        self.moves.setHtml("<br>".join(lines))
        self.moves.verticalScrollBar().setValue(self.moves.verticalScrollBar().maximum())
        self.btn_undo.setEnabled(any(True for _ in board.move_stack))
        for button in (self.btn_hint, self.btn_draw, self.btn_resign): button.setEnabled(playing)

    def place_on(self, screen):
        """As large as fits well, standing on the bottom of the screen."""
        area = screen.availableGeometry()
        height = round(min(area.height() * 0.78, 760))
        width = min(round(height - 130 + 170), round(area.width() * 0.7))
        self.resize(width, height)
        self.move(area.center().x() - width // 2, area.bottom() - height - 40)

    def closeEvent(self, event):
        super().closeEvent(event)
        self.closed.emit()
