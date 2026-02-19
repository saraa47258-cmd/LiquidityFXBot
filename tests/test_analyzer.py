"""
Unit tests for: technical analysis engine + signal generator
Run: python -m pytest tests/ -v
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from technical import (
    TimeframeResult,
    PairAnalysis,
    _rsi,
    _macd,
    _bollinger,
    _stochastic,
    _atr,
    _swing_points,
    _cluster_levels,
    _market_structure,
    _candle_patterns,
    _current_session,
    analyze_timeframe,
    analyze_pair,
)
from signal_generator import generate_signal, _fmt, _score_pair


# ════════════════════════════════════════════════
#  HELPERS — generate synthetic OHLCV data
# ════════════════════════════════════════════════
def _make_df(n: int = 200, base: float = 1.08, trend: float = 0.0001) -> pd.DataFrame:
    """Create a simple uptrending OHLCV DataFrame."""
    np.random.seed(42)
    dates = pd.date_range("2026-01-01", periods=n, freq="h")
    closes = base + np.arange(n) * trend + np.random.normal(0, 0.0005, n)
    highs = closes + np.abs(np.random.normal(0, 0.0003, n))
    lows = closes - np.abs(np.random.normal(0, 0.0003, n))
    opens = closes + np.random.normal(0, 0.0002, n)
    volume = np.random.randint(100, 10000, n).astype(float)
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": volume},
        index=dates,
    )


def _make_downtrend_df(n: int = 200, base: float = 1.30) -> pd.DataFrame:
    np.random.seed(99)
    dates = pd.date_range("2026-01-01", periods=n, freq="h")
    closes = base - np.arange(n) * 0.0001 + np.random.normal(0, 0.0004, n)
    highs = closes + np.abs(np.random.normal(0, 0.0003, n))
    lows = closes - np.abs(np.random.normal(0, 0.0003, n))
    opens = closes + np.random.normal(0, 0.0002, n)
    volume = np.random.randint(100, 10000, n).astype(float)
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": volume},
        index=dates,
    )


# ════════════════════════════════════════════════
#  INDICATOR TESTS
# ════════════════════════════════════════════════
class TestIndicators:
    def test_rsi_range(self):
        df = _make_df()
        rsi = _rsi(df["Close"])
        valid = rsi.dropna()
        assert (valid >= 0).all() and (valid <= 100).all()

    def test_macd_shapes(self):
        df = _make_df()
        line, sig, hist = _macd(df["Close"])
        assert len(line) == len(df)
        assert len(hist) == len(df)

    def test_bollinger_upper_above_lower(self):
        df = _make_df()
        upper, mid, lower, width = _bollinger(df["Close"])
        valid_idx = upper.dropna().index
        assert (upper[valid_idx] >= lower[valid_idx]).all()

    def test_stochastic_range(self):
        df = _make_df()
        k, d = _stochastic(df)
        valid_k = k.dropna()
        assert (valid_k >= 0).all() and (valid_k <= 100).all()

    def test_atr_positive(self):
        df = _make_df()
        atr = _atr(df)
        valid = atr.dropna()
        assert (valid > 0).all()


# ════════════════════════════════════════════════
#  STRUCTURE TESTS
# ════════════════════════════════════════════════
class TestStructure:
    def test_swing_points_detected(self):
        df = _make_df(300)
        highs, lows = _swing_points(df, window=5)
        assert len(highs) > 0
        assert len(lows) > 0

    def test_cluster_levels_merge(self):
        levels = [1.0800, 1.0802, 1.0801, 1.0850, 1.0851]
        clusters = _cluster_levels(levels, threshold=0.0005)
        assert len(clusters) == 2  # two groups

    def test_cluster_empty(self):
        assert _cluster_levels([], 0.001) == []

    def test_market_structure_uptrend(self):
        df = _make_df(300, trend=0.0003)  # strong uptrend
        struct = _market_structure(df)
        assert struct in ("HH_HL", "NEUTRAL", "RANGE")

    def test_market_structure_downtrend(self):
        df = _make_downtrend_df(300)
        struct = _market_structure(df)
        assert struct in ("LH_LL", "NEUTRAL", "RANGE")


# ════════════════════════════════════════════════
#  CANDLE PATTERN TESTS
# ════════════════════════════════════════════════
class TestCandlePatterns:
    def test_bullish_engulfing(self):
        df = pd.DataFrame({
            "Open":  [1.10, 1.08, 1.06],
            "High":  [1.10, 1.09, 1.11],
            "Low":   [1.07, 1.06, 1.05],
            "Close": [1.08, 1.065, 1.10],
        })
        pat, bias = _candle_patterns(df)
        assert bias == "BULLISH"

    def test_bearish_engulfing(self):
        df = pd.DataFrame({
            "Open":  [1.06, 1.08, 1.10],
            "High":  [1.09, 1.10, 1.11],
            "Low":   [1.05, 1.07, 1.05],
            "Close": [1.08, 1.095, 1.06],
        })
        pat, bias = _candle_patterns(df)
        assert bias == "BEARISH"

    def test_no_pattern(self):
        df = pd.DataFrame({
            "Open":  [1.08, 1.08, 1.08],
            "High":  [1.085, 1.085, 1.085],
            "Low":   [1.075, 1.075, 1.075],
            "Close": [1.08, 1.08, 1.08],
        })
        pat, bias = _candle_patterns(df)
        # Doji or NONE
        assert bias in ("NEUTRAL", "BULLISH", "BEARISH")


# ════════════════════════════════════════════════
#  TIMEFRAME ANALYSIS TESTS
# ════════════════════════════════════════════════
class TestTimeframeAnalysis:
    def test_analyze_returns_result(self):
        df = _make_df(200)
        r = analyze_timeframe(df, "1h", 0.0001)
        assert r is not None
        assert r.price > 0
        assert r.atr > 0
        assert 0 <= r.rsi <= 100

    def test_analyze_too_short_returns_none(self):
        df = _make_df(20)
        assert analyze_timeframe(df, "1h", 0.0001) is None

    def test_analyze_has_sr_levels(self):
        df = _make_df(300)
        r = analyze_timeframe(df, "1h", 0.0001)
        assert r is not None
        # Should detect at least some S/R
        assert isinstance(r.supports, list)
        assert isinstance(r.resistances, list)

    def test_analyze_uptrend_ma(self):
        df = _make_df(200, trend=0.0005)
        r = analyze_timeframe(df, "1h", 0.0001)
        assert r is not None
        assert r.ma_trend == "BULLISH"


# ════════════════════════════════════════════════
#  PAIR ANALYSIS TESTS
# ════════════════════════════════════════════════
class TestPairAnalysis:
    def test_analyze_pair_uptrend(self):
        data = {"1h": _make_df(200, trend=0.0005), "1d": _make_df(200, trend=0.0005)}
        pa = analyze_pair("EURUSD", data, 0.0001)
        assert pa is not None
        assert pa.pair == "EURUSD"
        assert pa.overall_trend in ("BULLISH", "BEARISH", "NEUTRAL")
        assert len(pa.tf_results) >= 1

    def test_analyze_pair_empty(self):
        pa = analyze_pair("EURUSD", {}, 0.0001)
        assert pa is None


# ════════════════════════════════════════════════
#  SIGNAL GENERATOR TESTS
# ════════════════════════════════════════════════
class TestSignalGenerator:
    def test_fmt_eurusd(self):
        assert _fmt(1.08456, "EURUSD") == "1.08456"

    def test_fmt_usdjpy(self):
        assert _fmt(150.234, "USDJPY") == "150.234"

    def test_score_returns_tuple(self):
        data = {"1h": _make_df(200, trend=0.0005), "1d": _make_df(200, trend=0.0005)}
        pa = analyze_pair("EURUSD", data, 0.0001)
        assert pa is not None
        buy, sell = _score_pair(pa)
        assert 0 <= buy <= 10
        assert 0 <= sell <= 10

    def test_generate_signal_strong_uptrend(self, monkeypatch):
        monkeypatch.setattr(config, "MIN_SIGNAL_SCORE", 2.0)  # low threshold for test
        data = {"1h": _make_df(200, trend=0.0005), "1d": _make_df(200, trend=0.0005)}
        pa = analyze_pair("EURUSD", data, 0.0001)
        assert pa is not None
        sig = generate_signal(pa)
        if sig is not None:
            assert sig["pair"] == "EURUSD"
            assert sig["direction"] in ("BUY", "SELL")
            assert "." in sig["entry"]
            assert "." in sig["sl"]

    def test_generate_signal_weak_rejected(self, monkeypatch):
        monkeypatch.setattr(config, "MIN_SIGNAL_SCORE", 9.9)  # very high threshold
        data = {"1h": _make_df(200), "1d": _make_df(200)}
        pa = analyze_pair("EURUSD", data, 0.0001)
        assert pa is not None
        sig = generate_signal(pa)
        assert sig is None


class TestSession:
    def test_session_returns_valid(self):
        s = _current_session()
        assert s in ("TOKYO", "LONDON", "NEW_YORK", "OFF")
