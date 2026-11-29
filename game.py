"""
game.py
-------
Sudoku game state, rule/constraint validation, and empty/random board initialization.
You will implement the core game logic here.
"""

from typing import List, Tuple, Optional


Board = List[List[int]]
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
        raise NotImplementedError("Implement __init__")

    def reset(self, board: Optional[Board] = None) -> None:
        """Reset the current board (and fixed/initial cells) to a new board or empty grid."""
        raise NotImplementedError("Implement reset")

    def clone_board(self) -> Board:
        """Return a deep copy of the current 9x9 grid."""
        raise NotImplementedError("Implement clone_board")

    def is_fixed_cell(self, row: int, col: int) -> bool:
        """Return True if (row, col) was pre-filled in the initial puzzle."""
        raise NotImplementedError("Implement is_fixed_cell")

    def is_valid_placement(self, row: int, col: int, value: int, board: Optional[Board] = None) -> bool:
        """
        Check whether placing `value` (1..9) at (row, col) respects row, column,
        and 3x3 subgrid uniqueness constraints.
        """
        raise NotImplementedError("Implement is_valid_placement")

    def set_cell(self, row: int, col: int, value: int) -> bool:
        """
        Attempt to set cell (row, col) to `value` (0 to clear, 1..9 to place).
        Return True if valid/applied, False if it violates constraints or is locked.
        """
        raise NotImplementedError("Implement set_cell")

    def find_empty_cell(self, board: Optional[Board] = None) -> Optional[Cell]:
        """Return the (row, col) of the next empty cell (value == 0), or None if full."""
        raise NotImplementedError("Implement find_empty_cell")

    def is_board_complete(self, board: Optional[Board] = None) -> bool:
        """Return True if all 81 cells are filled with valid digits 1..9."""
        raise NotImplementedError("Implement is_board_complete")

    def get_peers(self, row: int, col: int) -> List[Cell]:
        """Return all unique peer coordinates sharing the same row, column, or 3x3 box."""
        raise NotImplementedError("Implement get_peers")
