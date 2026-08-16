"""
Scacchiera interattiva a schermo intero, costruita con Textual.

Dipendenze:
    pip install chess textual

Uso:
    python3 chess_tui.py [profondita]

Controlli:
    - Click su un pezzo del Bianco per selezionarlo (le mosse legali
      si illuminano).
    - Click su una casa evidenziata per muovere.
    - Click di nuovo sul pezzo selezionato (o tasto "esc") per deselezionare.
    - "n" per una nuova partita, "q" per uscire.

Il Nero è giocato dal motore (minimax + alpha-beta, vedi chess_engine.py),
eseguito in un thread separato per non bloccare l'interfaccia.
"""

import sys
import chess

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static, Footer, Header, RichLog
from textual.reactive import reactive
from textual import work
from textual.binding import Binding

from chess_engine import find_best_move


# La selezione di variazione U+FE0F chiede la presentazione "emoji" del
# glifo: nei terminali con font che la supportano (iTerm2, Kitty, WezTerm,
# VS Code) il pezzo viene disegnato a doppia larghezza e più grande. Se il
# terminale non la supporta, il carattere resta comunque leggibile.
PIECE_UNICODE = {
    "P": "♙\ufe0f", "N": "♘\ufe0f", "B": "♗\ufe0f",
    "R": "♖\ufe0f", "Q": "♕\ufe0f", "K": "♔\ufe0f",
    "p": "♟\ufe0f", "n": "♞\ufe0f", "b": "♝\ufe0f",
    "r": "♜\ufe0f", "q": "♛\ufe0f", "k": "♚\ufe0f",
}

LIGHT_BG = "#eeeed2"
DARK_BG = "#769656"
SELECTED_BG = "#f6f669"
LEGAL_BG = "#b3c15c"
LEGAL_CAPTURE_BG = "#e0793c"
LAST_MOVE_BG = "#cdd26a"
CHECK_BG = "#e05252"

CELL_WIDTH = 9
CELL_HEIGHT = 5


class Square(Static):
    """Una casa cliccabile della scacchiera."""

    def __init__(self, square_index: int):
        super().__init__("", markup=False)
        self.square_index = square_index

    def on_click(self) -> None:
        board_app: "ChessApp" = self.app  # type: ignore
        board_app.handle_square_click(self.square_index)


class ChessApp(App):
    CSS = f"""
    Screen {{
        layout: horizontal;
    }}

    #board-area {{
        width: auto;
        height: auto;
        padding: 1 2;
    }}

    #board-area Horizontal {{
        height: auto;
        margin: 0;
        padding: 0;
    }}

    #labels-top, #labels-bottom {{
        height: 1;
    }}

    .label {{
        width: {CELL_WIDTH};
        content-align: center middle;
        color: $text-muted;
        margin: 0;
        padding: 0;
    }}

    .rank-label {{
        width: 3;
        content-align: center middle;
        color: $text-muted;
        margin: 0;
        padding: 0;
    }}

    .corner {{
        width: 3;
        margin: 0;
        padding: 0;
    }}

    Square {{
        width: {CELL_WIDTH};
        height: {CELL_HEIGHT};
        content-align: center middle;
        text-style: bold;
        margin: 0;
        padding: 0;
        border: none;
    }}

    #sidebar {{
        width: 40;
        padding: 1 2;
        border-left: solid $accent;
    }}

    #status {{
        height: 3;
        content-align: left middle;
        text-style: bold;
    }}

    RichLog {{
        border: solid $accent;
        height: 1fr;
    }}
    """

    BINDINGS = [
        Binding("n", "new_game", "Nuova partita"),
        Binding("escape", "deselect", "Deseleziona"),
        Binding("q", "quit", "Esci"),
    ]

    selected_square: reactive[int | None] = reactive(None)
    thinking: reactive[bool] = reactive(False)

    def __init__(self, depth: int = 4):
        super().__init__()
        self.depth = depth
        self.board = chess.Board()
        self.last_move: chess.Move | None = None
        self.squares: dict[int, Square] = {}

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)

        with Horizontal():
            with Vertical(id="board-area"):
                with Horizontal(id="labels-top"):
                    yield Static("", classes="corner")
                    for f in range(8):
                        yield Static(chess.FILE_NAMES[f], classes="label")

                for rank in range(7, -1, -1):
                    with Horizontal():
                        yield Static(str(rank + 1), classes="rank-label")
                        for file in range(8):
                            sq_index = chess.square(file, rank)
                            square_widget = Square(sq_index)
                            self.squares[sq_index] = square_widget
                            yield square_widget

                with Horizontal(id="labels-bottom"):
                    yield Static("", classes="corner")
                    for f in range(8):
                        yield Static(chess.FILE_NAMES[f], classes="label")

            with Vertical(id="sidebar"):
                yield Static("Turno: Bianco", id="status")
                yield RichLog(id="log", wrap=True, markup=True)

        yield Footer()

    def on_mount(self) -> None:
        self.refresh_board()
        self.log_widget = self.query_one("#log", RichLog)
        self.status_widget = self.query_one("#status", Static)
        self.log_widget.write("[bold]Nuova partita.[/bold] Tu sei il Bianco.")

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def square_base_color(self, square_index: int) -> str:
        file = chess.square_file(square_index)
        rank = chess.square_rank(square_index)
        return LIGHT_BG if (file + rank) % 2 == 0 else DARK_BG

    def refresh_board(self) -> None:
        legal_targets: dict[int, bool] = {}
        if self.selected_square is not None:
            for move in self.board.legal_moves:
                if move.from_square == self.selected_square:
                    legal_targets[move.to_square] = self.board.is_capture(move)

        king_square = None
        if self.board.is_check():
            king_square = self.board.king(self.board.turn)

        for sq_index, widget in self.squares.items():
            piece = self.board.piece_at(sq_index)
            glyph = PIECE_UNICODE.get(piece.symbol(), "") if piece else ""
            widget.update(glyph)

            if sq_index == self.selected_square:
                bg = SELECTED_BG
            elif sq_index == king_square:
                bg = CHECK_BG
            elif sq_index in legal_targets:
                bg = LEGAL_CAPTURE_BG if legal_targets[sq_index] else LEGAL_BG
            elif self.last_move and sq_index in (self.last_move.from_square, self.last_move.to_square):
                bg = LAST_MOVE_BG
            else:
                bg = self.square_base_color(sq_index)

            widget.styles.background = bg
            widget.styles.color = "#000000" if piece is None or piece.color else "#1a1a1a"

        self.update_status()

    def update_status(self) -> None:
        if not hasattr(self, "status_widget"):
            return
        if self.board.is_checkmate():
            winner = "Nero" if self.board.turn == chess.WHITE else "Bianco"
            text = f"Scacco matto! Vince il {winner}."
        elif self.board.is_stalemate():
            text = "Stallo: patta."
        elif self.board.is_insufficient_material():
            text = "Patta: materiale insufficiente."
        elif self.thinking:
            text = "Il motore sta pensando..."
        else:
            turn = "Bianco" if self.board.turn == chess.WHITE else "Nero"
            check = "  (scacco!)" if self.board.is_check() else ""
            text = f"Turno: {turn}{check}"
        self.status_widget.update(text)

    # ------------------------------------------------------------------
    # Interazione
    # ------------------------------------------------------------------

    def handle_square_click(self, square_index: int) -> None:
        if self.thinking or self.board.is_game_over():
            return
        if self.board.turn != chess.WHITE:
            return  # aspetta il motore

        piece = self.board.piece_at(square_index)

        if self.selected_square is None:
            if piece is not None and piece.color == chess.WHITE:
                self.selected_square = square_index
                self.refresh_board()
            return

        if square_index == self.selected_square:
            self.selected_square = None
            self.refresh_board()
            return

        move = self._build_move(self.selected_square, square_index)

        if move in self.board.legal_moves:
            self._push_move(move)
            self.selected_square = None
            self.refresh_board()
            if not self.board.is_game_over():
                self.trigger_engine_move()
        elif piece is not None and piece.color == chess.WHITE:
            self.selected_square = square_index
            self.refresh_board()
        else:
            self.selected_square = None
            self.refresh_board()

    def _build_move(self, from_sq: int, to_sq: int) -> chess.Move:
        piece = self.board.piece_at(from_sq)
        promotion = None
        if piece and piece.piece_type == chess.PAWN:
            to_rank = chess.square_rank(to_sq)
            if to_rank in (0, 7):
                promotion = chess.QUEEN  # promozione automatica a Donna
        return chess.Move(from_sq, to_sq, promotion=promotion)

    def _push_move(self, move: chess.Move) -> None:
        san = self.board.san(move)
        mover = "Bianco" if self.board.turn == chess.WHITE else "Nero"
        self.board.push(move)
        self.last_move = move
        self.log_widget.write(f"{mover}: [bold]{san}[/bold]")

    # ------------------------------------------------------------------
    # Motore (thread separato)
    # ------------------------------------------------------------------

    def trigger_engine_move(self) -> None:
        self.thinking = True
        self.update_status()
        self.compute_engine_move()

    @work(thread=True, exclusive=True)
    def compute_engine_move(self) -> None:
        move = find_best_move(self.board, depth=self.depth)
        self.call_from_thread(self._apply_engine_move, move)

    def _apply_engine_move(self, move: chess.Move | None) -> None:
        self.thinking = False
        if move is not None:
            self._push_move(move)
        self.refresh_board()

    # ------------------------------------------------------------------
    # Azioni
    # ------------------------------------------------------------------

    def action_new_game(self) -> None:
        self.board = chess.Board()
        self.last_move = None
        self.selected_square = None
        self.thinking = False
        self.log_widget.clear()
        self.log_widget.write("[bold]Nuova partita.[/bold] Tu sei il Bianco.")
        self.refresh_board()

    def action_deselect(self) -> None:
        self.selected_square = None
        self.refresh_board()


if __name__ == "__main__":
    depth_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    ChessApp(depth=depth_arg).run()
