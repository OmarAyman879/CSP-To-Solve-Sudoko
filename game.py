"""
game.py
"""

from typing import List, Optional, Set, Tuple


# A board is a 9x9 list of lists of ints. 0 means "empty cell".
Board = List[List[int]]
# A cell is a (row, col) pair, both from 0 to 8.
Cell = Tuple[int, int]

GRID_SIZE: int = 9
BOX_SIZE: int = 3


def create_empty_board() -> Board:
    """Return a 9x9 grid filled with 0s."""
    return [[0 for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]


class SudokuGame:
    """Represents a 9x9 Sudoku board and enforces game constraints."""

    def __init__(self, board: Optional[Board] = None) -> None:
        """Initialize the game with a given 9x9 board or an empty 9x9 board."""
        # The current grid (numbers the player / solver has placed so far).
        self.board: Board = create_empty_board()
        # Cells that came with the puzzle. They cannot be changed by the player.
        self.fixed_cells: Set[Cell] = set()
        # reset() does the real work (validates the shape, copies, finds fixed cells).
        self.reset(board)

    def reset(self, board: Optional[Board] = None) -> None:
        """Reset the current board (and fixed/initial cells) to a new board or empty grid."""
        if board is None:
            board = create_empty_board()

        # Make sure the given board really is 9x9 with numbers from 0 to 9.
        if len(board) != GRID_SIZE:
            raise ValueError("Board must have 9 rows")
        for row in board:
            if len(row) != GRID_SIZE:
                raise ValueError("Every row must have 9 columns")
            for value in row:
                if not isinstance(value, int) or value < 0 or value > 9:
                    raise ValueError("Cell values must be integers from 0 to 9")

        # Copy the numbers so the game never shares memory with the caller's list.
        self.board = [list(row) for row in board]

        # Every number that is on the board at the start is a "given" (locked) cell.
        self.fixed_cells = set()
        for row in range(GRID_SIZE):
            for col in range(GRID_SIZE):
                if self.board[row][col] != 0:
                    self.fixed_cells.add((row, col))

    def clone_board(self) -> Board:
        """Return a deep copy of the current 9x9 grid."""
        return [list(row) for row in self.board]

    def is_fixed_cell(self, row: int, col: int) -> bool:
        """Return True if (row, col) was pre-filled in the initial puzzle."""
        return (row, col) in self.fixed_cells

    def is_valid_placement(self, row: int, col: int, value: int, board: Optional[Board] = None) -> bool:
        """
        Check whether placing `value` (1..9) at (row, col) respects row, column,
        and 3x3 subgrid uniqueness constraints.
        """
        # Use the game's own board unless another one was passed in.
        if board is None:
            board = self.board

        # Position and value must make sense.
        if not (0 <= row < GRID_SIZE and 0 <= col < GRID_SIZE):
            return False
        if value < 1 or value > 9:
            return False

        # The value must not already be in any peer of this cell.
        # (The cell itself is not a peer, so re-typing the same number is fine.)
        for peer_row, peer_col in self.get_peers(row, col):
            if board[peer_row][peer_col] == value:
                return False
        return True

    def set_cell(self, row: int, col: int, value: int) -> bool:
        """
        Attempt to set cell (row, col) to `value` (0 to clear, 1..9 to place).
        Return True if valid/applied, False if it violates constraints or is locked.
        """
        if not (0 <= row < GRID_SIZE and 0 <= col < GRID_SIZE):
            return False

        # Pre-filled cells are locked.
        if self.is_fixed_cell(row, col):
            return False

        # Clearing a cell is always allowed.
        if value == 0:
            self.board[row][col] = 0
            return True

        # Reject digits outside 1..9 and digits that break a Sudoku rule.
        if value < 1 or value > 9:
            return False
        if not self.is_valid_placement(row, col, value):
            return False

        self.board[row][col] = value
        return True

    def find_empty_cell(self, board: Optional[Board] = None) -> Optional[Cell]:
        """Return the (row, col) of the next empty cell (value == 0), or None if full."""
        if board is None:
            board = self.board
        for row in range(GRID_SIZE):
            for col in range(GRID_SIZE):
                if board[row][col] == 0:
                    return (row, col)
        return None

    def is_board_complete(self, board: Optional[Board] = None) -> bool:
        """Return True if all 81 cells are filled with valid digits 1..9."""
        if board is None:
            board = self.board

        # Every cell must be filled.
        if self.find_empty_cell(board) is not None:
            return False

        # Every row, column and box must contain exactly the digits 1..9.
        all_digits = set(range(1, 10))
        for i in range(GRID_SIZE):
            row_values = set(board[i])
            col_values = set(board[r][i] for r in range(GRID_SIZE))
            if row_values != all_digits or col_values != all_digits:
                return False

        for box_row in range(0, GRID_SIZE, BOX_SIZE):
            for box_col in range(0, GRID_SIZE, BOX_SIZE):
                box_values = set()
                for r in range(box_row, box_row + BOX_SIZE):
                    for c in range(box_col, box_col + BOX_SIZE):
                        box_values.add(board[r][c])
                if box_values != all_digits:
                    return False
        return True

    def get_peers(self, row: int, col: int) -> List[Cell]:
        """Return all unique peer coordinates sharing the same row, column, or 3x3 box."""
        peers: List[Cell] = []

        # Same row
        for c in range(GRID_SIZE):
            if c != col:
                peers.append((row, c))

        # Same column
        for r in range(GRID_SIZE):
            if r != row:
                peers.append((r, col))

        # Same 3x3 box (skip cells already added by the row/column loops)
        box_row_start = (row // BOX_SIZE) * BOX_SIZE
        box_col_start = (col // BOX_SIZE) * BOX_SIZE
        for r in range(box_row_start, box_row_start + BOX_SIZE):
            for c in range(box_col_start, box_col_start + BOX_SIZE):
                if r != row and c != col:
                    peers.append((r, c))

        return peers
