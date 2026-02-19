"""
Forex Signal Bot - Main Entry Point
Orchestrates parsing → validation → dedup → storage → Telegram delivery.
Starts the market-analysis scheduler for automated signal generation.
"""
from __future__ import annotations

import asyncio
import logging
import sys

import config
import storage
from parser import parse_signal, Signal
from validator import validate_signal
from signal_id import generate_signal_id
from deduplication import check_duplicate
from telegram_sender import send_signal

# ──────────────────────────────────────────────
#  LOGGING
# ──────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
#  PIPELINE
# ──────────────────────────────────────────────
async def process_signal(
    pair: str,
    direction: str,
    entry: str,
    sl: str,
    tp1: str,
    tp2: str,
    tp3: str,
    tag: str = "",
) -> bool:
    """
    Full signal pipeline.  Returns ``True`` if the signal was sent.

    Steps:
        1. Parse & normalise
        2. Validate price logic
        3. Generate deterministic Signal ID
        4. Anti-duplication checks
        5. Store in DB
        6. Send to Telegram
        7. Mark as sent
    """

    # 1. Parse
    signal = parse_signal(pair, direction, entry, sl, tp1, tp2, tp3, tag=tag)
    if signal is None:
        logger.warning("Signal rejected at parse stage")
        return False

    # 2. Validate
    result = validate_signal(signal)
    if not result.valid:
        logger.warning("Signal rejected at validation: %s", result.reason)
        return False

    # 3. Signal ID
    sig_id = generate_signal_id(
        signal.pair, signal.direction, signal.entry,
        signal.sl, signal.tp1, signal.tp2, signal.tp3,
    )
    logger.info("Generated Signal ID: %s", sig_id)

    # 4. Dedup
    block_reason = check_duplicate(signal, sig_id)
    if block_reason:
        logger.info("Signal blocked: %s", block_reason)
        return False

    # 5. Store
    stored = storage.insert_signal(
        signal_id=sig_id,
        pair=signal.pair,
        direction=signal.direction,
        entry=signal.entry,
        sl=signal.sl,
        tp1=signal.tp1,
        tp2=signal.tp2,
        tp3=signal.tp3,
    )
    if not stored:
        logger.warning("Signal could not be stored (possible race-condition dup)")
        return False

    # 6. Send
    message = signal.format_message()
    sent = await send_signal(message)

    # 7. Mark sent
    if sent:
        storage.mark_sent(sig_id)

    return sent


# ──────────────────────────────────────────────
#  CLI ENTRY POINT
# ──────────────────────────────────────────────
def main() -> None:
    """Initialise DB and start the automated scheduler."""
    storage.init_db()
    logger.info("Forex Signal Bot starting — automated mode")

    from scheduler import run_scheduler
    asyncio.run(run_scheduler())


if __name__ == "__main__":
    main()
