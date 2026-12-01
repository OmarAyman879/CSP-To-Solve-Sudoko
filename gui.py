"""
gui.py
------
GUI for the Sudoku CSP Solver (Mode 1: AI solver visualization, Mode 2: user board
input / interactive play & validation, plus Arc Consistency step/tree display).

Library used:
    tkinter   -> the GUI toolkit that ships with Python (windows, buttons, entries).
    threading -> runs the (possibly slow) backtracking search in the background so
                 the window does not freeze while the AI is thinking.
    queue     -> a safe way for the background thread to hand its answer back.
    time      -> measures how long each solving phase takes (for the report).
"""

import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional, Tuple

from game import SudokuGame, create_empty_board
from algorithm import (
    SudokuCSP,
    board_has_conflict,
    generate_random_puzzle,
    is_solvable,
    solve_backtracking,
    copy_board,
    find_empty_cell,
    is_valid_move,
)


# ---------------------------------------------------------------------------
# Colours and fonts (kept in one place so they are easy to change)
# ---------------------------------------------------------------------------
COLOR_BG_NORMAL = "#ffffff"      # empty / user cells
COLOR_BG_GIVEN = "#e6e6e6"       # pre-filled (locked) cells
COLOR_BG_CONFLICT = "#ff9a9a"    # cell(s) that break a rule
COLOR_BG_FOCUS = "#fff3b0"       # cell that is currently selected
COLOR_TEXT_GIVEN = "#000000"     # black   -> numbers that came with the puzzle
COLOR_TEXT_USER = "#1a4fd6"      # blue    -> numbers typed by the player
COLOR_TEXT_AC = "#8a2be2"        # purple  -> numbers found by Arc Consistency
COLOR_TEXT_BT = "#0a8a2a"        # green   -> numbers found by Backtracking
CELL_FONT = ("Helvetica", 20, "bold")

# How long (milliseconds) to wait between two cells while animating the solver.
ANIMATION_DELAY_MS = 25

# A single animation step: (row, col, value, kind) where kind is "ac" or "bt".
Step = Tuple[int, int, int, str]

# A hard puzzle can need millions of backtracking steps. Only the first MAX_TRACE_LINES lines
# of the backtracking tree are written down; the counters keep counting every step.
MAX_TRACE_LINES = 3000
# Indentation stops growing after this depth so the tree lines do not become too wide.
MAX_INDENT_DEPTH = 20


def solve_backtracking_with_trace(board) -> Tuple[Optional[list], List[str], Dict[str, int]]:
    """
    Backtracking search that ALSO records its search tree (which digit was tried in which
    cell, and where it hit a dead end). It follows the same idea as backtrack() in
    algorithm.py: first empty cell, digits 1..9, undo on failure.
    Return (solution_or_None, tree_lines, stats). stats has "placements" (digits tried),
    "backtracks" (digits undone) and "truncated" (1 if the tree was cut at MAX_TRACE_LINES).
    """
    stats: Dict[str, int] = {"placements": 0, "backtracks": 0, "truncated": 0}
    tree: List[str] = []

    # A board that already breaks a rule cannot be solved (same check as solve_backtracking).
    if board_has_conflict(board):
        tree.append("The board already breaks a rule, so there is nothing to search.")
        return None, tree, stats

    work_board = copy_board(board)

    def log(text: str) -> None:
        """Add one line to the tree (until the limit is reached)."""
        if len(tree) < MAX_TRACE_LINES:
            tree.append(text)
        else:
            stats["truncated"] = 1

    def search(depth: int) -> bool:
        """Same recursion as backtrack(): one level of the tree per filled cell."""
        cell = find_empty_cell(work_board)
        if cell is None:
            return True                      # no empty cell left: solved

        row = cell[0]
        col = cell[1]
        indent = "   " * min(depth, MAX_INDENT_DEPTH)
        name = "(" + str(row + 1) + "," + str(col + 1) + ")"   # shown 1-based like the GUI

        for value in range(1, 10):
            if is_valid_move(work_board, row, col, value):
                work_board[row][col] = value
                stats["placements"] += 1
                log(indent + "|-- cell " + name + " = " + str(value) + "   [depth " + str(depth + 1) + "]")

                if search(depth + 1):
                    return True

                work_board[row][col] = 0     # undo: this digit led to a dead end
                stats["backtracks"] += 1

        # Every digit failed here (or none was legal): go back to the previous cell.
        log(indent + "`-- dead end at cell " + name + " -> backtrack")
        return False

    if search(0):
        return work_board, tree, stats
    return None, tree, stats


class SudokuGUI:
    """GUI controller for interacting with SudokuGame and CSP/Backtracking solvers."""

    def __init__(self, game: Optional[SudokuGame] = None) -> None:
        """Initialize window/widgets, mode selector (Mode 1 / Mode 2), and state."""
        # If the caller did not give us a game, start with a fresh one.
        started_without_game = game is None
        self.game: SudokuGame = game if game is not None else SudokuGame()

        # --- State ---------------------------------------------------------
        self.mode: int = 1
        self.solving: bool = False                       # True while the AI is working
        # Remembers WHO filled each non-given cell: "user", "ac" or "bt" (used for colours).
        self.cell_kind: Dict[Tuple[int, int], str] = {}
        self.result_queue: "queue.Queue" = queue.Queue()  # backtracking thread -> GUI
        self.timing: Dict[str, float] = {}                # seconds for each solver phase
        self.last_trace_text: str = ""                    # last Arc Consistency tree as plain text
        self.last_bt_text: str = ""                       # last Backtracking tree as plain text

        # --- Window --------------------------------------------------------
        self.root = tk.Tk()
        self.root.title("Sudoku CSP Solver")
        self.root.resizable(False, False)

        self.mode_var = tk.IntVar(value=1)
        self.difficulty_var = tk.StringVar(value="medium")
        self.status_var = tk.StringVar(value="Welcome!")

        self.cell_vars: List[List[tk.StringVar]] = []
        self.cell_entries: List[List[tk.Entry]] = []
        self.buttons: List[ttk.Widget] = []

        self._build_widgets()

        # Start in Mode 1 (AI demo). Only generate a puzzle if we were not given one.
        self._update_mode_widgets()
        if started_without_game:
            self.generate_puzzle(self.difficulty_var.get())
        else:
            self._refresh_grid()

    # ------------------------------------------------------------------
    # Building the window
    # ------------------------------------------------------------------

    def _build_widgets(self) -> None:
        """Create the grid on the left and the control panel + trace window on the right."""
        main_frame = tk.Frame(self.root, padx=10, pady=10)
        main_frame.pack()

        # ---------- Left side: the 9x9 grid ----------
        # The frame is black and the cells are separated by small gaps,
        # so the gaps look like grid lines (thicker between 3x3 boxes).
        grid_frame = tk.Frame(main_frame, bg="black", padx=2, pady=2)
        grid_frame.grid(row=0, column=0, padx=(0, 15), sticky="n")

        for row in range(9):
            var_row = []
            entry_row = []
            for col in range(9):
                var = tk.StringVar(value="")
                entry = tk.Entry(
                    grid_frame, textvariable=var, width=2, justify="center",
                    font=CELL_FONT, bd=0, relief="flat", highlightthickness=0,
                    bg=COLOR_BG_NORMAL, disabledbackground=COLOR_BG_NORMAL,
                    insertwidth=0,
                )
                # Thick gap before columns/rows 3 and 6, thin gap elsewhere.
                pad_left = 3 if (col % 3 == 0 and col > 0) else 1
                pad_top = 3 if (row % 3 == 0 and row > 0) else 1
                entry.grid(row=row, column=col, padx=(pad_left, 0), pady=(pad_top, 0),
                           ipady=6)

                # We take over the keyboard: Python decides what each key does.
                entry.bind("<KeyPress>", lambda e, r=row, c=col: self._on_key(e, r, c))
                entry.bind("<FocusIn>", lambda e, r=row, c=col: self._on_focus(r, c))
                entry.bind("<FocusOut>", lambda e, r=row, c=col: self._color_cell(r, c))

                var_row.append(var)
                entry_row.append(entry)
            self.cell_vars.append(var_row)
            self.cell_entries.append(entry_row)

        # ---------- Right side: controls ----------
        side = tk.Frame(main_frame)
        side.grid(row=0, column=1, sticky="n")

        # Mode selector
        self.mode_box = ttk.LabelFrame(side, text="Mode")
        self.mode_box.pack(fill="x", pady=(0, 8))
        ttk.Radiobutton(self.mode_box, text="Mode 1: AI solves a random puzzle",
                        variable=self.mode_var, value=1,
                        command=lambda: self.set_mode(self.mode_var.get())).pack(anchor="w", padx=6, pady=2)
        ttk.Radiobutton(self.mode_box, text="Mode 2: I enter the puzzle / play",
                        variable=self.mode_var, value=2,
                        command=lambda: self.set_mode(self.mode_var.get())).pack(anchor="w", padx=6, pady=2)

        # Mode 1 controls: difficulty + new puzzle
        self.mode1_box = ttk.LabelFrame(side, text="Puzzle generator")
        self.mode1_box.pack(fill="x", pady=(0, 8))
        ttk.Label(self.mode1_box, text="Difficulty:").grid(row=0, column=0, padx=6, pady=4)
        self.difficulty_box = ttk.Combobox(self.mode1_box, textvariable=self.difficulty_var,
                                           values=["easy", "medium", "hard"],
                                           state="readonly", width=10)
        self.difficulty_box.grid(row=0, column=1, padx=6, pady=4)
        self.new_button = ttk.Button(self.mode1_box, text="New random puzzle",
                                     command=lambda: self.generate_puzzle(self.difficulty_var.get()))
        self.new_button.grid(row=1, column=0, columnspan=2, padx=6, pady=4, sticky="ew")

        # Mode 2 controls: validate + lock the typed puzzle
        self.mode2_box = ttk.LabelFrame(side, text="Your puzzle")
        self.validate_button = ttk.Button(self.mode2_box, text="Validate & lock puzzle",
                                          command=self.validate_and_read_board)
        self.validate_button.pack(fill="x", padx=6, pady=4)
        ttk.Label(self.mode2_box, text="Click a cell, type 1-9 (0/Backspace clears).\n"
                                       "Wrong numbers are rejected and shown in red.",
                  justify="left").pack(padx=6, pady=(0, 4))

        # Solver controls (both modes)
        solver_box = ttk.LabelFrame(side, text="AI solver")
        solver_box.pack(fill="x", pady=(0, 8))
        self.ac_button = ttk.Button(solver_box, text="Run Arc Consistency",
                                    command=self.run_arc_consistency_step)
        self.ac_button.pack(fill="x", padx=6, pady=3)
        self.solve_button = ttk.Button(solver_box, text="Solve (Arc Consistency + Backtracking)",
                                       command=self.run_ai_solver)
        self.solve_button.pack(fill="x", padx=6, pady=3)
        self.clear_button = ttk.Button(solver_box, text="Clear board", command=self.clear_board)
        self.clear_button.pack(fill="x", padx=6, pady=3)
        self.save_button = ttk.Button(solver_box, text="Save trees (.txt)", command=self.save_trace)
        self.save_button.pack(fill="x", padx=6, pady=3)

        # Buttons that must be disabled while the AI is working
        self.buttons = [self.new_button, self.validate_button, self.ac_button,
                        self.solve_button, self.clear_button]

        # Legend (what the colours mean)
        legend = ttk.LabelFrame(side, text="Colours")
        legend.pack(fill="x", pady=(0, 8))
        for text, colour in [("Given number", COLOR_TEXT_GIVEN), ("Typed by you", COLOR_TEXT_USER),
                             ("Found by Arc Consistency", COLOR_TEXT_AC),
                             ("Found by Backtracking", COLOR_TEXT_BT)]:
            tk.Label(legend, text="\u25a0 " + text, fg=colour, anchor="w").pack(fill="x", padx=6)

        # ---------- Bottom: arc consistency trace + status ----------
        # Two tabs: the Arc Consistency tree and the Backtracking tree.
        self.trace_notebook = ttk.Notebook(main_frame)
        self.trace_notebook.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.trace_text = self._make_trace_tab("Arc Consistency tree (rounds -> revisions)")
        self.trace_text.tag_configure("round", font=("Courier", 9, "bold"), foreground="#8a2be2")
        self.bt_text = self._make_trace_tab("Backtracking tree (digits tried, dead ends)")

        tk.Label(main_frame, textvariable=self.status_var, anchor="w", justify="left",
                 relief="sunken", padx=6, pady=3).grid(row=2, column=0, columnspan=2,
                                                       sticky="ew", pady=(8, 0))

    def _make_trace_tab(self, title: str) -> tk.Text:
        """Add a tab with a read-only Text widget (and scrollbars) to the trace notebook."""
        frame = ttk.Frame(self.trace_notebook)
        self.trace_notebook.add(frame, text=title)
        text = tk.Text(frame, height=10, width=95, wrap="none", font=("Courier", 9), state="disabled")
        scroll_y = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        scroll_x = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        text.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        return text

    def _update_mode_widgets(self) -> None:
        """Show only the controls that belong to the current mode."""
        # Both boxes are packed right after the mode selector so the layout order stays the same.
        if self.mode == 1:
            self.mode2_box.pack_forget()
            self.mode1_box.pack(fill="x", pady=(0, 8), after=self.mode_box)
        else:
            self.mode1_box.pack_forget()
            self.mode2_box.pack(fill="x", pady=(0, 8), after=self.mode_box)

    # ------------------------------------------------------------------
    # Public actions (buttons)
    # ------------------------------------------------------------------

    def set_mode(self, mode: int) -> None:
        """Switch between Mode 1 (AI solving visualization) and Mode 2 (user input/solve)."""
        if self.solving:
            # Do not allow switching while the AI is busy; put the radio button back.
            self.mode_var.set(self.mode)
            return

        self.mode = mode
        self.mode_var.set(mode)
        self._update_mode_widgets()

        if mode == 1:
            # Mode 1 starts with a ready-made random puzzle for the AI.
            self.generate_puzzle(self.difficulty_var.get())
        else:
            # Mode 2 starts with an empty board that the user fills in.
            self.clear_board()
            self._set_status("Mode 2: type your puzzle, then press 'Validate & lock puzzle'.")

    def clear_board(self) -> None:
        """Reset the GUI and underlying game to an empty 9x9 board."""
        if self.solving:
            return
        self.game.reset(create_empty_board())
        self.cell_kind.clear()
        self.timing.clear()
        self._clear_trace()
        self._refresh_grid()
        self._set_status("Board cleared.")

    def generate_puzzle(self, difficulty: str = "medium") -> None:
        """Generate a new solvable random puzzle and refresh the grid."""
        if self.solving:
            return
        puzzle = generate_random_puzzle(difficulty=difficulty)
        self.game.reset(puzzle)           # every number of the puzzle becomes a locked "given"
        self.cell_kind.clear()
        self.timing.clear()
        self._clear_trace()
        self._refresh_grid()
        clues = 81 - sum(row.count(0) for row in puzzle)
        self._set_status("New " + difficulty + " puzzle generated (" + str(clues) + " clues). "
                         "Press 'Solve' to watch the AI.")

    def validate_and_read_board(self, lock: bool = True) -> bool:
        """
        Read user-entered values from the grid and validate constraints/solvability.

        The game object always holds the grid (every key press is stored in it), so
        "reading" means taking a copy of it. If `lock` is True and the puzzle is valid,
        all numbers become locked given cells.
        """
        board = self.game.clone_board()

        # An empty board has nothing to validate.
        if all(value == 0 for row in board for value in row):
            messagebox.showwarning("Empty board", "Please enter some numbers first.")
            return False

        # Rule check: two equal numbers in a row / column / box.
        if board_has_conflict(board):
            messagebox.showerror("Invalid puzzle", "Two equal numbers break a Sudoku rule.")
            self._set_status("Invalid puzzle: constraint violation.")
            return False

        # Solvability check: uses Backtracking (required by the assignment).
        self._set_status("Checking that the puzzle is solvable...")
        self.root.update_idletasks()
        if not is_solvable(board):
            messagebox.showerror("Unsolvable puzzle", "This puzzle has no solution.")
            self._set_status("Puzzle is valid by the rules but has no solution.")
            return False

        if lock:
            self.game.reset(board)        # numbers become fixed cells
            self.cell_kind.clear()
            self._refresh_grid()
            self._set_status("Puzzle is valid and solvable. Numbers are locked: "
                             "play it yourself or press 'Solve'.")
        else:
            self._set_status("Board is valid and solvable.")
        return True

    def run_arc_consistency_step(self) -> None:
        """Run arc consistency / singleton updates and display step trace / tree info."""
        if self.solving:
            return
        if not self.validate_and_read_board(lock=False):
            return

        board = self.game.clone_board()
        csp = SudokuCSP(board)

        start = time.perf_counter()
        consistent, new_board, trace = csp.solve_with_arc_consistency_loop(board)
        elapsed = time.perf_counter() - start
        self.timing["ac"] = elapsed
        self._show_trace(trace)

        if not consistent:
            messagebox.showerror("Inconsistent", "Arc consistency emptied a domain: no solution.")
            self._set_status("Arc consistency found the board inconsistent.")
            return

        # Copy the newly found numbers into the game (they are marked as "ac").
        filled = 0
        for row in range(9):
            for col in range(9):
                if board[row][col] == 0 and new_board[row][col] != 0:
                    self.game.board[row][col] = new_board[row][col]
                    self.cell_kind[(row, col)] = "ac"
                    filled += 1
        self._refresh_grid()

        remaining = sum(row.count(0) for row in self.game.board)
        self._set_status("Arc consistency filled " + str(filled) + " cells in "
                         + self._fmt(elapsed) + ". Empty cells left: " + str(remaining) + ".")

    def run_ai_solver(self) -> None:
        """Solve the board using CSP arc consistency + backtracking and animate/display steps."""
        if self.solving:
            return
        if not self.validate_and_read_board(lock=False):
            return

        board = self.game.clone_board()
        csp = SudokuCSP(board)

        # ---- Phase 1: Arc Consistency (fast, done right away) ----
        start = time.perf_counter()
        consistent, ac_board, trace = csp.solve_with_arc_consistency_loop(board)
        self.timing = {"ac": time.perf_counter() - start}
        self._show_trace(trace)

        if not consistent:
            messagebox.showerror("Inconsistent", "Arc consistency emptied a domain: no solution.")
            self._set_status("Arc consistency found the board inconsistent.")
            return

        # Cells that Arc Consistency solved become animation steps.
        steps: List[Step] = []
        for row in range(9):
            for col in range(9):
                if board[row][col] == 0 and ac_board[row][col] != 0:
                    steps.append((row, col, ac_board[row][col], "ac"))

        self._set_busy(True)
        self._set_status("Arc consistency filled " + str(len(steps)) + " cells in "
                         + self._fmt(self.timing["ac"]) + ". Animating...")

        # Animate phase 1, then continue with phase 2 (backtracking).
        self._animate(steps, lambda: self._start_backtracking(ac_board))

    # ------------------------------------------------------------------
    # Backtracking phase (runs in a background thread)
    # ------------------------------------------------------------------

    def _start_backtracking(self, ac_board) -> None:
        """Phase 2: if Arc Consistency did not finish the puzzle, finish it with backtracking."""
        if self.game.find_empty_cell() is None:
            self.timing["bt"] = 0.0
            self._finish_solving()
            return

        self._set_status("Arc consistency alone could not finish. Running backtracking search...")

        def worker() -> None:
            start = time.perf_counter()
            # Same search as solve_backtracking, but it also records the search tree.
            solution, tree, stats = solve_backtracking_with_trace(ac_board)
            self.result_queue.put((solution, time.perf_counter() - start, tree, stats))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self._poll_backtracking)

    def _poll_backtracking(self) -> None:
        """Check (without blocking) whether the background thread has an answer yet."""
        try:
            solution, elapsed, tree, stats = self.result_queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll_backtracking)   # not ready, look again soon
            return

        self.timing["bt"] = elapsed
        self._show_backtracking_trace(tree, stats)
        if solution is None:
            messagebox.showerror("No solution", "Backtracking could not solve this board.")
            self._set_status("Backtracking found no solution.")
            self._set_busy(False)
            return

        # Animate the cells that backtracking filled in.
        steps: List[Step] = []
        for row in range(9):
            for col in range(9):
                if self.game.board[row][col] == 0:
                    steps.append((row, col, solution[row][col], "bt"))
        self._animate(steps, self._finish_solving)

    def _finish_solving(self) -> None:
        """Show the final timings and re-enable the buttons."""
        ac_time = self.timing.get("ac", 0.0)
        bt_time = self.timing.get("bt", 0.0)
        self._set_status("Solved!  Arc consistency: " + self._fmt(ac_time)
                         + "  |  Backtracking: " + self._fmt(bt_time)
                         + "  |  Total: " + self._fmt(ac_time + bt_time))
        self._set_busy(False)

    def _animate(self, steps: List[Step], on_done) -> None:
        """Place the given steps on the board one by one, then call `on_done()`."""
        def place(index: int) -> None:
            if index >= len(steps):
                on_done()
                return
            row, col, value, kind = steps[index]
            self.game.board[row][col] = value
            self.cell_kind[(row, col)] = kind
            self._color_cell(row, col)
            self._set_cell_text(row, col)
            self.root.after(ANIMATION_DELAY_MS, lambda: place(index + 1))

        place(0)

    # ------------------------------------------------------------------
    # Keyboard handling (the interactive / bonus part)
    # ------------------------------------------------------------------

    def _on_key(self, event, row: int, col: int):
        """Handle a key press on cell (row, col). Returning "break" stops Tk typing the key itself."""
        key = event.keysym

        # Let Tab move focus normally.
        if key in ("Tab", "ISO_Left_Tab"):
            return None

        # Arrow keys move between cells.
        moves = {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}
        if key in moves:
            new_row = min(8, max(0, row + moves[key][0]))
            new_col = min(8, max(0, col + moves[key][1]))
            self.cell_entries[new_row][new_col].focus_set()
            return "break"

        # Typing is only allowed in Mode 2 and while the AI is not working.
        if self.mode != 2 or self.solving:
            return "break"

        if event.char in "123456789" and event.char != "":
            self._handle_user_value(row, col, int(event.char))
        elif key in ("BackSpace", "Delete", "space") or event.char == "0":
            self._handle_user_value(row, col, 0)
        return "break"

    def _handle_user_value(self, row: int, col: int, value: int) -> None:
        """Try to place `value` in the cell and tell the user if it breaks a rule."""
        if self.game.is_fixed_cell(row, col):
            self._set_status("Cell (" + str(row + 1) + ", " + str(col + 1) + ") is a given number and is locked.")
            return

        if self.game.set_cell(row, col, value):
            if value == 0:
                self.cell_kind.pop((row, col), None)
            else:
                self.cell_kind[(row, col)] = "user"
            self._set_cell_text(row, col)
            self._color_cell(row, col)
            self._set_status("Placed." if value else "Cleared.")
            if self.game.is_board_complete():
                self._set_status("Congratulations, the board is complete and correct!")
                messagebox.showinfo("Solved", "Congratulations, the board is complete and correct!")
        else:
            # Rule violated: show which cells clash with the typed number.
            clashes = [peer for peer in self.game.get_peers(row, col)
                       if self.game.board[peer[0]][peer[1]] == value]
            self._set_status("Invalid: " + str(value) + " already appears in the same row, column or box "
                             "of cell (" + str(row + 1) + ", " + str(col + 1) + ").")
            self._flash_conflict([(row, col)] + clashes)

    def _flash_conflict(self, cells: List[Tuple[int, int]]) -> None:
        """Paint the given cells red for a moment, then restore their normal colours."""
        for row, col in cells:
            self.cell_entries[row][col].configure(bg=COLOR_BG_CONFLICT)

        def restore() -> None:
            for row, col in cells:
                self._color_cell(row, col)

        self.root.after(900, restore)

    def _on_focus(self, row: int, col: int) -> None:
        """Highlight the selected cell."""
        self.cell_entries[row][col].configure(bg=COLOR_BG_FOCUS)

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _set_cell_text(self, row: int, col: int) -> None:
        """Copy the number stored in the game to the cell's text box."""
        value = self.game.board[row][col]
        self.cell_vars[row][col].set(str(value) if value != 0 else "")

    def _color_cell(self, row: int, col: int) -> None:
        """Set the text/background colour of a cell from who filled it."""
        entry = self.cell_entries[row][col]
        if self.game.is_fixed_cell(row, col):
            entry.configure(bg=COLOR_BG_GIVEN, fg=COLOR_TEXT_GIVEN, disabledforeground=COLOR_TEXT_GIVEN)
            return

        kind = self.cell_kind.get((row, col), "user")
        text_colour = {"user": COLOR_TEXT_USER, "ac": COLOR_TEXT_AC, "bt": COLOR_TEXT_BT}[kind]
        entry.configure(bg=COLOR_BG_NORMAL, fg=text_colour, disabledforeground=text_colour)

    def _refresh_grid(self) -> None:
        """Redraw all 81 cells from the game state."""
        for row in range(9):
            for col in range(9):
                self._set_cell_text(row, col)
                self._color_cell(row, col)

    def _set_status(self, text: str) -> None:
        """Show a message in the status bar."""
        self.status_var.set(text)

    def _set_busy(self, busy: bool) -> None:
        """Disable/enable the buttons while the AI works."""
        self.solving = busy
        state = "disabled" if busy else "normal"
        for button in self.buttons:
            button.configure(state=state)
        self.difficulty_box.configure(state="disabled" if busy else "readonly")

    @staticmethod
    def _fmt(seconds: float) -> str:
        """Format a time in seconds as milliseconds or seconds."""
        if seconds < 1:
            return str(round(seconds * 1000, 2)) + " ms"
        return str(round(seconds, 3)) + " s"

    # ------------------------------------------------------------------
    # Arc Consistency trace window
    # ------------------------------------------------------------------

    def _clear_trace(self) -> None:
        """Empty both trace windows (Arc Consistency tree and Backtracking tree)."""
        for widget in (self.trace_text, self.bt_text):
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.configure(state="disabled")
        self.last_trace_text = ""
        self.last_bt_text = ""

    def _show_trace(self, trace: List[str]) -> None:
        """
        Display the log of the arc consistency run as a small tree:
        each round is a parent node, the revisions and the filled-cell count are its children.
        """
        self.trace_text.configure(state="normal")
        self.trace_text.delete("1.0", "end")
        tree_lines: List[str] = []          # the same tree as plain text (for printing / saving)
        for line in trace:
            if line.startswith("---"):
                text = line.strip("- ").strip()
                self.trace_text.insert("end", text + "\n", "round")
            elif line.startswith("Revise"):
                text = "   |-- " + line
                self.trace_text.insert("end", text + "\n")
            else:
                text = "   `-- " + line
                self.trace_text.insert("end", text + "\n")
            tree_lines.append(text)
        self.trace_text.configure(state="disabled")

        # Keep the plain-text tree and also print it in the terminal.
        self.last_trace_text = "\n".join(tree_lines)
        print("\n===== Arc Consistency tree =====")
        print(self.last_trace_text)
        print("================================\n")

    def _show_backtracking_trace(self, tree: List[str], stats: dict) -> None:
        """
        Display the backtracking search tree: one line per digit tried (indented by depth)
        and one line for every dead end. Also print it in the terminal and keep it for saving.
        """
        summary = ("Digits tried: " + str(stats["placements"]) + "   |   Backtracks (undone digits): "
                   + str(stats["backtracks"]))
        lines = [summary] + tree
        if stats["truncated"]:
            lines.append("... tree cut after " + str(len(tree)) + " lines (the search kept going; "
                         "the counters above include every step).")

        self.bt_text.configure(state="normal")
        self.bt_text.delete("1.0", "end")
        self.bt_text.insert("end", "\n".join(lines) + "\n")
        self.bt_text.configure(state="disabled")
        self.trace_notebook.select(1)        # jump to the Backtracking tab

        self.last_bt_text = "\n".join(lines)
        print("\n===== Backtracking tree =====")
        print(self.last_bt_text)
        print("=============================\n")

    def save_trace(self) -> None:
        """Save the last Arc Consistency tree and Backtracking tree to a .txt file chosen by the user."""
        if not self.last_trace_text and not self.last_bt_text:
            messagebox.showinfo("No trace", "Run Arc Consistency or Solve first, then save the trees.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            filetypes=[("Text file", "*.txt")],
                                            initialfile="sudoku_trees.txt")
        if path:
            with open(path, "w", encoding="utf-8") as file:
                if self.last_trace_text:
                    file.write("===== Arc Consistency tree =====\n" + self.last_trace_text + "\n\n")
                if self.last_bt_text:
                    file.write("===== Backtracking tree =====\n" + self.last_bt_text + "\n")
            self._set_status("Trees saved to " + path)

    # ------------------------------------------------------------------

    def run(self) -> None:
        """Start the GUI main event loop."""
        self.root.mainloop()


if __name__ == "__main__":
    app = SudokuGUI()
    app.run()
