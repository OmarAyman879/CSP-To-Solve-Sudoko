# Sudoku Solver using Constraint Satisfaction Problem (CSP)

A Python implementation of a **9x9 Sudoku Solver and Interactive Game** modeled as a **Constraint Satisfaction Problem (CSP)** using **Arc Consistency (AC-3)** and **Backtracking Search**.

---

## Project Structure

```text
├── game.py          # Core 9x9 Sudoku board representation, rules, and constraint checks
├── algorithm.py     # CSP formulation, Arc Consistency, Backtracking solver, and puzzle generator
├── gui.py           # Graphical User Interface for Mode 1 (AI Solver) & Mode 2 (User Input/Play)
└── README.md        # Project documentation and setup instructions
```

---

## Requirements & Features

### 1. Game Modes (`gui.py`)
* **Mode 1 — AI Solver Visualization:** Generates a random solvable Sudoku puzzle and visually demonstrates the AI agent solving the board step-by-step using Arc Consistency and Backtracking.
* **Mode 2 — Custom Board Input & Interactive Play:** Starts with an empty 9x9 board allowing the user to input custom puzzles (with real-time constraint checking and solvability validation) or play interactively before letting the AI agent solve it.

### 2. Algorithms (`algorithm.py`)
* **Backtracking Search:**
  * Validates whether a user-entered board configuration is solvable.
  * Generates valid, solvable random puzzles across different difficulty levels (`easy`, `medium`, `hard`).
  * Completes puzzles when Arc Consistency alone reaches a fixed point without filling every cell.
* **Arc Consistency (AC-3):**
  * **Variables:** Each of the 81 cells $(r, c)$ in the 9x9 grid.
  * **Domains:** $\{1, 2, \dots, 9\}$ for empty cells, and singleton sets $\{v\}$ for pre-filled cells.
  * **Arcs:** Directed binary constraints $(X_i, X_j)$ between all pairs of cells sharing the same row, column, or $3 \times 3$ subgrid.
  * **Iterative Reduction:** Revises domains across all arcs until convergence, assigns singleton domains to the grid, and repeats until no further reductions can be made.

---

## Getting Started

### Prerequisites
* **Python 3.8+**
* Standard library modules (`tkinter`, `typing`, `collections`, `random`, `copy`, `time`) — no external dependencies required.

### Running the Application
1. Ensure `game.py`, `algorithm.py`, and `gui.py` are in the same directory.
2. Launch the GUI:
   ```bash
   python gui.py
   ```

---

## Implementation Checklist

- [ ] **`game.py`**: Implement board initialization/reset, row/column/$3\times 3$ box constraint validation, fixed-cell tracking, and peer lookups.
- [ ] **`algorithm.py`**: Implement CSP domain initialization, binary arc construction, `revise()`, iterative Arc Consistency with step logging, Backtracking search, and random puzzle generation.
- [ ] **`gui.py`**: Build the 9x9 grid UI, Mode 1 / Mode 2 controls, real-time input validation, and Arc Consistency step/tree display.
- [ ] **Report & Benchmarks**: Record sample runs, Arc Consistency trace trees, and runtime comparisons across `easy`, `medium`, and `hard` boards.