"""
algorithm.py
------------
CSP formulation, Arc Consistency (AC-3 / iterative revision), puzzle generation,
and Backtracking search for Sudoku.

Library used:
    random -> only used to SHUFFLE things when we generate a puzzle, so that
              every new puzzle is different. Everything else is plain Python.
"""

import random
from typing import Dict, List, Set, Tuple, Optional
from game import Board, Cell


Domain = Set[int]
Domains = Dict[Cell, Domain]
Arc = Tuple[Cell, Cell]


# ---------------------------------------------------------------------------
# Small helper functions (used by the CSP class and by backtracking)
# ---------------------------------------------------------------------------

def copy_board(board: Board) -> Board:
    """Return a new board with the same numbers (so we never change the original)."""
    new_board = []
    for row in board:
        new_row = []
        for value in row:
            new_row.append(value)
        new_board.append(new_row)
    return new_board


def get_peers(row: int, col: int) -> List[Cell]:
    """
    Return every cell that shares a row, a column, or a 3x3 box with (row, col).
    The cell itself is NOT included.
    """
    peers = []

    # Same row
    for c in range(9):
        if c != col:
            peers.append((row, c))

    # Same column
    for r in range(9):
        if r != row:
            peers.append((r, col))

    # Same 3x3 box
    box_row_start = (row // 3) * 3
    box_col_start = (col // 3) * 3
    for r in range(box_row_start, box_row_start + 3):
        for c in range(box_col_start, box_col_start + 3):
            cell = (r, c)
            # The row/column loops above may have already added this cell
            if r != row and c != col:
                peers.append(cell)

    return peers


def is_valid_move(board: Board, row: int, col: int, value: int) -> bool:
    """Check that `value` does not already appear in the row, column or box of (row, col)."""
    for peer in get_peers(row, col):
        peer_row = peer[0]
        peer_col = peer[1]
        if board[peer_row][peer_col] == value:
            return False
    return True


def board_has_conflict(board: Board) -> bool:
    """Return True if two equal numbers already break a Sudoku rule on the board."""
    for row in range(9):
        for col in range(9):
            value = board[row][col]
            if value == 0:
                continue
            # Check the value against its peers (the cell itself is not a peer)
            if not is_valid_move(board, row, col, value):
                return True
    return False


def find_empty_cell(board: Board) -> Optional[Cell]:
    """Return the first empty cell (value 0), or None if the board is full."""
    for row in range(9):
        for col in range(9):
            if board[row][col] == 0:
                return (row, col)
    return None


# ---------------------------------------------------------------------------
# CSP formulation + Arc Consistency
# ---------------------------------------------------------------------------

class SudokuCSP:
    """Models Sudoku as a Constraint Satisfaction Problem (CSP)."""

    def __init__(self, board: Board) -> None:
        """Initialize variables (81 cells), domains (1..9 or singleton), and binary arcs."""
        # Variables: one for each cell
        self.cells: List[Cell] = []
        for row in range(9):
            for col in range(9):
                self.cells.append((row, col))

        # Peers of every cell (stored so we do not recompute them again and again)
        self.peers: Dict[Cell, List[Cell]] = {}
        for cell in self.cells:
            self.peers[cell] = get_peers(cell[0], cell[1])

        # Binary constraints (arcs) and starting domains
        self.arcs: List[Arc] = self.build_arcs()
        self.domains: Domains = self.initial_domain_reduction(board)

    def build_arcs(self) -> List[Arc]:
        """
        Create directed arcs (Xi, Xj) for all pairs of distinct cells sharing
        a row, column, or 3x3 subgrid.
        """
        arcs = []
        for cell in self.cells:
            for peer in self.peers[cell]:
                arcs.append((cell, peer))
        return arcs

    def initial_domain_reduction(self, board: Board) -> Domains:
        """
        Initialize domains: singleton {val} for pre-filled cells,
        {1..9} for empty cells.
        """
        domains: Domains = {}
        for cell in self.cells:
            row = cell[0]
            col = cell[1]
            value = board[row][col]

            if value == 0:
                domains[cell] = {1, 2, 3, 4, 5, 6, 7, 8, 9}
            else:
                domains[cell] = {value}
        return domains

    def revise(self, xi: Cell, xj: Cell, domains: Domains) -> bool:
        """
        Revise domain of `xi` against `xj`: remove any value `x` in domains[xi]
        that has no consistent value `y` in domains[xj] (x != y).
        Return True if domains[xi] was modified.
        """
        values_to_remove = []

        for x in domains[xi]:
            # Look for at least one y in xj that is different from x
            found_support = False
            for y in domains[xj]:
                if y != x:
                    found_support = True
                    break

            if not found_support:
                values_to_remove.append(x)

        # Remove after the loop (we must not change a set while looping over it)
        for x in values_to_remove:
            domains[xi].remove(x)

        return len(values_to_remove) > 0

    def enforce_arc_consistency(self, domains: Optional[Domains] = None) -> Tuple[bool, List[str]]:
        """
        Iteratively enforce arc consistency across arcs until no changes remain.
        Return (is_consistent, log_steps) where `is_consistent` is False if any
        domain becomes empty, and `log_steps` records revisions/tree steps.
        """
        if domains is None:
            domains = self.domains

        log_steps: List[str] = []

        # The queue starts with all arcs. We copy the list so self.arcs is unchanged.
        queue: List[Arc] = list(self.arcs)

        while len(queue) > 0:
            arc = queue.pop(0)
            xi = arc[0]
            xj = arc[1]

            old_domain = set(domains[xi])
            changed = self.revise(xi, xj, domains)

            if changed:
                removed_values = sorted(old_domain - domains[xi])
                log_steps.append(
                    "Revise " + str(xi) + " against " + str(xj)
                    + ": removed " + str(removed_values)
                    + ", domain is now " + str(sorted(domains[xi]))
                )

                # If a domain is empty there is no solution
                if len(domains[xi]) == 0:
                    log_steps.append("Domain of " + str(xi) + " is empty -> inconsistent")
                    return False, log_steps

                # xi changed, so every other neighbour xk must be checked again against xi
                for xk in self.peers[xi]:
                    if xk != xj:
                        queue.append((xk, xi))

        return True, log_steps

    def assign_singletons_to_board(self, board: Board, domains: Domains) -> int:
        """
        Assign values for any empty cells whose domain has size 1.
        Return the number of newly assigned cells.
        """
        count = 0
        for cell in self.cells:
            row = cell[0]
            col = cell[1]

            if board[row][col] == 0 and len(domains[cell]) == 1:
                for value in domains[cell]:
                    board[row][col] = value
                count = count + 1
        return count

    def solve_with_arc_consistency_loop(self, board: Board) -> Tuple[bool, Board, List[str]]:
        """
        Repeatedly apply arc consistency and update singleton cells on the grid
        until no further changes can be made.
        Return (solved_or_progressed, updated_board, trace_log).
        """
        new_board = copy_board(board)
        self.domains = self.initial_domain_reduction(new_board)
        trace_log: List[str] = []

        round_number = 1
        while True:
            consistent, steps = self.enforce_arc_consistency(self.domains)
            trace_log.append("--- Arc consistency round " + str(round_number) + " ---")
            for step in steps:
                trace_log.append(step)

            if not consistent:
                trace_log.append("Board is inconsistent, stopping.")
                return False, new_board, trace_log

            assigned = self.assign_singletons_to_board(new_board, self.domains)
            trace_log.append("Cells filled in this round: " + str(assigned))

            if assigned == 0:
                break
            round_number = round_number + 1

        return True, new_board, trace_log


# ---------------------------------------------------------------------------
# Backtracking search
# ---------------------------------------------------------------------------

def backtrack(board: Board) -> bool:
    """
    Fill the board in place. Return True if a full valid solution was found.
    Idea: pick an empty cell, try 1..9, go deeper, undo the move if it fails.
    """
    cell = find_empty_cell(board)
    if cell is None:
        return True  # No empty cells left: solved!

    row = cell[0]
    col = cell[1]

    for value in range(1, 10):
        if is_valid_move(board, row, col, value):
            board[row][col] = value

            if backtrack(board):
                return True

            # This choice led to a dead end, so undo it ("back-track")
            board[row][col] = 0

    return False


def is_solvable(board: Board) -> bool:
    """Use backtracking search to determine whether `board` has a valid solution."""
    solution = solve_backtracking(board)
    return solution is not None


def solve_backtracking(board: Board) -> Optional[Board]:
    """Solve `board` using backtracking search; return solved board or None."""
    if board_has_conflict(board):
        return None

    work_board = copy_board(board)
    if backtrack(work_board):
        return work_board
    return None


# ---------------------------------------------------------------------------
# Puzzle generation
# ---------------------------------------------------------------------------

def fill_random_board(board: Board) -> bool:
    """Same as backtrack(), but tries the digits in random order to get a random full board."""
    cell = find_empty_cell(board)
    if cell is None:
        return True

    row = cell[0]
    col = cell[1]

    digits = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    random.shuffle(digits)  # random is used here: different order -> different board

    for value in digits:
        if is_valid_move(board, row, col, value):
            board[row][col] = value

            if fill_random_board(board):
                return True

            board[row][col] = 0

    return False


def generate_random_puzzle(num_clues: int = 30, difficulty: str = "medium") -> Board:
    """
    Generate a solvable random Sudoku puzzle using backtracking while ensuring
    the resulting board is valid and solvable.

    The difficulty decides how many numbers (clues) stay on the board:
    easy = 40, medium = 32, hard = 25. If the difficulty is not one of these,
    `num_clues` is used instead.
    """
    clues_by_difficulty = {"easy": 40, "medium": 32, "hard": 25}
    if difficulty in clues_by_difficulty:
        num_clues = clues_by_difficulty[difficulty]

    # Step 1: build a complete valid board
    board: Board = []
    for _ in range(9):
        board.append([0] * 9)
    fill_random_board(board)

    # Step 2: erase random cells until only `num_clues` remain.
    # Removing numbers from a solved board always keeps the puzzle solvable.
    all_cells: List[Cell] = []
    for row in range(9):
        for col in range(9):
            all_cells.append((row, col))
    random.shuffle(all_cells)

    cells_to_remove = 81 - num_clues
    for i in range(cells_to_remove):
        row = all_cells[i][0]
        col = all_cells[i][1]
        board[row][col] = 0

    return board