# Scacchi TUI

Scacchiera interattiva in terminale con motore minimax + alpha-beta.

## Setup

```bash
pip install -r requirements.txt
```

## Uso

```bash
python3 chess_tui.py [profondità]   # default 4
```

Click su un pezzo bianco per selezionarlo, click sulla destinazione per muovere.
Il Nero è giocato dal motore.

**Tasti:** `n` nuova partita · `esc` deseleziona · `q` esci

## File

- `chess_engine.py` — motore (valutazione, minimax, alpha-beta)
- `chess_tui.py` — interfaccia Textual
