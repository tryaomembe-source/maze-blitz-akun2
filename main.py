"""64-Maze Blitz solver (Akun 2).

For every maze in the batch we need the fewest 4-directional steps from
'S' to 'E', or -1 when the exit cannot be reached.

Method
------
The grid bytes are used exactly as they arrive: each row is followed by a
newline, so the newline column acts as a wall separator and the flat
stride is C + 1.  Translating the bytes to '0'/'1' characters and parsing
them with int(..., 2) turns the whole maze into one big integer whose
bits mark the open cells, most-significant bit first.  A breadth-first
frontier is then just another integer, and expanding it one layer is
four shifts plus a couple of ANDs -- all done by CPython's C big-int
code instead of a Python loop over cells.

The search runs from both ends at once, expanding one full layer from
the start side and then one from the exit side.  Keeping the two depths
balanced is what makes the meeting test exact: when a fresh layer from
one side touches cells the other side has already reached, the sum of
the two depths is the shortest distance.

Bit-parallel layers are wasted on long one-cell-wide corridors, where
the frontier stays at a cell or two for thousands of layers.  If the
frontier is still tiny after sixty layers the search hands over to a
plain flat bidirectional BFS that continues from the same frontiers and
visited sets, which walks corridors cell by cell instead.  Very small
mazes go straight to that flat search, since building the bitmask would
cost more than the search itself.
"""

import os

# '.' 'S' 'E' are open ('1'); '#' and the row-ending newline are walls.
_OPEN_TABLE = bytes.maketrans(b".#SE\n", b"10110")
_WALL_TABLE = bytes.maketrans(b"\n", b"#")


def _flat_bidirectional(rows, cols, grid, front_a=None, front_b=None,
                        depth_a=0, depth_b=0, seen_a=0, seen_b=0):
    """Bidirectional BFS over a padded bytearray grid.

    Cells reached from the start are marked 'a', cells reached from the
    exit 'b'.  When called after the bit-parallel phase, the visited
    bitmasks are painted into the grid first and the search continues
    from the frontiers and depths it is handed.
    """
    stride = cols + 1
    cells = bytearray(b"#" * stride
                      + grid.translate(_WALL_TABLE)
                      + b"#" * stride)
    if front_a is None:
        start = cells.find(83)  # 'S'
        exit_ = cells.find(69)  # 'E'
        cells[start] = 97       # 'a'
        cells[exit_] = 98       # 'b'
        front_a = [start]
        front_b = [exit_]
    else:
        size = len(grid)
        bits = seen_a
        while bits:
            low = bits & -bits
            cells[size - low.bit_length() + stride] = 97
            bits ^= low
        bits = seen_b
        while bits:
            low = bits & -bits
            cells[size - low.bit_length() + stride] = 98
            bits ^= low

    while front_a and front_b:
        nxt = []
        append = nxt.append
        for pos in front_a:
            q = pos - 1
            c = cells[q]
            if c == 98:
                return depth_a + depth_b + 1
            if c != 35 and c != 97:
                cells[q] = 97
                append(q)
            q = pos + 1
            c = cells[q]
            if c == 98:
                return depth_a + depth_b + 1
            if c != 35 and c != 97:
                cells[q] = 97
                append(q)
            q = pos - stride
            c = cells[q]
            if c == 98:
                return depth_a + depth_b + 1
            if c != 35 and c != 97:
                cells[q] = 97
                append(q)
            q = pos + stride
            c = cells[q]
            if c == 98:
                return depth_a + depth_b + 1
            if c != 35 and c != 97:
                cells[q] = 97
                append(q)
        depth_a += 1
        front_a = nxt
        if not front_a:
            break
        nxt = []
        append = nxt.append
        for pos in front_b:
            q = pos - 1
            c = cells[q]
            if c == 97:
                return depth_a + depth_b + 1
            if c != 35 and c != 98:
                cells[q] = 98
                append(q)
            q = pos + 1
            c = cells[q]
            if c == 97:
                return depth_a + depth_b + 1
            if c != 35 and c != 98:
                cells[q] = 98
                append(q)
            q = pos - stride
            c = cells[q]
            if c == 97:
                return depth_a + depth_b + 1
            if c != 35 and c != 98:
                cells[q] = 98
                append(q)
            q = pos + stride
            c = cells[q]
            if c == 97:
                return depth_a + depth_b + 1
            if c != 35 and c != 98:
                cells[q] = 98
                append(q)
        depth_b += 1
        front_b = nxt
    return -1


def _solve_one(rows, cols, grid):
    if rows * cols <= 256:
        return _flat_bidirectional(rows, cols, grid)
    stride = cols + 1
    size = len(grid)
    open_mask = int(grid.translate(_OPEN_TABLE), 2)
    start = grid.find(83)
    exit_ = grid.find(69)
    front_a = 1 << (size - 1 - start)
    front_b = 1 << (size - 1 - exit_)
    seen_a = front_a
    seen_b = front_b
    avail_a = open_mask & ~front_a
    avail_b = open_mask & ~front_b
    depth_a = 0
    depth_b = 0
    while front_a and front_b:
        depth_a += 1
        front_a = ((front_a << 1) | (front_a >> 1)
                   | (front_a << stride) | (front_a >> stride)) & avail_a
        if front_a & seen_b:
            return depth_a + depth_b
        seen_a |= front_a
        avail_a &= ~front_a
        if not front_a:
            break
        depth_b += 1
        front_b = ((front_b << 1) | (front_b >> 1)
                   | (front_b << stride) | (front_b >> stride)) & avail_b
        if front_b & seen_a:
            return depth_a + depth_b
        seen_b |= front_b
        avail_b &= ~front_b
        if depth_a == 60 and front_a.bit_count() + front_b.bit_count() <= 6:
            # A corridor: hand the same frontiers to the flat search.
            def positions(front):
                found = []
                while front:
                    low = front & -front
                    found.append(size - low.bit_length() + stride)
                    front ^= low
                return found

            return _flat_bidirectional(
                rows, cols, grid, positions(front_a), positions(front_b),
                depth_a, depth_b, seen_a, seen_b)
    return -1


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as handle:
        data = handle.read()

    answers = []
    pos = 0

    def read_number():
        nonlocal pos
        value = 0
        byte = data[pos]
        while byte != 10 and byte != 32:
            value = value * 10 + byte - 48
            pos += 1
            byte = data[pos]
        pos += 1
        return value

    count = read_number()
    for _ in range(count):
        rows = read_number()
        cols = read_number()
        size = rows * (cols + 1)
        answers.append(str(_solve_one(rows, cols, data[pos:pos + size])))
        pos += size

    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as handle:
        handle.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
