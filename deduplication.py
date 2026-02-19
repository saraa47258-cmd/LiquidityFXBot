"""
Forex Signal Bot - Anti-Duplication Engine
Prevents duplicate and rate-limited signals from reaching Telegram.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import config
import storage
from parser import Signal

logger = logging.getLogger(__name__)


def check_duplicate(signal: Signal, signal_id: str) -> Optional[str]:
    """
    Run all deduplication checks.  Returns ``None`` if the signal is
    allowed, or a human-readable *reason* string if it must be blocked.

    Checks (in order):
        1. Exact Signal ID already exists in DB.
        2. Same pair+direction+entry sent within DUPLICATE_WINDOW_MINUTES.
        3. Any signal for this pair within PAIR_COOLDOWN_MINUTES.
        4. Daily signal cap (MAX_SIGNALS_PER_DAY) reached.
    """

    # 1) Exact duplicate (same hash)
    if storage.signal_exists(signal_id):
        reason = f"Signal ID {signal_id} already exists"
        logger.info("Blocked (exact dup): %s", reason)
        return reason

    # 2) Same pair+direction+entry within window
    if storage.recent_signal_exists(
        signal.pair,
        signal.direction,
        signal.entry,
        config.DUPLICATE_WINDOW_MINUTES,
    ):
        reason = (
            f"{signal.pair} {signal.direction} @ {signal.entry} "
            f"sent within last {config.DUPLICATE_WINDOW_MINUTES} min"
        )
        logger.info("Blocked (recent dup): %s", reason)
        return reason

    # 3) Pair cooldown
    last_time = storage.last_signal_time_for_pair(signal.pair)
    if last_time is not None:
        elapsed = (datetime.now(timezone.utc) - last_time).total_seconds() / 60
        if elapsed < config.PAIR_COOLDOWN_MINUTES:
            reason = (
                f"{signal.pair} cooldown active "
                f"({elapsed:.1f}/{config.PAIR_COOLDOWN_MINUTES} min)"
            )
            logger.info("Blocked (cooldown): %s", reason)
            return reason

    # 4) Daily cap
    today_count = storage.get_signals_today()
    if today_count >= config.MAX_SIGNALS_PER_DAY:
        reason = (
            f"Daily cap reached ({today_count}/{config.MAX_SIGNALS_PER_DAY})"
        )
        logger.info("Blocked (daily cap): %s", reason)
        return reason

    return None  # all clear
