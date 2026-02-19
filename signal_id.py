"""
Forex Signal Bot - Deterministic Signal ID Generator
Produces a unique, reproducible ID per signal per UTC day using SHA-256.
"""
import hashlib
from datetime import datetime, timezone


def generate_signal_id(
    pair: str,
    direction: str,
    entry: str,
    sl: str,
    tp1: str,
    tp2: str,
    tp3: str,
) -> str:
    """
    Build a deterministic Signal ID from signal attributes + current UTC date.

    Format returned: ``SIG-<first 16 hex chars of SHA-256>``

    The same signal on the same UTC day always produces the same ID,
    preventing accidental duplicates.
    """
    utc_day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    raw = f"{pair}|{direction}|{entry}|{sl}|{tp1}|{tp2}|{tp3}|{utc_day}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"SIG-{digest}"
