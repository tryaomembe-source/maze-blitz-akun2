# 64-Maze Blitz — bit-parallel bidirectional solver

[![make.fun · u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/tryaomembe-source/maze-blitz-akun2/rank.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/tryaomembe-source/maze-blitz-akun2/reward.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)

Reads a batch of grid mazes from the single file in the input directory
(`MAKEFUN_INPUT_DIR`, falling back to `/input`) and writes one answer per
maze to the matching `.out` file in the output directory
(`MAKEFUN_OUTPUT_DIR`, falling back to `/output`): the fewest
4-directional steps from `S` to `E`, or `-1` when the exit is unreachable.

## How it works

The grid bytes are used exactly as they arrive. Each row ends with a
newline, so that newline column doubles as a wall separator and the flat
stride of the grid is `C + 1` — no padding pass and no wrap-around from
one row into the next. Translating the bytes to `0`/`1` characters and
parsing them with `int(..., 2)` turns the whole maze into a single big
integer whose bits mark the open cells. A breadth-first frontier is then
just another integer, and expanding it by one layer is four shifts plus
a couple of ANDs, all executed by CPython's C big-integer code instead
of a Python loop over individual cells.

The search runs from both ends at once, expanding one full layer from
the start side and then one from the exit side. Keeping the two depths
balanced makes the meeting test exact: when a fresh layer from one side
touches cells the other side has already reached, the sum of the two
depths is the shortest distance. A side that gets boxed into a small
pocket exhausts itself within a few layers, so unreachable mazes are
rejected without exploring the rest of the grid.

Bit-parallel layers are wasted on long one-cell-wide corridors, where
the frontier stays at a cell or two for thousands of layers. If the
frontier is still tiny after sixty layers, the search hands its
frontiers, depths and visited sets over to a plain flat bidirectional
BFS over a padded bytearray, which walks corridors cell by cell. Very
small mazes go straight to that flat search, since building the bitmask
would cost more than searching.

## Verification

- All three public examples reproduce their reference outputs exactly,
  including the 40-maze practice batch.
- 3,000 randomized mazes (sizes 2–30, wall densities 0–50%) match a
  plain deque BFS oracle, as do serpentine corridors up to 120×120
  whose shortest paths run to thousands of steps and which exercise the
  corridor hand-over.
