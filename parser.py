"""
Forex Signal Bot - Signal Parser
Accepts a dict (or kwargs) and normalises it into a canonical Signal object.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Optional

import config

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Signal:
    """Immutable representation of a Forex trading signal."""
    pair: str
    direction: str          # "BUY" or "SELL"
    entry: str              # single price or "low-high" range
    sl: str
    tp1: str
    tp2: str
    tp3: str
    tag: str = ""           # optional badge, e.g. "SCALP"

    # ── Telegram-ready text ──────────────────
    def format_message(self) -> str:
        """Return the strict public message format (no emojis, no extras)."""
        header = f"{self.pair} | {self.direction}"
        if self.tag:
            header = f"⚡ {self.tag} | {header}"
        return (
            f"{header}\n"
            f"Entry: {self.entry}\n"
            f"SL: {self.sl}\n"
            f"TP1: {self.tp1}\n"
            f"TP2: {self.tp2}\n"
            f"TP3: {self.tp3}"
        )


# ──────────────────────────────────────────────
#  PRICE HELPERS
# ──────────────────────────────────────────────
_PRICE_RE = re.compile(r"^\d+(\.\d+)?$")
_RANGE_RE = re.compile(r"^(\d+(\.\d+)?)\s*-\s*(\d+(\.\d+)?)$")


def _is_valid_price(value: str) -> bool:
    return bool(_PRICE_RE.match(value))


def _is_valid_entry(value: str) -> bool:
    """Entry can be a single price or a price range (e.g. 1.2710-1.2720)."""
    return bool(_PRICE_RE.match(value) or _RANGE_RE.match(value))


def entry_as_float(entry: str) -> float:
    """
    If entry is a range like '1.2710-1.2720', return the midpoint.
    Otherwise return the float value directly.
    """
    m = _RANGE_RE.match(entry)
    if m:
        lo = float(m.group(1))
        hi = float(m.group(3))
        return (lo + hi) / 2
    return float(entry)


# ──────────────────────────────────────────────
#  PARSING
# ──────────────────────────────────────────────
def parse_signal(
    pair: str,
    direction: str,
    entry: str,
    sl: str,
    tp1: str,
    tp2: str,
    tp3: str,
    tag: str = "",
) -> Optional[Signal]:
    """
    Validate raw inputs and return a ``Signal`` or ``None``.

    This is a *structural* parse only — it checks types, allowed pairs and
    price format.  Logical rules (TP > Entry for BUY, etc.) live in
    ``validator.py``.
    """
    pair = pair.strip().upper()
    direction = direction.strip().upper()
    entry = entry.strip()
    sl = sl.strip()
    tp1 = tp1.strip()
    tp2 = tp2.strip()
    tp3 = tp3.strip()
    tag = tag.strip().upper()

    # Pair whitelist
    if pair not in config.ALLOWED_PAIRS:
        logger.warning("Rejected pair: %s (not in allowed list)", pair)
        return None

    # Direction
    if direction not in ("BUY", "SELL"):
        logger.warning("Rejected direction: %s", direction)
        return None

    # Price format
    if not _is_valid_entry(entry):
        logger.warning("Invalid entry format: %s", entry)
        return None
    for label, val in [("SL", sl), ("TP1", tp1), ("TP2", tp2), ("TP3", tp3)]:
        if not _is_valid_price(val):
            logger.warning("Invalid %s price format: %s", label, val)
            return None

    return Signal(
        pair=pair,
        direction=direction,
        entry=entry,
        sl=sl,
        tp1=tp1,
        tp2=tp2,
        tp3=tp3,
        tag=tag,
    )
