"""
gui.py
------
GUI for the Sudoku CSP Solver (Mode 1: AI solver visualization, Mode 2: user board
input / interactive play & validation, plus Arc Consistency step/tree display).
You will implement the interface and event handlers here.
"""

from typing import Optional
from game import SudokuGame, create_empty_board
from algorithm import SudokuCSP, generate_random_puzzle, solve_backtracking


class SudokuGUI:
    """GUI controller for interacting with SudokuGame and CSP/Backtracking solvers."""

    def __init__(self, game: Optional[SudokuGame] = None) -> None:
        """Initialize window/widgets, mode selector (Mode 1 / Mode 2), and state."""
        raise NotImplementedError("Implement __init__")

    def set_mode(self, mode: int) -> None:
        """Switch between Mode 1 (AI solving visualization) and Mode 2 (user input/solve)."""
        raise NotImplementedError("Implement set_mode")

    def clear_board(self) -> None:
        """Reset the GUI and underlying game to an empty 9x9 board."""
        raise NotImplementedError("Implement clear_board")

    def generate_puzzle(self, difficulty: str = "medium") -> None:
        """Generate a new solvable random puzzle and refresh the grid."""
        raise NotImplementedError("Implement generate_puzzle")

    def validate_and_read_board(self) -> bool:
        """Read user-entered values from the grid and validate constraints/solvability."""
        raise NotImplementedError("Implement validate_and_read_board")

    def run_arc_consistency_step(self) -> None:
        """Run arc consistency / singleton updates and display step trace / tree info."""
        raise NotImplementedError("Implement run_arc_consistency_step")

    def run_ai_solver(self) -> None:
        """Solve the board using CSP arc consistency + backtracking and animate/display steps."""
        raise NotImplementedError("Implement run_ai_solver")

    def run(self) -> None:
        """Start the GUI main event loop."""
        raise NotImplementedError("Implement run")


if __name__ == "__main__":
    app = SudokuGUI()
    app.run()
