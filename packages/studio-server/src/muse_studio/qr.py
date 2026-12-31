"""A small QR code encoder: byte mode, error correction M, versions 1 to 6 (106 bytes).

Enough for an address on the local network, so no library is needed for one.
"""

# version: (data codewords, error correction codewords per block, blocks)
_VERSIONS = {1: (16, 10, 1), 2: (28, 16, 1), 3: (44, 26, 1), 4: (64, 18, 2),
             5: (86, 24, 2), 6: (108, 16, 4)}  # fmt: skip


def _multiply(a: int, b: int) -> int:
    """In GF(256) with the QR polynomial."""
    out = 0
    for bit in range(7, -1, -1):
        out = (out << 1) ^ ((out >> 7) * 0x11D)
        out ^= ((b >> bit) & 1) * a
    return out


def _error_codewords(data: list[int], count: int) -> list[int]:
    divisor, root = [0] * (count - 1) + [1], 1
    for _ in range(count):
        for i in range(count):
            divisor[i] = _multiply(divisor[i], root) ^ (divisor[i + 1] if i + 1 < count else 0)
        root = _multiply(root, 2)
    rest = [0] * count
    for byte in data:
        factor = byte ^ rest.pop(0)
        rest.append(0)
        rest = [r ^ _multiply(d, factor) for r, d in zip(rest, divisor, strict=True)]
    return rest


def _codewords(payload: bytes) -> tuple[int, list[int]]:
    version = next((v for v, (size, _, _) in _VERSIONS.items() if len(payload) + 2 <= size), None)
    if version is None:
        raise ValueError("too long for a QR code here")
    size, ecc, blocks = _VERSIONS[version]
    bits = "0100" + f"{len(payload):08b}" + "".join(f"{b:08b}" for b in payload)
    bits += "0" * min(4, size * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i : i + 8], 2) for i in range(0, len(bits), 8)]
    data += [(0xEC, 0x11)[i % 2] for i in range(size - len(data))]
    split = [data[i * size // blocks : (i + 1) * size // blocks] for i in range(blocks)]
    checks = [_error_codewords(block, ecc) for block in split]
    mixed = [block[i] for i in range(size // blocks) for block in split]
    return version, mixed + [check[i] for i in range(ecc) for check in checks]


def matrix(text: str) -> list[list[bool]]:
    """The modules, row by row, True for dark. Without the quiet zone."""
    version, words = _codewords(text.encode("utf-8"))
    size = 17 + 4 * version
    dark = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(x: int, y: int, value: bool) -> None:
        dark[y][x], fixed[y][x] = value, True

    for i in range(size):  # timing lines
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # finders and their margins
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    if version > 1:  # one alignment pattern
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                put(size - 7 + dx, size - 7 + dy, max(abs(dx), abs(dy)) != 1)

    # Which correction level and mask were used (M, mask 0), with their own check bits.
    rest = 0
    for _ in range(10):
        rest = (rest << 1) ^ ((rest >> 9) * 0x537)
    info = rest ^ 0x5412
    bit = [bool((info >> i) & 1) for i in range(15)]
    for i in range(6):
        put(8, i, bit[i])
    put(8, 7, bit[6])
    put(8, 8, bit[7])
    put(7, 8, bit[8])
    for i in range(9, 15):
        put(14 - i, 8, bit[i])
    for i in range(8):
        put(size - 1 - i, 8, bit[i])
    for i in range(8, 15):
        put(8, size - 15 + i, bit[i])
    put(8, size - 8, True)

    bits = "".join(f"{w:08b}" for w in words)
    at, right = 0, size - 1
    while right > 0:
        if right == 6:  # the vertical timing line
            right = 5
        upward = (right + 1) & 2 == 0
        for step in range(size):
            y = size - 1 - step if upward else step
            for x in (right, right - 1):
                if not fixed[y][x]:
                    value = at < len(bits) and bits[at] == "1"
                    dark[y][x] = value != ((x + y) % 2 == 0)
                    at += 1
        right -= 2
    return dark


def svg(text: str) -> str:
    modules = matrix(text)
    size = len(modules) + 8  # a quiet zone of four on each side
    path = "".join(
        f"M{x + 4} {y + 4}h1v1h-1z"
        for y, row in enumerate(modules)
        for x, on in enumerate(row)
        if on
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering='
        f'"crispEdges"><rect width="{size}" height="{size}" fill="#fff"/><path d="{path}"/></svg>'
    )
