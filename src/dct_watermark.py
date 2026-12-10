"""8x8 block DCT invisible watermark (pure standard library, no numpy).

T7 section 2 capacity: 512x512 -> 64x64 = 4096 blocks -> 2048 payload bits.
Each bit is carried by TWO blocks (soft majority via summed signed difference),
so all 4096 blocks are used. The bit is encoded in the RELATIVE magnitude of
the conjugate mid-frequency pair (2,3) vs (3,2): JPEG luminance quantisation
steps at quality 50 are 24 and 22 respectively, so this pair is balanced under
quantisation and survives recompression far better than absolute coefficients.

Interface: embed_watermark(pixels, payload) -> pixels, extract_watermark(pixels)
-> payload. pixels are RGB888 bytes; width/height default to 512.

This is an ADDITIVE layer and never modifies any existing SIF artifact.
"""

import math

DEFAULT_SIZE = 512
BLOCK = 8
BLOCKS_PER_SIDE = DEFAULT_SIZE // BLOCK
TOTAL_BLOCKS = BLOCKS_PER_SIDE * BLOCKS_PER_SIDE  # 4096
PAYLOAD_BITS = 256 * 8  # 2048
BITS_PER_PAYLOAD = PAYLOAD_BITS  # sanity constant
MID_A = (2, 3)
MID_B = (3, 2)
DEFAULT_STRENGTH = 16.0  # target |c_a| - |c_b| gap; tuned by real JPEG round trip (PSNR ~41.6 dB)

_BASIS = [[math.cos((2 * x + 1) * u * math.pi / 16.0) for u in range(8)] for x in range(8)]
_SCALE = [1.0 / math.sqrt(2.0) if u == 0 else 1.0 for u in range(8)]


# ---------------------------------------------------------------------------
# Forward / inverse 2D DCT, separable matrix multiplication.
# ---------------------------------------------------------------------------
def dct2(block):
    """2D DCT-II of an 8x8 float block, JPEG-style normalisation."""
    tmp = [
        [sum(block[x][y] * _BASIS[y][v] for y in range(8)) for v in range(8)]
        for x in range(8)
    ]
    return [
        [
            0.25 * _SCALE[u] * _SCALE[v]
            * sum(tmp[x][v] * _BASIS[x][u] for x in range(8))
            for v in range(8)
        ]
        for u in range(8)
    ]


def idct2(coeffs):
    """2D inverse DCT of an 8x8 coefficient block."""
    return [
        [
            0.25 * sum(
                _SCALE[u] * _SCALE[v] * coeffs[u][v] * _BASIS[x][u] * _BASIS[y][v]
                for u in range(8) for v in range(8)
            )
            for y in range(8)
        ]
        for x in range(8)
    ]


def _luma(pixels, width, height):
    count = width * height
    return [
        0.299 * pixels[3 * i] + 0.587 * pixels[3 * i + 1] + 0.114 * pixels[3 * i + 2]
        for i in range(count)
    ]


def _clip(value):
    value = int(value + 0.5)
    return 0 if value < 0 else (255 if value > 255 else value)


def _set_luma_delta(pixels, index, delta):
    """Add delta to R/G/B equally so the luma shifts without changing chroma."""
    base = 3 * index
    for offset in (0, 1, 2):
        pixels[base + offset] = _clip(pixels[base + offset] + delta)


def _block_luma(y_plane, bx, by, width):
    return [
        [y_plane[(by * BLOCK + y) * width + bx * BLOCK + x] for x in range(8)]
        for y in range(8)
    ]


def _coeff_pair(coeffs):
    ua, va = MID_A
    ub, vb = MID_B
    return coeffs[ua][va], coeffs[ub][vb]


def _embed_pair(coeffs, bit, strength):
    """Force the signed magnitude gap of the mid-frequency pair to +/- strength."""
    ca, cb = _coeff_pair(coeffs)
    a = abs(ca)
    b = abs(cb)
    target_gap = strength if bit else -strength
    need = target_gap - (a - b)
    # Split the adjustment over the two coefficients; clamp to non-negative magnitudes.
    half = need / 2.0
    new_a = max(0.0, a + half)
    new_b = max(0.0, b - half)
    # If clamping lost part of the gap, push the remainder onto the other coefficient.
    achieved = new_a - new_b
    residual = target_gap - achieved
    if residual > 0:
        new_a += residual
    elif residual < 0:
        new_b = max(0.0, new_b - residual)
    coeffs[MID_A[0]][MID_A[1]] = math.copysign(new_a, ca if ca else 1.0)
    coeffs[MID_B[0]][MID_B[1]] = math.copysign(new_b, cb if cb else 1.0)


def embed_watermark(pixels, payload, width=DEFAULT_SIZE, height=DEFAULT_SIZE,
                    strength=DEFAULT_STRENGTH):
    """Embed a 256-byte payload into RGB888 pixels; returns new RGB888 bytes."""
    payload = bytes(payload)
    if len(payload) != 256:
        raise ValueError("watermark payload must be exactly 256 bytes")
    if width % BLOCK or height % BLOCK:
        raise ValueError("image dimensions must be multiples of 8")
    if (width // BLOCK) * (height // BLOCK) < TOTAL_BLOCKS:
        raise ValueError("watermark needs at least a 512x512 image")

    bits = [(byte >> shift) & 1 for byte in payload for shift in range(7, -1, -1)]
    out = bytearray(pixels)
    y_plane = _luma(out, width, height)

    for index in range(PAYLOAD_BITS):
        for block_index in (2 * index, 2 * index + 1):
            bx = block_index % BLOCKS_PER_SIDE
            by = block_index // BLOCKS_PER_SIDE
            block = _block_luma(y_plane, bx, by, width)
            before = dct2(block)
            coeffs = [row[:] for row in before]
            _embed_pair(coeffs, bits[index], strength)
            after = idct2(coeffs)
            for y in range(8):
                for x in range(8):
                    pixel_index = (by * BLOCK + y) * width + bx * BLOCK + x
                    delta = after[y][x] - block[y][x]
                    _set_luma_delta(out, pixel_index, delta)

    return bytes(out)


def extract_watermark(pixels, width=DEFAULT_SIZE, height=DEFAULT_SIZE):
    """Extract 256 payload bytes from RGB888 pixels (soft 2-block majority)."""
    y_plane = _luma(pixels, width, height)
    bits = []
    for index in range(PAYLOAD_BITS):
        total = 0.0
        for block_index in (2 * index, 2 * index + 1):
            bx = block_index % BLOCKS_PER_SIDE
            by = block_index // BLOCKS_PER_SIDE
            block = _block_luma(y_plane, bx, by, width)
            ca, cb = _coeff_pair(dct2(block))
            total += abs(ca) - abs(cb)
        bits.append(1 if total > 0 else 0)

    payload = bytearray()
    for byte_index in range(256):
        value = 0
        for shift in range(8):
            value = (value << 1) | bits[8 * byte_index + shift]
        payload.append(value)
    return bytes(payload)


def psnr(original, modified):
    """Peak signal-to-noise ratio in dB over RGB888 byte planes."""
    if len(original) != len(modified) or not original:
        return float("-inf")
    total = 0
    for a, b in zip(original, modified):
        total += (a - b) * (a - b)
    mse = total / len(original)
    if mse == 0:
        return float("inf")
    return 10.0 * math.log10((255.0 * 255.0) / mse)


def bit_error_count(reference, extracted):
    """Count differing bits between two equal-length byte sequences."""
    if len(reference) != len(extracted):
        return -1
    return sum(
        ((a ^ b) >> shift) & 1
        for a, b in zip(reference, extracted)
        for shift in range(8)
    )
