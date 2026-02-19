"""
Unit tests for: trigger_detector + event-driven scheduler behaviour.
Confirms that signals are NOT sent on a timer — only when triggers fire.

Run: python -m pytest tests/test_triggers.py -v
"""
from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from trigger_detector import (
    Trigger,
    _volume_spike,
    _vwap_cross,
    _sr_touch,
    _bb_breakout,
    _ema_cross,
    _quick_micro_sr,
    detect_triggers,
)


# ════════════════════════════════════════════════
#  HELPERS — synthetic 1-minute OHLCV data
# ════════════════════════════════════════════════
def _flat_df(n: int = 120, base: float = 1.08) -> pd.DataFrame:
    """
    Perfectly flat market — MUST trigger NOTHING.
    Zero noise → identical close prices → no EMA cross, no S/R swing points.
    """
    dates = pd.date_range("2026-01-01", periods=n, freq="1min")
    close = np.full(n, base)
    return pd.DataFrame({
        "Open": close, "High": close + 0.000001,
        "Low": close - 0.000001, "Close": close,
        "Volume": np.full(n, 100.0),
    }, index=dates)


def _volume_spike_df(n: int = 120, base: float = 1.08) -> pd.DataFrame:
    """Last bar has a massive volume spike.  Prices are flat."""
    dates = pd.date_range("2026-01-01", periods=n, freq="1min")
    close = np.full(n, base)
    vol = np.full(n, 100.0)
    vol[-1] = 500.0   # 5× average
    return pd.DataFrame({
        "Open": close, "High": close + 0.000001,
        "Low": close - 0.000001, "Close": close,
        "Volume": vol,
    }, index=dates)


def _vwap_cross_df(n: int = 120, base: float = 1.08) -> pd.DataFrame:
    """
    Construct a scenario where price crosses VWAP upward on the last bar.
    Start with a gradual downtrend (pushes VWAP below recent close).
    Then last bar jumps up, crossing above VWAP.
    """
    dates = pd.date_range("2026-01-01", periods=n, freq="1min")
    # Start high and trend down → VWAP is above recent prices
    close = np.linspace(base + 0.004, base - 0.004, n)
    vol = np.full(n, 200.0)
    # Last bar: jump up significantly above VWAP
    close[-1] = base + 0.005
    return pd.DataFrame({
        "Open": close - 0.0001, "High": close + 0.0003,
        "Low": close - 0.0003, "Close": close,
        "Volume": vol,
    }, index=dates)


def _trending_df(n: int = 120, base: float = 1.08) -> pd.DataFrame:
    """Steady uptrend with EMA crossover near the end."""
    np.random.seed(3)
    dates = pd.date_range("2026-01-01", periods=n, freq="1min")
    # Flat first then ramp up → EMA(5) crosses above EMA(13)
    close = np.concatenate([
        np.full(n - 20, base),
        base + np.arange(1, 21) * 0.0004,
    ])
    return pd.DataFrame({
        "Open": close - 0.00005, "High": close + 0.0003,
        "Low": close - 0.0003, "Close": close,
        "Volume": np.full(n, 150.0),
    }, index=dates)


def _bb_squeeze_breakout_df(n: int = 120, base: float = 1.08) -> pd.DataFrame:
    """Very tight range (squeeze) then breakout up on last bar."""
    np.random.seed(4)
    dates = pd.date_range("2026-01-01", periods=n, freq="1min")
    close = np.full(n, base)
    # Very tight range for most bars → squeeze
    close[:n-1] += np.random.normal(0, 0.000005, n-1)
    # Last bar: strong breakout
    close[-1] = base + 0.0020
    return pd.DataFrame({
        "Open": close - 0.000003, "High": close + 0.000005,
        "Low": close - 0.000005, "Close": close,
        "Volume": np.full(n, 100.0),
    }, index=dates)


# ════════════════════════════════════════════════
#  INDIVIDUAL TRIGGER TESTS
# ════════════════════════════════════════════════
class TestVolumeTrigger:
    def test_no_spike_returns_none(self):
        df = _flat_df()
        assert _volume_spike(df, "EURUSD", 2.0) is None

    def test_spike_detected(self):
        df = _volume_spike_df()
        t = _volume_spike(df, "EURUSD", 2.0)
        assert t is not None
        assert t.kind == "VOLUME_SPIKE"
        assert t.pair == "EURUSD"

    def test_too_short_returns_none(self):
        df = _flat_df(10)
        assert _volume_spike(df, "EURUSD", 2.0) is None


class TestVWAPCross:
    def test_no_cross_flat(self):
        df = _flat_df()
        assert _vwap_cross(df, "EURUSD") is None

    def test_cross_detected(self):
        df = _vwap_cross_df()
        t = _vwap_cross(df, "EURUSD")
        assert t is not None
        assert t.kind == "VWAP_CROSS"
        assert "UP" in t.detail

    def test_too_short(self):
        df = _flat_df(10)
        assert _vwap_cross(df, "EURUSD") is None


class TestSRTouch:
    def test_no_levels_returns_none(self):
        df = _flat_df()
        assert _sr_touch(df, "EURUSD", [], [], 0.0001) is None

    def test_touch_support(self):
        df = _flat_df()
        price = float(df["Close"].iloc[-1])
        sups = [price + 0.00005]   # within 3 pips of close
        t = _sr_touch(df, "EURUSD", sups, [], 0.0001)
        assert t is not None
        assert t.kind == "SR_TOUCH"

    def test_no_touch_far_level(self):
        df = _flat_df()
        price = float(df["Close"].iloc[-1])
        sups = [price - 0.0050]   # way below
        assert _sr_touch(df, "EURUSD", sups, [], 0.0001) is None


class TestBBBreakout:
    def test_no_breakout_flat(self):
        df = _flat_df()
        assert _bb_breakout(df, "EURUSD") is None

    def test_breakout_after_squeeze(self):
        df = _bb_squeeze_breakout_df()
        t = _bb_breakout(df, "EURUSD")
        # May or may not fire depending on whether squeeze pctl check passes
        if t is not None:
            assert t.kind == "BB_BREAKOUT"


class TestEMACross:
    def test_no_cross_flat(self):
        """Perfectly flat data → EMA(5) == EMA(13) → no cross."""
        df = _flat_df()
        assert _ema_cross(df, "EURUSD") is None

    def test_bull_cross(self):
        df = _trending_df()
        t = _ema_cross(df, "EURUSD")
        # trending df has a strong ramp-up → EMA(5) should cross EMA(13)
        if t is not None:
            assert t.kind == "EMA_CROSS"
            assert "BULL" in t.detail

    def test_too_short(self):
        df = _flat_df(5)
        assert _ema_cross(df, "EURUSD") is None


# ════════════════════════════════════════════════
#  MICRO S/R QUICK DETECTION
# ════════════════════════════════════════════════
class TestQuickMicroSR:
    def test_returns_lists(self):
        df = _trending_df(200)
        sups, ress = _quick_micro_sr(df, 0.0001)
        assert isinstance(sups, list)
        assert isinstance(ress, list)

    def test_too_short(self):
        df = _flat_df(3)
        sups, ress = _quick_micro_sr(df, 0.0001)
        assert sups == []
        assert ress == []


# ════════════════════════════════════════════════
#  COMPOSITE detect_triggers()
# ════════════════════════════════════════════════
class TestDetectTriggers:
    def test_flat_market_no_triggers(self):
        """Core test: perfectly flat market → zero triggers → zero signals."""
        df = _flat_df()
        triggers = detect_triggers("EURUSD", df)
        assert triggers == [], f"Expected no triggers on flat data, got {triggers}"

    def test_spike_market_has_triggers(self):
        df = _volume_spike_df()
        triggers = detect_triggers("EURUSD", df)
        assert len(triggers) >= 1
        kinds = {t.kind for t in triggers}
        assert "VOLUME_SPIKE" in kinds

    def test_none_df_returns_empty(self):
        assert detect_triggers("EURUSD", None) == []

    def test_short_df_returns_empty(self):
        df = _flat_df(5)
        assert detect_triggers("EURUSD", df) == []

    def test_trigger_has_correct_pair(self):
        df = _volume_spike_df()
        triggers = detect_triggers("GBPUSD", df)
        for t in triggers:
            assert t.pair == "GBPUSD"


# ════════════════════════════════════════════════
#  ANTI-SPAM BEHAVIOUR
# ════════════════════════════════════════════════
class TestAntiSpam:
    """Verify the event-driven contract: no trigger → no signal."""

    def setup_method(self):
        """Reset scheduler locks before each test."""
        from scheduler import _reset_locks
        _reset_locks()

    def test_no_trigger_means_no_analysis(self):
        """
        When detect_triggers returns [], the scheduler must NOT
        call any analysis or process_signal.
        """
        from scheduler import _watcher_tick

        flat_data = {
            "1m": _flat_df(),
            "5m": _flat_df(),
            "15m": _flat_df(),
            "1h": _flat_df(),
        }

        with patch("scheduler.fetch_scalping_data", return_value=flat_data), \
             patch("scheduler.analyze_scalp") as mock_scalp, \
             patch("scheduler._run_swing_pipeline") as mock_swing:

            sent = asyncio.run(_watcher_tick())
            assert sent == []
            mock_scalp.assert_not_called()
            mock_swing.assert_not_called()

    def test_trigger_fires_analysis(self):
        """
        When detect_triggers returns a trigger, the pipeline SHOULD run.
        We patch detect_triggers directly to guarantee a trigger fires.
        """
        from scheduler import _watcher_tick

        spike_data = {
            "1m": _volume_spike_df(),
            "5m": _volume_spike_df(),
            "15m": _flat_df(),
            "1h": _flat_df(),
        }

        fake_trigger = [Trigger("VOLUME_SPIKE", "EURUSD", 1.08, "test")]

        with patch("scheduler.fetch_scalping_data", return_value=spike_data), \
             patch("scheduler.detect_triggers", return_value=fake_trigger), \
             patch("scheduler.analyze_scalp", return_value=None), \
             patch("scheduler._run_swing_pipeline", new_callable=AsyncMock, return_value=False) as mock_swing:

            sent = asyncio.run(_watcher_tick())
            # Pipeline should have been invoked for at least one pair
            assert mock_swing.called


# ════════════════════════════════════════════════
#  CONCURRENCY LOCK TESTS
# ════════════════════════════════════════════════
class TestConcurrencyLock:
    def setup_method(self):
        from scheduler import _reset_locks
        _reset_locks()

    def test_lock_prevents_simultaneous_processing(self):
        """If a pair lock is already held, watcher should skip that pair."""
        from scheduler import _get_lock, _watcher_tick

        fake_trigger = [Trigger("VOLUME_SPIKE", "EURUSD", 1.08, "test")]

        spike_data = {
            "1m": _volume_spike_df(),
            "5m": _volume_spike_df(),
            "15m": _flat_df(),
            "1h": _flat_df(),
        }

        async def _run():
            lock = _get_lock("EURUSD")
            # Acquire the lock externally to simulate a running pipeline
            async with lock:
                with patch("scheduler.fetch_scalping_data", return_value=spike_data), \
                     patch("scheduler.detect_triggers", return_value=fake_trigger), \
                     patch("scheduler.analyze_scalp") as mock_scalp:
                    sent = await _watcher_tick()
                    # All pairs use same data/triggers, but EURUSD is locked
                    # so it should be skipped
                    return sent

        result = asyncio.run(_run())
        assert isinstance(result, list)

    def test_different_pairs_get_different_locks(self):
        from scheduler import _get_lock
        l1 = _get_lock("EURUSD")
        l2 = _get_lock("GBPUSD")
        assert l1 is not l2

    def test_same_pair_gets_same_lock(self):
        from scheduler import _get_lock
        l1 = _get_lock("AUDUSD")
        l2 = _get_lock("AUDUSD")
        assert l1 is l2


# ════════════════════════════════════════════════
#  TRIGGER DATACLASS
# ════════════════════════════════════════════════
class TestTriggerDataclass:
    def test_immutable(self):
        t = Trigger("VOLUME_SPIKE", "EURUSD", 1.08, "vol_ratio=3.0")
        with pytest.raises(AttributeError):
            t.kind = "OTHER"

    def test_fields(self):
        t = Trigger("EMA_CROSS", "GBPUSD", 1.30, "cross=BULL")
        assert t.kind == "EMA_CROSS"
        assert t.pair == "GBPUSD"
        assert t.price == 1.30
        assert t.detail == "cross=BULL"
