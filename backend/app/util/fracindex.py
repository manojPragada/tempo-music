"""Fractional indexing for playlist order.

Keys are strings over an ASCII-ordered digit set, compared lexicographically.
``key_between(a, b)`` returns a key strictly between its neighbours (either may be
None for the ends), so inserting/reordering touches only the moved row. Generated
keys never end in the zero digit, which keeps ``midpoint`` well-defined.
"""

from __future__ import annotations

DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_B = len(DIGITS)
_ZERO = DIGITS[0]


def _midpoint(a: str, b: str | None) -> str:
    """A key x with a < x < b. ``a`` is a lower bound (may be ""), ``b`` an upper
    bound or None for +infinity."""
    if b is not None:
        # Carry over the longest common prefix, then recurse on the tails.
        n = 0
        while b[n:] and (a[n] if n < len(a) else _ZERO) == b[n]:
            n += 1
        if n > 0:
            return b[:n] + _midpoint(a[n:], b[n:])

    digit_a = DIGITS.index(a[0]) if a else 0
    digit_b = DIGITS.index(b[0]) if (b is not None and b) else _B

    if digit_b - digit_a > 1:
        return DIGITS[(digit_a + digit_b) // 2]
    # Neighbours are adjacent digits: keep a's digit and dig deeper.
    if b is not None and len(b) > 1:
        return b[:1]
    return DIGITS[digit_a] + _midpoint(a[1:] if a else "", None)


def key_between(a: str | None, b: str | None) -> str:
    if a is not None and b is not None and a >= b:
        raise ValueError(f"keys out of order: {a!r} >= {b!r}")
    if a is None and b is None:
        return DIGITS[_B // 2]
    if a is None:
        return _midpoint("", b)
    return _midpoint(a, b)


def keys_after(a: str | None, count: int) -> list[str]:
    """Generate ``count`` increasing keys after ``a`` (for batch append)."""
    out: list[str] = []
    prev = a
    for _ in range(count):
        k = key_between(prev, None)
        out.append(k)
        prev = k
    return out
