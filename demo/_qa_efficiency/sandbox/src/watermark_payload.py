"""T7 v1.1 invisible-watermark payload codec (pure standard library).

Contract: data/T7_水印载荷规范.md v1.1.0, section 10 (constants and signatures).
Payload = 1 byte sentinel 0xA5 + RS(255,128) systematic codeword 255 bytes = 256 bytes.

All arithmetic is GF(2^8) with primitive polynomial 0x11D and generator alpha=2.
Reed-Solomon decoding is Berlekamp-Massey + Chien search + GF linear solve.
CRC-16/CCITT-FALSE is a second, independent confirmation after RS correction.

This is an ADDITIVE layer: it never touches sif_core.py, SPEC.md, the SIF trailer,
or any pre-existing demo artifact.
"""

import unicodedata

# ---------------------------------------------------------------------------
# T7 section 10.2 constants - values copied literally from the spec.
# ---------------------------------------------------------------------------
WM_MAGIC = b"SW"
WM_SENTINEL = 0xA5
WM_VERSION = 2
WM_PAYLOAD_BYTES = 256
WM_RS_N, WM_RS_K = 255, 128
WM_RS_NSYM = 127
WM_RS_T = 63
WM_GF_PRIM = 0x11D
WM_CRC_POLY = 0x1021
WM_CRC_INIT = 0xFFFF

# Data-area offsets inside D[0..127] (payload absolute offset = 1 + D offset).
D_MAGIC = 0
D_CTRL = 2
D_CONFIDENCE = 3
D_OBJ_IDS = 4
D_OCR_LEN = 7
D_OCR_TEXT = 8
D_CAP_LEN = 32
D_CAP_TEXT = 33
D_RESERVED = 125
D_CRC = 126
OCR_SLOT = 24
CAP_SLOT = 92

CLASS_TABLE = {
    0: None,
    1: ("\u4eba", "person"), 2: ("\u732b", "cat"), 3: ("\u72ac", "dog"),
    4: ("\u6c7d\u8f66", "car"), 5: ("\u81ea\u884c\u8f66", "bicycle"),
    6: ("\u6905\u5b50", "chair"), 7: ("\u684c\u5b50", "table"),
    8: ("\u676f\u5b50", "cup"), 9: ("\u7a97", "window"),
    10: ("\u95e8", "door"), 11: ("\u4e66", "book"),
    12: ("\u74f6\u5b50", "bottle"), 13: ("\u624b\u673a", "phone"),
    14: ("\u7b14\u8bb0\u672c\u7535\u8111", "laptop"), 15: ("\u62db\u724c", "signboard"),
}
CATEGORY_TO_ID = {
    "person": 1, "cat": 2, "dog": 3, "car": 4, "bicycle": 5,
    "chair": 6, "table": 7, "cup": 8, "coffee_cup": 8, "window": 9,
    "door": 10, "book": 11, "bottle": 12, "phone": 13,
    "laptop": 14, "signboard": 15,
}

# ---------------------------------------------------------------------------
# GF(2^8) log/exp tables, polynomial 0x11D, alpha = 2.
# ---------------------------------------------------------------------------
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf():
    x = 1
    for i in range(255):
        _GF_EXP[i] = x
        _GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= WM_GF_PRIM
    for i in range(255, 512):
        _GF_EXP[i] = _GF_EXP[i - 255]


_init_gf()


def gf_mul(a: int, b: int) -> int:
    """GF(2^8) multiplication (0x11D, alpha=2)."""
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def gf_div(a: int, b: int) -> int:
    """GF(2^8) division; b must be nonzero."""
    if b == 0:
        raise ZeroDivisionError("GF(2^8) divide by zero")
    if a == 0:
        return 0
    return _GF_EXP[(_GF_LOG[a] - _GF_LOG[b]) % 255]


def gf_pow(a: int, e: int) -> int:
    """GF(2^8) exponentiation; e >= 0."""
    if e < 0:
        return gf_pow(gf_div(1, a), -e) if a else 0
    if a == 0:
        return 1 if e == 0 else 0
    return _GF_EXP[(_GF_LOG[a] * e) % 255]


# ---------------------------------------------------------------------------
# Reed-Solomon (255,128) systematic encode / decode.
# ---------------------------------------------------------------------------
_RS_GEN_CACHE = {}


def rs_generator(nsym: int) -> list:
    """g(x) = prod_{j=0}^{nsym-1} (x - alpha^j), low-to-high, len = nsym+1."""
    if nsym in _RS_GEN_CACHE:
        return list(_RS_GEN_CACHE[nsym])
    gen = [1]
    for j in range(nsym):
        root = gf_pow(2, j)
        grown = [0] * (len(gen) + 1)
        for i, coef in enumerate(gen):
            grown[i] ^= gf_mul(coef, root)
            grown[i + 1] ^= coef
        gen = grown
    _RS_GEN_CACHE[nsym] = list(gen)
    return list(gen)


def rs_encode(data: bytes, nsym: int = WM_RS_NSYM) -> bytes:
    """Systematic RS codeword: data + parity, length = len(data) + nsym.

    Polynomial long division of D(x)*x^nsym by monic g(x); remainder is parity.
    rs_generator() is low-to-high, so g_high[j] = gen[nsym-j] is high-to-low.
    """
    data = list(data)
    k = len(data)
    gen = rs_generator(nsym)  # monic: gen[nsym] == 1
    g_high = [gen[nsym - j] for j in range(nsym + 1)]
    message = data + [0] * nsym
    for i in range(k):
        coef = message[i]
        if coef:
            for j in range(1, nsym + 1):
                message[i + j] ^= gf_mul(g_high[j], coef)
    return bytes(data + message[k:k + nsym])


def _syndromes(codeword, nsym: int) -> list:
    """S_j = R(alpha^j), j = 0..nsym-1; codeword[0] is the highest degree."""
    result = []
    n = len(codeword)
    for j in range(nsym):
        root = gf_pow(2, j)
        acc = 0
        for symbol in codeword:
            acc = gf_mul(acc, root) ^ symbol
        result.append(acc)
    return result


def _berlekamp_massey(synd: list, nmess: int):
    """Error locator polynomial C(z) = prod(1 + X_l z), low-to-high."""
    cur = [1] + [0] * nmess
    prev = [1] + [0] * nmess
    L = 0
    m = 1
    b = 1
    for N in range(nmess):
        discrepancy = synd[N]
        for i in range(1, L + 1):
            discrepancy ^= gf_mul(cur[i], synd[N - i])
        if discrepancy == 0:
            m += 1
            continue
        scale = gf_div(discrepancy, b)
        temp = cur[:]
        for i in range(nmess + 1 - m):
            cur[i + m] ^= gf_mul(scale, prev[i])
        if 2 * L <= N:
            L = N + 1 - L
            prev = temp
            b = discrepancy
            m = 1
        else:
            m += 1
    return cur[:L + 1], L


def _chien_search(locator: list, length: int) -> list:
    """Return codeword indices whose error locator polynomial vanishes."""
    positions = []
    for i in range(length):
        # Error at codeword index i has locator root alpha^(i - (length-1))
        # = alpha^((i+1) mod 255) for length=255.
        z = gf_pow(2, (i + 1) % 255)
        acc = 0
        for coef in reversed(locator):
            acc = gf_mul(acc, z) ^ coef
        if acc == 0:
            positions.append(i)
    return positions


def _solve_gf_linear(matrix: list, rhs: list):
    """Gaussian elimination over GF(2^8); returns solution vector or None."""
    size = len(rhs)
    aug = [list(row) + [rhs[r]] for r, row in enumerate(matrix)]
    for col in range(size):
        pivot = next((r for r in range(col, size) if aug[r][col] != 0), None)
        if pivot is None:
            return None
        aug[col], aug[pivot] = aug[pivot], aug[col]
        inv = gf_div(1, aug[col][col])
        aug[col] = [gf_mul(v, inv) for v in aug[col]]
        for r in range(size):
            if r != col and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [aug[r][c] ^ gf_mul(factor, aug[col][c]) for c in range(size + 1)]
    return [aug[r][size] for r in range(size)]


def rs_decode(codeword, nsym: int = WM_RS_NSYM):
    """Return (corrected_codeword, error_count); (None, t) when uncorrectable."""
    cw = list(codeword)
    synd = _syndromes(cw, nsym)
    if all(value == 0 for value in synd):
        return cw, 0
    locator, estimate = _berlekamp_massey(synd, nsym)
    if estimate == 0 or estimate > min(nsym // 2, WM_RS_T):
        return None, estimate
    if len(locator) - 1 != estimate:
        return None, estimate
    positions = _chien_search(locator, len(cw))
    if len(positions) != estimate:
        return None, estimate
    count = len(positions)
    roots = [gf_pow(2, (len(cw) - 1 - pos) % 255) for pos in positions]
    matrix = [[gf_pow(root, power) for root in roots] for power in range(count)]
    magnitudes = _solve_gf_linear(matrix, synd[:count])
    if magnitudes is None:
        return None, estimate
    for pos, magnitude in zip(positions, magnitudes):
        cw[pos] ^= magnitude
    if any(value != 0 for value in _syndromes(cw, nsym)):
        return None, estimate
    return cw, count


# ---------------------------------------------------------------------------
# CRC-16/CCITT-FALSE and UTF-8 boundary-safe truncation.
# ---------------------------------------------------------------------------
def crc16_ccitt_false(data: bytes) -> int:
    crc = WM_CRC_INIT
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ WM_CRC_POLY) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _clean_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    return " ".join(text.split())


def safe_utf8_truncate(text: str, max_bytes: int) -> bytes:
    """Complete-codepoint UTF-8 prefix; never emits half a codepoint or U+FFFD."""
    out = bytearray()
    for ch in _clean_text(text):
        encoded = ch.encode("utf-8")
        if len(out) + len(encoded) > max_bytes:
            break
        out.extend(encoded)
    return bytes(out)


# ---------------------------------------------------------------------------
# Public payload API.
# ---------------------------------------------------------------------------
def encode_watermark(semantic: dict) -> bytes:
    """Return exactly 256 bytes: sentinel + RS(255,128) codeword of D[0..127]."""
    data = bytearray(128)
    data[D_MAGIC:D_MAGIC + 2] = WM_MAGIC

    caption = semantic.get("caption") or {}
    cap_raw = caption.get("short")
    cap_bytes = safe_utf8_truncate(cap_raw, CAP_SLOT) if isinstance(cap_raw, str) else b""
    if len(cap_bytes) > CAP_SLOT:
        cap_bytes = cap_bytes[:CAP_SLOT]

    ocr_bytes = b""
    ocr = semantic.get("ocr") or {}
    texts = ocr.get("texts") or []
    if texts:
        valid = [t for t in texts if isinstance(t, dict) and isinstance(t.get("content"), str)]
        if valid:
            best = max(valid, key=lambda t: float(t.get("confidence", 0.0)))
            ocr_bytes = safe_utf8_truncate(best["content"], OCR_SLOT)
    if len(ocr_bytes) > OCR_SLOT:
        ocr_bytes = ocr_bytes[:OCR_SLOT]

    objects = semantic.get("objects") or []
    ranked = sorted(
        (o for o in objects if isinstance(o, dict)),
        key=lambda o: float(o.get("confidence", 0.0)),
        reverse=True,
    )
    ids = []
    for obj in ranked:
        oid = CATEGORY_TO_ID.get(obj.get("category"), 0)
        if oid:
            ids.append(oid)
        if len(ids) == 3:
            break
    while len(ids) < 3:
        ids.append(0)

    obj_count = len([value for value in ids if value])
    ctrl = ((WM_VERSION & 0x0F) << 4) | ((obj_count & 0x03) << 2)
    if ocr_bytes:
        ctrl |= 0x02
    if cap_bytes:
        ctrl |= 0x01
    data[D_CTRL] = ctrl

    confidence = caption.get("confidence", 0.0)
    try:
        data[D_CONFIDENCE] = max(0, min(255, round(float(confidence) * 255)))
    except (TypeError, ValueError):
        data[D_CONFIDENCE] = 0

    data[D_OBJ_IDS:D_OBJ_IDS + 3] = bytes(ids)
    data[D_OCR_LEN] = len(ocr_bytes)
    data[D_OCR_TEXT:D_OCR_TEXT + len(ocr_bytes)] = ocr_bytes
    data[D_CAP_LEN] = len(cap_bytes)
    data[D_CAP_TEXT:D_CAP_TEXT + len(cap_bytes)] = cap_bytes
    data[D_RESERVED] = 0
    checksum = crc16_ccitt_false(bytes(data[:D_CRC]))
    data[D_CRC:D_CRC + 2] = checksum.to_bytes(2, "big")

    codeword = rs_encode(bytes(data), WM_RS_NSYM)
    assert len(codeword) == WM_RS_N
    payload = bytes([WM_SENTINEL]) + codeword
    assert len(payload) == WM_PAYLOAD_BYTES
    return payload


def _empty_result(status: str, version=None, truncated: bool = False) -> dict:
    return {
        "status": status,
        "version": version,
        "fields": None,
        "truncated": truncated,
    }


def decode_watermark(payload: bytes) -> dict:
    """T7 section 6.2 read state machine; every failure path returns fields=None."""
    payload = bytes(payload)
    if len(payload) != WM_PAYLOAD_BYTES:
        return _empty_result("MALFORMED")
    if payload[0] != WM_SENTINEL:
        return _empty_result("NOT_FOUND")

    corrected, error_count = rs_decode(list(payload[1:]), WM_RS_NSYM)
    if corrected is None:
        return _empty_result("RS_FAIL")

    data = bytes(corrected[:128])
    version = (data[D_CTRL] >> 4) & 0x0F
    if version == 0:
        return _empty_result("MALFORMED", version=version)
    if version > WM_VERSION:
        return _empty_result("UNSUPPORTED_VERSION", version=version)

    obj_count = (data[D_CTRL] >> 2) & 0x03
    ocr_present = (data[D_CTRL] >> 1) & 0x01
    cap_present = data[D_CTRL] & 0x01
    ocr_len = data[D_OCR_LEN]
    cap_len = data[D_CAP_LEN]
    if obj_count > 3 or ocr_len > OCR_SLOT or cap_len > CAP_SLOT:
        return _empty_result("MALFORMED", version=version)
    if bool(ocr_present) != bool(ocr_len > 0) or bool(cap_present) != bool(cap_len > 0):
        return _empty_result("MALFORMED", version=version)

    stored_crc = int.from_bytes(data[D_CRC:D_CRC + 2], "big")
    if crc16_ccitt_false(data[:D_CRC]) != stored_crc:
        return _empty_result("CRC_FAIL", version=version)

    try:
        cap_text = data[D_CAP_TEXT:D_CAP_TEXT + cap_len].decode("utf-8", errors="strict")
        ocr_text = data[D_OCR_TEXT:D_OCR_TEXT + ocr_len].decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return _empty_result("CRC_FAIL", version=version)

    ids = list(data[D_OBJ_IDS:D_OBJ_IDS + 3])
    objects = []
    for oid in ids[:obj_count]:
        if oid == 0:
            continue
        entry = CLASS_TABLE.get(oid)
        objects.append({
            "id": oid,
            "category": entry[1] if entry else f"ext:{oid}",
            "category_zh": entry[0] if entry else None,
            "confidence": None,
        })

    fields = {
        "version": version,
        "confidence": round(data[D_CONFIDENCE] / 255.0, 4),
        "caption": {"short": cap_text, "confidence": round(data[D_CONFIDENCE] / 255.0, 4)},
        "objects": objects,
        "ocr": {"texts": [{"content": ocr_text}] if ocr_text else []},
        "rs_corrected_symbols": error_count,
    }
    return {
        "status": "OK",
        "version": version,
        "fields": fields,
        "truncated": False,
    }
