"""
Forex Signal Bot - Signal Validator
Enforces directional price logic for BUY and SELL signals.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from parser import Signal, entry_as_float

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    valid: bool
    reason: Optional[str] = None


def validate_signal(signal: Signal) -> ValidationResult:
    """
    BUY rules:
        TP1, TP2, TP3  >  Entry
        SL             <  Entry

    SELL rules:
        TP1, TP2, TP3  <  Entry
        SL             >  Entry

    Returns a ``ValidationResult`` with ``valid=True`` on success.
    """
    entry_f = entry_as_float(signal.entry)
    sl_f = float(signal.sl)
    tp1_f = float(signal.tp1)
    tp2_f = float(signal.tp2)
    tp3_f = float(signal.tp3)

    if signal.direction == "BUY":
        if sl_f >= entry_f:
            return ValidationResult(False, f"BUY: SL ({sl_f}) must be < Entry ({entry_f})")
        for label, tp in [("TP1", tp1_f), ("TP2", tp2_f), ("TP3", tp3_f)]:
            if tp <= entry_f:
                return ValidationResult(False, f"BUY: {label} ({tp}) must be > Entry ({entry_f})")

    elif signal.direction == "SELL":
        if sl_f <= entry_f:
            return ValidationResult(False, f"SELL: SL ({sl_f}) must be > Entry ({entry_f})")
        for label, tp in [("TP1", tp1_f), ("TP2", tp2_f), ("TP3", tp3_f)]:
            if tp >= entry_f:
                return ValidationResult(False, f"SELL: {label} ({tp}) must be < Entry ({entry_f})")

    return ValidationResult(True)
