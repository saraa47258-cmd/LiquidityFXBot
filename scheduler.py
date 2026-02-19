"""
Forex Signal Bot - Event-Driven Scheduler
═════════════════════════════════════════════════════════════════

Architecture (hybrid trigger model):

  ┌─────────────────────────────────────────────────────┐
  │  1-minute WATCHER LOOP  (lightweight, every 1 min)  │
  │  — fetches 1m data for all pairs                    │
  │  — runs trigger_detector on each pair               │
  │  — if ANY trigger fires → runs full scoring pipeline│
  │  — if no trigger → does nothing                     │
  └─────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────┐
  │  HEARTBEAT SCAN  (swing: every ANALYSIS_INTERVAL)   │
  │  — runs full multi-TF analysis + scoring            │
  │  — acts as safety net in case watcher missed a move │
  │  — signal still requires score >= threshold         │
  └─────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────────────────┐
  │  GLOBAL LOCK  (asyncio.Lock per pair)                │
  │  — prevents swing heartbeat and watcher from         │
  │    processing the same pair simultaneously           │
  │  — eliminates duplicate signal race conditions       │
  └──────────────────────────────────────────────────────┘

Signals are ONLY sent when:
  1. A trigger fires (watcher) OR heartbeat scan runs, AND
  2. Full scoring >= threshold, AND
  3. All validation + dedup rules pass.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Dict, List

import config
from market_data import fetch_pair_data, fetch_scalping_data
from technical import analyze_pair
from signal_generator import generate_signal
from scalping import analyze_scalp, generate_scalp_signal
from trigger_detector import detect_triggers

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
#  CONCURRENCY: per-pair locks
# ════════════════════════════════════════════════════════════════
_pair_locks: Dict[str, asyncio.Lock] = {}


def _get_lock(pair: str) -> asyncio.Lock:
    """Return (or create) an asyncio.Lock for *pair*."""
    if pair not in _pair_locks:
        _pair_locks[pair] = asyncio.Lock()
    return _pair_locks[pair]


def _reset_locks() -> None:
    """Clear all per-pair locks.  Used by tests to avoid cross-contamination."""
    _pair_locks.clear()


# ════════════════════════════════════════════════════════════════
#  CORE: triggered analysis (single pair)
# ════════════════════════════════════════════════════════════════
async def _run_swing_pipeline(pair: str) -> bool:
    """Run full swing analysis for one pair.  Returns True if signal sent."""
    from main import process_signal

    data = fetch_pair_data(pair)
    if data is None:
        return False

    pip = config.PAIR_CONFIG[pair]["pip"]
    analysis = analyze_pair(pair, data, pip)
    if analysis is None:
        return False

    sig = generate_signal(analysis)
    if sig is None:
        return False

    return await process_signal(**sig)


async def _run_scalp_pipeline(pair: str) -> bool:
    """Run full scalp analysis for one pair.  Returns True if signal sent."""
    from main import process_signal

    data = fetch_scalping_data(pair)
    if data is None:
        return False

    result = analyze_scalp(pair, data)
    if result is None:
        return False

    sig = generate_scalp_signal(result)
    if sig is None:
        return False

    sig["tag"] = "SCALP"
    return await process_signal(**sig)


# ════════════════════════════════════════════════════════════════
#  1-MINUTE WATCHER LOOP  (event-driven core)
# ════════════════════════════════════════════════════════════════
async def _watcher_tick() -> List[str]:
    """
    One watcher tick — fetch 1m data per pair, detect triggers,
    and only run the full scoring pipeline when a trigger fires.
    Returns list of signal descriptions sent.
    """
    sent: List[str] = []

    for pair in config.ALLOWED_PAIRS:
        try:
            # Fast fetch — only need 1m (+ 5m/15m/1h for full scalp)
            data = fetch_scalping_data(pair)
            if data is None:
                continue

            # Use the fastest available candle for trigger detection
            df_trigger = data.get("1m")
            if df_trigger is None or df_trigger.empty:
                df_trigger = data.get("5m")
            if df_trigger is None or len(df_trigger) < 25:
                continue

            triggers = detect_triggers(pair, df_trigger)
            if not triggers:
                continue   # ⬅ NO TRIGGER → NO ANALYSIS → NO MESSAGE

            trigger_kinds = [t.kind for t in triggers]
            logger.info(
                "TRIGGER FIRED %s: %s — launching full pipeline",
                pair, trigger_kinds,
            )

            lock = _get_lock(pair)
            if lock.locked():
                logger.debug("Skipping %s — pipeline already running", pair)
                continue

            async with lock:
                # Run scalp pipeline (fastest to act on)
                if config.SCALPING_ENABLED:
                    result = analyze_scalp(pair, data)
                    if result is not None:
                        sig = generate_scalp_signal(result)
                        if sig is not None:
                            sig["tag"] = "SCALP"
                            from main import process_signal
                            ok = await process_signal(**sig)
                            if ok:
                                sent.append(f"⚡ SCALP {pair} {sig['direction']}")
                                logger.info("TRIGGER→SCALP SENT: %s %s", pair, sig["direction"])

                # Also check swing opportunity
                ok = await _run_swing_pipeline(pair)
                if ok:
                    sent.append(f"SWING {pair}")

        except Exception as exc:
            logger.error("Watcher error for %s: %s", pair, exc, exc_info=True)

    return sent


async def _watcher_loop() -> None:
    """
    Lightweight 1-minute watcher.  Detects setup triggers and fires
    the full analysis only when conditions warrant it.
    """
    interval = config.TRIGGER_WATCHER_SECONDS
    logger.info(
        "Trigger watcher started — tick every %d s, vol_mult=%.1f",
        interval, config.TRIGGER_VOLUME_MULT,
    )
    while True:
        try:
            sent = await _watcher_tick()
            if sent:
                logger.info("Watcher tick results: %s", sent)
        except Exception as exc:
            logger.error("Watcher loop error: %s", exc, exc_info=True)

        await asyncio.sleep(interval)


# ════════════════════════════════════════════════════════════════
#  HEARTBEAT SCANS  (safety net, still trigger-gated on score)
# ════════════════════════════════════════════════════════════════
async def scan_all_pairs() -> List[str]:
    """
    Heartbeat swing scan — runs at ANALYSIS_INTERVAL_MINUTES.
    Acts as a safety net but still requires score >= threshold.
    No signal is sent just because the heartbeat fires.
    """
    from main import process_signal

    sent: List[str] = []
    logger.info("── Heartbeat swing scan started ──")

    for pair in config.ALLOWED_PAIRS:
        lock = _get_lock(pair)
        if lock.locked():
            logger.debug("Heartbeat skip %s — pipeline running", pair)
            continue
        async with lock:
            try:
                ok = await _run_swing_pipeline(pair)
                if ok:
                    sent.append(f"{pair} SWING")
            except Exception as exc:
                logger.error("Heartbeat error %s: %s", pair, exc, exc_info=True)

    logger.info("── Heartbeat swing done ──  sent=%d", len(sent))
    return sent


async def scan_scalping() -> List[str]:
    """
    Heartbeat scalp scan — runs at SCALPING_INTERVAL_MINUTES.
    Safety net; real scalp signals come from the watcher.
    """
    from main import process_signal

    sent: List[str] = []
    logger.info("── Heartbeat scalp scan started ──")

    for pair in config.ALLOWED_PAIRS:
        lock = _get_lock(pair)
        if lock.locked():
            continue
        async with lock:
            try:
                ok = await _run_scalp_pipeline(pair)
                if ok:
                    sent.append(f"⚡ SCALP {pair}")
            except Exception as exc:
                logger.error("Heartbeat scalp error %s: %s", pair, exc, exc_info=True)

    logger.info("── Heartbeat scalp done ──  sent=%d", len(sent))
    return sent


# ════════════════════════════════════════════════════════════════
#  LOOP WRAPPERS
# ════════════════════════════════════════════════════════════════
async def _swing_heartbeat_loop() -> None:
    """Periodic swing heartbeat (safety net)."""
    interval = config.ANALYSIS_INTERVAL_MINUTES * 60
    logger.info("Swing heartbeat — every %d min", config.ANALYSIS_INTERVAL_MINUTES)
    while True:
        try:
            await scan_all_pairs()
        except Exception as exc:
            logger.error("Swing heartbeat error: %s", exc, exc_info=True)
        await asyncio.sleep(interval)


async def _scalp_heartbeat_loop() -> None:
    """Periodic scalp heartbeat (safety net)."""
    interval = config.SCALPING_INTERVAL_MINUTES * 60
    logger.info("Scalp heartbeat — every %d min", config.SCALPING_INTERVAL_MINUTES)
    await asyncio.sleep(15)   # offset from swing
    while True:
        try:
            await scan_scalping()
        except Exception as exc:
            logger.error("Scalp heartbeat error: %s", exc, exc_info=True)
        await asyncio.sleep(interval)


# ════════════════════════════════════════════════════════════════
#  MAIN ENTRY
# ════════════════════════════════════════════════════════════════
async def run_scheduler() -> None:
    """
    Launch three concurrent loops:
      1. Trigger watcher      (every ~60 s — primary signal source)
      2. Swing heartbeat      (every ANALYSIS_INTERVAL — safety net)
      3. Scalp heartbeat      (every SCALPING_INTERVAL — safety net, if enabled)

    All loops use per-pair locks to guarantee no duplicates.
    """
    tasks = [
        asyncio.create_task(_watcher_loop()),
        asyncio.create_task(_swing_heartbeat_loop()),
    ]

    if config.SCALPING_ENABLED:
        tasks.append(asyncio.create_task(_scalp_heartbeat_loop()))
        logger.info("Scalping module ENABLED")
    else:
        logger.info("Scalping module DISABLED — watcher still monitors triggers")

    logger.info("Event-driven scheduler started — %d loops", len(tasks))
    await asyncio.gather(*tasks)
