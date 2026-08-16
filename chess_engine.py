"""
Motore scacchistico basato su minimax con potatura alpha-beta.

Dipendenze:
    pip install chess

Uso:
    python3 chess_engine.py

Gioca da terminale: il bianco è l'utente (inserisce mosse in notazione UCI,
es. "e2e4"), il nero è gestito dal motore.
"""

import chess
import math
import time

# ---------------------------------------------------------------------------
# Valutazione posizionale
# ---------------------------------------------------------------------------

# Valore materiale dei pezzi (in centipawn)
PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

# Piece-square table per i pedoni: incentiva l'avanzamento e il controllo
# del centro. Le altre tabelle sono semplificate per brevità.
PAWN_TABLE = [
     0,   0,   0,   0,   0,   0,   0,   0,
     50, 50,  50,  50,  50,  50,  50,  50,
     10, 10,  20,  30,  30,  20,  10,  10,
      5,  5,  10,  25,  25,  10,   5,   5,
      0,  0,   0,  20,  20,   0,   0,   0,
      5, -5, -10,   0,   0, -10,  -5,   5,
      5, 10,  10, -20, -20,  10,  10,   5,
      0,  0,   0,   0,   0,   0,   0,   0,
]

KNIGHT_TABLE = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

PST = {
    chess.PAWN: PAWN_TABLE,
    chess.KNIGHT: KNIGHT_TABLE,
}


def _pst_value(piece_type: int, square: int, color: bool) -> int:
    """Ritorna il bonus posizionale per un pezzo su una data casa."""
    table = PST.get(piece_type)
    if table is None:
        return 0
    idx = square if color == chess.WHITE else chess.square_mirror(square)
    return table[idx]


def evaluate(board: chess.Board) -> int:
    """
    Valuta la posizione dal punto di vista del bianco:
    punteggio positivo = bianco meglio, negativo = nero meglio.
    """
    if board.is_checkmate():
        # Chi è sotto scacco matto ha appena mosso l'avversario: perde chi
        # è "to move" nella posizione corrente.
        return -math.inf if board.turn == chess.WHITE else math.inf
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUES[piece.piece_type]
        value += _pst_value(piece.piece_type, square, piece.color)
        score += value if piece.color == chess.WHITE else -value

    # Piccolo bonus per la mobilità (numero di mosse legali disponibili)
    mobility = len(list(board.legal_moves))
    score += mobility if board.turn == chess.WHITE else -mobility

    return score


# ---------------------------------------------------------------------------
# Ordinamento mosse (migliora l'efficacia della potatura alpha-beta)
# ---------------------------------------------------------------------------

def order_moves(board: chess.Board, moves):
    def move_score(move):
        score = 0
        if board.is_capture(move):
            captured = board.piece_type_at(move.to_square)
            attacker = board.piece_type_at(move.from_square)
            if captured:
                # MVV-LVA: privilegia catturare pezzi di valore alto con
                # pezzi di valore basso
                score += 10 * PIECE_VALUES.get(captured, 0) - PIECE_VALUES.get(attacker, 0)
        if move.promotion:
            score += 800
        if board.gives_check(move):
            score += 50
        return score

    return sorted(moves, key=move_score, reverse=True)


# ---------------------------------------------------------------------------
# Minimax con potatura alpha-beta
# ---------------------------------------------------------------------------

def minimax(board: chess.Board, depth: int, alpha: float, beta: float,
            maximizing: bool) -> float:
    if depth == 0 or board.is_game_over():
        return evaluate(board)

    moves = order_moves(board, board.legal_moves)

    if maximizing:
        best = -math.inf
        for move in moves:
            board.push(move)
            best = max(best, minimax(board, depth - 1, alpha, beta, False))
            board.pop()
            alpha = max(alpha, best)
            if beta <= alpha:
                break  # potatura beta
        return best
    else:
        best = math.inf
        for move in moves:
            board.push(move)
            best = min(best, minimax(board, depth - 1, alpha, beta, True))
            board.pop()
            beta = min(beta, best)
            if beta <= alpha:
                break  # potatura alpha
        return best


def find_best_move(board: chess.Board, depth: int = 4) -> chess.Move:
    """Ricerca la mossa migliore per il giocatore di turno con profondità fissa."""
    best_move = None
    maximizing = board.turn == chess.WHITE
    best_value = -math.inf if maximizing else math.inf

    moves = order_moves(board, board.legal_moves)
    alpha, beta = -math.inf, math.inf

    for move in moves:
        board.push(move)
        value = minimax(board, depth - 1, alpha, beta, not maximizing)
        board.pop()

        if maximizing and value > best_value:
            best_value, best_move = value, move
            alpha = max(alpha, best_value)
        elif not maximizing and value < best_value:
            best_value, best_move = value, move
            beta = min(beta, best_value)

    return best_move


# ---------------------------------------------------------------------------
# Loop di gioco da terminale
# ---------------------------------------------------------------------------

def play_terminal(depth: int = 4):
    board = chess.Board()

    print("Nuova partita. Tu sei il Bianco. Inserisci mosse in notazione UCI (es. e2e4).")
    print("Digita 'exit' per uscire.\n")

    while not board.is_game_over():
        print(board)
        print()

        if board.turn == chess.WHITE:
            user_input = input("Tua mossa: ").strip()
            if user_input.lower() == "exit":
                return
            try:
                move = chess.Move.from_uci(user_input)
                if move not in board.legal_moves:
                    print("Mossa non legale, riprova.\n")
                    continue
            except ValueError:
                print("Formato non valido (usa notazione UCI, es. e2e4).\n")
                continue
            board.push(move)
        else:
            print("Il motore sta pensando...")
            start = time.time()
            move = find_best_move(board, depth=depth)
            elapsed = time.time() - start
            print(f"Il motore gioca: {move.uci()}  ({elapsed:.1f}s)\n")
            board.push(move)

    print(board)
    print("\nPartita terminata:", board.result())


if __name__ == "__main__":
    play_terminal(depth=4)
