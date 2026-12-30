"""QR codes from scratch (ISO/IEC 18004), so nothing has to be installed.

Byte mode, error correction level Q: a quarter of the code can be scratched, stained or covered and
it still scans, which is what a paper taped to a shop counter needs. Versions 1 to 10, up to 151
bytes: far more than a web address.
"""

# version: (check bytes per block, [data bytes in each block])
BLOCKS = {
    1: (13, [13]), 2: (22, [22]), 3: (18, [17] * 2), 4: (26, [24] * 2), 5: (18, [15] * 2 + [16] * 2),
    6: (24, [19] * 4), 7: (18, [14] * 2 + [15] * 4), 8: (22, [18] * 4 + [19] * 2),
    9: (20, [16] * 4 + [17] * 4), 10: (24, [19] * 6 + [20] * 2),
}
ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38],
         8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}
MASKS = (
    lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0, lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: r * c % 2 + r * c % 3 == 0, lambda r, c: (r * c % 2 + r * c % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + r * c % 3) % 2 == 0,
)

# ------------------------------------------------------------------ Reed-Solomon over GF(256)

EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i], LOG[_x] = _x, _i
    _x = _x << 1 ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def _generator(size):
    poly = [1]
    for i in range(size):
        longer = poly + [0]
        for j, coefficient in enumerate(poly):
            if coefficient:
                longer[j + 1] ^= EXP[LOG[coefficient] + i]
        poly = longer
    return poly


def check_bytes(data, size):
    generator, rest = _generator(size), list(data) + [0] * size
    for i in range(len(data)):
        lead = rest[i]
        if lead:
            for j, coefficient in enumerate(generator):
                if coefficient:
                    rest[i + j] ^= EXP[LOG[coefficient] + LOG[lead]]
    return rest[len(data):]


# ------------------------------------------------------------------ text -> codewords


def _codewords(raw):
    for version, (check, sizes) in BLOCKS.items():
        length_bits = 8 if version < 10 else 16
        if 4 + length_bits + 8 * len(raw) <= 8 * sum(sizes):
            break
    else:
        raise ValueError("Ye link QR ke liye bahut lamba hai")
    room = 8 * sum(sizes)
    bits = "0100" + format(len(raw), f"0{length_bits}b") + "".join(format(b, "08b") for b in raw)
    bits += "0" * min(4, room - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(data) < sum(sizes):
        data.append((0xEC, 0x11)[pad % 2])
        pad += 1

    blocks, start = [], 0
    for size in sizes:
        blocks.append(data[start:start + size])
        start += size
    checks = [check_bytes(block, check) for block in blocks]
    woven = [block[i] for i in range(max(sizes)) for block in blocks if i < len(block)]
    woven += [block[i] for i in range(check) for block in checks]
    return version, woven


# ------------------------------------------------------------------ codewords -> squares


def _bch(value, generator, extra):
    rest = value << extra
    while rest.bit_length() > extra:
        rest ^= generator << (rest.bit_length() - extra - 1)
    return value << extra | rest


def _frame(version):
    """The fixed parts. None marks a square that is still free for data."""
    size = 17 + 4 * version
    grid = [[None] * size for _ in range(size)]
    for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= top + r < size and 0 <= left + c < size:
                    ring = max(abs(r - 3), abs(c - 3))
                    grid[top + r][left + c] = ring not in (2, 4)
    for r in ALIGN[version]:
        for c in ALIGN[version]:
            if grid[r][c] is None:
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        grid[r + dr][c + dc] = max(abs(dr), abs(dc)) != 1
    for i in range(8, size - 8):
        grid[6][i] = grid[i][6] = i % 2 == 0
    grid[size - 8][8] = True
    if version >= 7:
        info = _bch(version, 0x1F25, 12)
        for i in range(18):
            bit = bool(info >> i & 1)
            grid[size - 11 + i % 3][i // 3] = grid[i // 3][size - 11 + i % 3] = bit
    for r, c in _format_squares(size)[0] + _format_squares(size)[1]:
        grid[r][c] = False                            # reserved, filled in by _format
    return grid


def _format_squares(size):
    first = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(5 - i, 8) for i in range(6)]
    second = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
    return first, second


def _format(grid, mask):
    info = _bch(0b11 << 3 | mask, 0x537, 10) ^ 0x5412  # 0b11 = level Q
    for squares in _format_squares(len(grid)):
        for i, (r, c) in enumerate(squares):
            grid[r][c] = bool(info >> (14 - i) & 1)


def _penalty(grid):
    """How hard this pattern is for a camera; the lowest of the eight masks wins."""
    size, points = len(grid), 0
    lines = ["".join("1" if x else "0" for x in row) for row in grid]
    lines += ["".join("1" if grid[r][c] else "0" for r in range(size)) for c in range(size)]
    for line in lines:
        run, previous = 0, None
        for square in line + "x":
            if square == previous:
                run += 1
            else:
                points += run - 2 if run >= 5 else 0
                run, previous = 1, square
        for finder in ("10111010000", "00001011101"):
            points += 40 * sum(line.startswith(finder, i) for i in range(size - 10))
    for r in range(size - 1):
        for c in range(size - 1):
            points += 3 * (grid[r][c] == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1])
    dark = sum(map(sum, grid)) * 100 / size ** 2
    return points + 10 * int(abs(dark - 50) // 5)


def matrix(text):
    """The code as rows of True (dark) and False (light), without the quiet border."""
    version, codewords = _codewords(text.encode("utf-8"))
    frame = _frame(version)
    size = len(frame)
    bits = "".join(format(b, "08b") for b in codewords)
    free, up, right = [], True, size - 1
    while right > 0:
        right -= right == 6                           # the timing column carries no data
        for step in range(size):
            r = size - 1 - step if up else step
            free += [(r, c) for c in (right, right - 1) if frame[r][c] is None]
        up, right = not up, right - 2
    best = None
    for mask, flips in enumerate(MASKS):
        grid = [row[:] for row in frame]
        for i, (r, c) in enumerate(free):
            bit = i < len(bits) and bits[i] == "1"
            grid[r][c] = bit != flips(r, c)
        _format(grid, mask)
        points = _penalty(grid)
        if best is None or points < best[0]:
            best = points, grid
    return best[1]


def svg(text, label="QR code", border=4):
    """A sharp-at-any-size picture of the code. Each dark run is one rectangle."""
    grid = matrix(text)
    path = []
    for r, row in enumerate(grid):
        c = 0
        while c < len(row):
            if row[c]:
                end = c
                while end < len(row) and row[end]:
                    end += 1
                path.append(f"M{c + border} {r + border}h{end - c}v1h{c - end}z")
                c = end
            c += 1
    side = len(grid) + 2 * border
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" role="img" '
            f'aria-label="{label}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h{side}v{side}H0z"/>'
            f'<path d="{"".join(path)}"/></svg>')
