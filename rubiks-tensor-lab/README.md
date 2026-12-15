# Rubik's Tensor Lab

A single-page research and planning workbench for Rubik's cube algorithms.

- **Lab**: parse Singmaster notation (faces, wide `r`/`Rw`, slices `M E S`, rotations `x y z`, `( )n` repeats, `[A,B]` commutators, `[A:B]` conjugates), then invert, mirror or simplify.
- **Sequencer**: step through every move on an isometric cube, with a per-step displacement trace.
- **Tensor**: the 54×54 sticker permutation matrix, order (LCM of cycle lengths), and corner/edge cycles with twist/flip markers.
- **Notebook and planner** (self): private saved algorithms with notes, and a Question → Experiment → Verified → Shared board.
- **Community**: a shared library of published algorithms (needs the claude.ai artifact runtime; falls back to browser storage elsewhere).

Open `index.html` in a browser. No build step.

Model: each sticker is a 3D position plus outward normal; a move rotates one layer 90° about its axis, which yields a permutation of 54 indices. Mirror moves are derived geometrically by reflecting every sticker through the left–right plane.
