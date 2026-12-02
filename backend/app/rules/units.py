"""Net-weight maths (deterministic, never done by the LLM).

Example:
    >>> grams_to_oz(600)
    21.164...
    >>> format_us_net_weight(600, "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g")
    'NET WT 21.2 OZ (1 LB 5.2 OZ) 600g'
    >>> format_us_net_weight(600, "480g")            # metric-only artwork → add US units
    'NET WT 21.2 OZ (1 LB 5.2 OZ) 600g'
    >>> format_like(600, "480g")                     # pure mirror
    '600g'
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

G_PER_OZ = 28.349523125
G_PER_LB = 453.59237
TOKEN = re.compile(r"(?P<num>\d+(?:[.,]\d+)?)(?P<sp>\s*)(?P<unit>kg|g|oz|lbs?)(?![a-z])", re.I)


def _check(g) -> float:
    if isinstance(g, bool) or not isinstance(g, (int, float)):
        raise TypeError("weight must be a number of grams")
    if g <= 0:
        raise ValueError("weight must be > 0 g")
    return float(g)


def round_half_up(x: float, decimals: int = 1) -> float:
    q = Decimal(1).scaleb(-decimals)
    return float(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def grams_to_oz(g: float) -> float:
    return _check(g) / G_PER_OZ


def lb_oz(g: float, decimals: int = 1) -> tuple[int, float]:
    """600 g → (1, 5.2): whole pounds + remaining ounces (rounded, with carry)."""
    oz = grams_to_oz(g)
    lb = int(oz // 16)
    rem = round_half_up(oz - 16 * lb, decimals)
    if rem >= 16:
        lb, rem = lb + 1, 0.0
    return lb, rem


def _num(value: float, like: str) -> str:
    """Format value with the same number of decimals and decimal mark as `like`."""
    mark = "," if "," in like else "."
    decimals = len(re.split(r"[.,]", like)[1]) if re.search(r"[.,]", like) else 0
    text = f"{round_half_up(value, decimals):.{decimals}f}"
    return text.replace(".", mark)


def _oz_like(num: str) -> str:
    """Ounces always keep at least one decimal ('16' → '16.0')."""
    return num if re.search(r"[.,]", num) else num + ".0"


def _to_g(num: str, unit: str) -> float:
    v = float(num.replace(",", "."))
    u = unit.lower()
    return v * {"g": 1, "kg": 1000, "oz": G_PER_OZ, "lb": G_PER_LB, "lbs": G_PER_LB}[u]


def parse_net_weight_g(text: str | None) -> float | None:
    """First weight in text → grams. '480 g' → 480; '1 LB 5.2 OZ' → 600.2; none → None."""
    if not text:
        return None
    m = list(TOKEN.finditer(text))
    if not m:
        return None
    first = m[0]
    if first.group("unit").lower().startswith("lb") and len(m) > 1 and m[1].group("unit").lower() == "oz" \
            and m[1].start() - first.end() <= 2:
        return _to_g(first.group("num"), "lb") + _to_g(m[1].group("num"), "oz")
    return _to_g(first.group("num"), first.group("unit"))


def _matches_old(tok_g: float, unit: str, old_g: float | None) -> bool:
    if old_g is None:
        return True
    # old_g may itself come from a rounded value (16.9 oz = 479.1 g), so allow ~0.5 %
    tol = max({"g": 0.6, "kg": 0.6}.get(unit.lower(), G_PER_OZ * 0.06), 0.005 * old_g)
    return abs(tok_g - old_g) <= tol


def format_like(g: float, pattern: str, old_g: float | None = None) -> str:
    """Replace the weight numbers in `pattern` with the values for `g`, keeping order,
    spacing, casing, decimals and decimal mark. With `old_g`, only tokens that express
    the old weight are changed (other numbers in the line are left alone)."""
    g = _check(g)
    if not isinstance(pattern, str):
        raise TypeError("pattern must be a string")
    toks = list(TOKEN.finditer(pattern))
    out, pos, i = [], 0, 0
    while i < len(toks):
        t = toks[i]
        unit = t.group("unit").lower()
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if unit.startswith("lb") and nxt and nxt.group("unit").lower() == "oz" and nxt.start() - t.end() <= 2:
            old_pair = _to_g(t.group("num"), "lb") + _to_g(nxt.group("num"), "oz")
            if _matches_old(old_pair, "oz", old_g):
                oz_like = _oz_like(nxt.group("num"))
                lb, rem = lb_oz(g, len(re.split(r"[.,]", oz_like)[1]))
                out.append(pattern[pos:t.start()])
                if lb == 0:                                   # "0 LB" makes no sense: drop it
                    out.append(f"{_num(rem, oz_like)}{nxt.group('sp')}{nxt.group('unit')}")
                else:
                    out.append(f"{lb}{t.group('sp')}{t.group('unit')}{pattern[t.end():nxt.start()]}"
                               f"{_num(rem, oz_like)}{nxt.group('sp')}{nxt.group('unit')}")
                pos = nxt.end()
            i += 2
            continue
        if _matches_old(_to_g(t.group("num"), unit), unit, old_g):
            new = {"g": g, "kg": g / 1000, "oz": g / G_PER_OZ}.get(unit, g / G_PER_LB)
            like = _oz_like(t.group("num")) if unit == "oz" else t.group("num")
            out.append(pattern[pos:t.start()] + _num(new, like) + t.group("sp") + t.group("unit"))
            pos = t.end()
        i += 1
    out.append(pattern[pos:])
    return "".join(out)


def _gram_token(g: float, pattern: str | None) -> str:
    m = next((t for t in TOKEN.finditer(pattern or "") if t.group("unit").lower() in ("g", "kg")), None)
    if m is None:
        return f"{_num(g, '1')} g"
    if m.group("unit").lower() == "kg":
        return f"{_num(g / 1000, m.group('num'))}{m.group('sp')}{m.group('unit')}"
    return f"{_num(g, m.group('num'))}{m.group('sp')}{m.group('unit')}"


def format_us_net_weight(g: float, pattern_example: str | None = None) -> str:
    """US net quantity statement (metric + US units, 21 CFR 101.105).
    - pattern with oz/lb → mirror it exactly (order, spacing, casing, units);
    - pattern with grams only → standard US statement, grams written like the pattern;
    - no pattern → 'NET WT 21.2 OZ (1 LB 5.2 OZ) 600 g'."""
    g = _check(g)
    units = {t.group("unit").lower() for t in TOKEN.finditer(pattern_example or "")}
    has_lb = bool(units & {"lb", "lbs"})
    if units & {"oz", "lb", "lbs"} and not (has_lb and lb_oz(g)[0] == 0):
        return format_like(g, pattern_example)
    oz = round_half_up(grams_to_oz(g), 1)
    lb, rem = lb_oz(g)
    gram = _gram_token(g, pattern_example)
    if lb == 0:
        return f"NET WT {oz:.1f} OZ ({gram})"
    us = f"{lb} LB" if rem == 0 else f"{lb} LB {rem:.1f} OZ"
    return f"NET WT {oz:.1f} OZ ({us}) {gram}"


def describe_conversion(g: float) -> str:
    """'600 g = 21.16 oz = 1 lb 5.2 oz' (for evidence text)."""
    lb, rem = lb_oz(g)
    s = f"{_num(g, '1') if g == int(g) else g} g = {grams_to_oz(g):.2f} oz"
    return s + (f" = {lb} lb {rem:.1f} oz" if lb else "")
