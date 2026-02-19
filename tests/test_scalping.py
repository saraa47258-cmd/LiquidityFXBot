"""
Unit tests for: scalping engine + scalp signal generator
Run: python -m pytest tests/test_scalping.py -v
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from scalping import (
    ScalpResult,
    _ema,
    _fast_rsi,
    _fast_macd,
    _fast_stochastic,
    _fast_bollinger,
    _atr,
    _vwap,
    _micro_sr,
    _cluster,
    _fast_candle,
    _htf_trend,
    _score_scalp,
    _fmt,
    analyze_scalp,
    generate_scalp_signal,
)


# ════════════════════════════════════════════════
#  HELPERS — synthetic data
# ════════════════════════════════════════════════
def _make_df(n: int = 120, base: float = 1.08, trend: float = 0.00005) -> pd.DataFrame:
    np.random.seed(42)
    dates = pd.date_range("2026-01-01", periods=n, freq="5min")
    closes = base + np.arange(n) * trend + np.random.normal(0, 0.0003, n)
    highs = closes + np.abs(np.random.normal(0, 0.0002, n))
    lows = closes - np.abs(np.random.normal(0, 0.0002, n))
    opens = closes + np.random.normal(0, 0.0001, n)
    volume = np.random.randint(100, 5000, n).astype(float)
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": volume},
        index=dates,
    )


def _make_scalp_data():
    return {
        "1m": _make_df(200, trend=0.00002),
        "5m": _make_df(120, trend=0.00005),
        "15m": _make_df(80, trend=0.0001),
        "1h": _make_df(60, trend=0.0002),
    }


# ════════════════════════════════════════════════
#  FAST INDICATOR TESTS
# ════════════════════════════════════════════════
class TestFastIndicators:
    def test_ema_length(self):
        df = _make_df()
        ema = _ema(df["Close"], 5)
        assert len(ema) == len(df)

    def test_fast_rsi_range(self):
        df = _make_df()
        rsi = _fast_rsi(df["Close"], 5)
        valid = rsi.dropna()
        assert (valid >= 0).all() and (valid <= 100).all()

    def test_fast_macd_shapes(self):
        df = _make_df()
        line, sig, hist = _fast_macd(df["Close"])
        assert len(line) == len(df)
        assert len(hist) == len(df)

    def test_fast_stochastic_range(self):
        df = _make_df()
        k, d = _fast_stochastic(df, 5, 3)
        kv = k.dropna()
        assert (kv >= 0).all() and (kv <= 100).all()

    def test_fast_bollinger_order(self):
        df = _make_df()
        upper, mid, lower = _fast_bollinger(df["Close"], 10, 1.8)
        valid_idx = upper.dropna().index
        assert (upper[valid_idx] >= mid[valid_idx]).all()
        assert (mid[valid_idx] >= lower[valid_idx]).all()

    def test_atr_positive(self):
        df = _make_df()
        atr = _atr(df, 7)
        valid = atr.dropna()
        assert (valid > 0).all()

    def test_vwap_series(self):
        df = _make_df()
        vwap = _vwap(df)
        assert len(vwap) == len(df)
        # VWAP should be within the price range
        valid = vwap.dropna()
        assert valid.iloc[-1] > 0


# ════════════════════════════════════════════════
#  MICRO S/R + CLUSTERING TESTS
# ════════════════════════════════════════════════
class TestMicroSR:
    def test_cluster_basic(self):
        levels = [1.0800, 1.0802, 1.0801, 1.0900, 1.0901]
        result = _cluster(levels, 0.001)
        assert len(result) == 2

    def test_cluster_empty(self):
        assert _cluster([], 0.001) == []

    def test_micro_sr_returns_lists(self):
        df = _make_df(200)
        sups, ress = _micro_sr(df, window=3, pip=0.0001)
        assert isinstance(sups, list)
        assert isinstance(ress, list)

    def test_micro_sr_below_above_price(self):
        df = _make_df(200)
        price = float(df["Close"].iloc[-1])
        sups, ress = _micro_sr(df, window=3, pip=0.0001)
        for s in sups:
            assert s < price
        for r in ress:
            assert r > price


# ════════════════════════════════════════════════
#  CANDLE PATTERN TESTS
# ════════════════════════════════════════════════
class TestFastCandle:
    def test_returns_tuple(self):
        df = _make_df(10)
        pattern, bias = _fast_candle(df)
        assert pattern in ("NONE", "BULL_PIN", "BEAR_PIN",
                           "BULL_ENGULF", "BEAR_ENGULF",
                           "BULL_REVERSAL", "BEAR_REVERSAL")
        assert bias in ("NEUTRAL", "BULLISH", "BEARISH")

    def test_too_short(self):
        df = _make_df(2)
        assert _fast_candle(df) == ("NONE", "NEUTRAL")


# ════════════════════════════════════════════════
#  HTF TREND TEST
# ════════════════════════════════════════════════
class TestHTFTrend:
    def test_valid_output(self):
        data = _make_scalp_data()
        trend = _htf_trend(data)
        assert trend in ("BULLISH", "BEARISH", "NEUTRAL")


# ════════════════════════════════════════════════
#  SCALP ANALYSIS TEST
# ════════════════════════════════════════════════
class TestAnalyzeScalp:
    def test_returns_result(self):
        data = _make_scalp_data()
        r = analyze_scalp("EURUSD", data)
        assert r is not None
        assert isinstance(r, ScalpResult)
        assert r.pair == "EURUSD"
        assert r.bid > 0

    def test_no_data_returns_none(self):
        result = analyze_scalp("EURUSD", {})
        assert result is None

    def test_indicators_populated(self):
        data = _make_scalp_data()
        r = analyze_scalp("EURUSD", data)
        assert r.ema5 > 0
        assert r.ema8 > 0
        assert 0 <= r.rsi_fast <= 100
        assert r.atr > 0

    def test_ema_ribbon_value(self):
        data = _make_scalp_data()
        r = analyze_scalp("EURUSD", data)
        assert r.ema_ribbon in ("BULLISH", "BEARISH", "NEUTRAL")

    def test_vwap_pos_value(self):
        data = _make_scalp_data()
        r = analyze_scalp("EURUSD", data)
        assert r.vwap_pos in ("ABOVE", "BELOW", "AT")


# ════════════════════════════════════════════════
#  SCALP SCORING TEST
# ════════════════════════════════════════════════
class TestScalpScoring:
    def test_score_range(self):
        data = _make_scalp_data()
        r = analyze_scalp("EURUSD", data)
        buy, sell = _score_scalp(r)
        assert 0 <= buy <= 10
        assert 0 <= sell <= 10

    def test_bullish_result_bias(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.0810,
            ema_ribbon="BULLISH",
            rsi_fast=30,
            rsi_signal="NEUTRAL",
            macd_hist=0.001,
            macd_hist_prev=0.0005,
            macd_momentum="ACCEL_UP",
            stoch_k=25, stoch_d=30,
            stoch_cross="BULL_CROSS",
            vwap_pos="ABOVE",
            candle_bias="BULLISH",
            htf_trend="BULLISH",
            micro_supports=[1.0805],
            micro_resistances=[1.0830],
        )
        buy, sell = _score_scalp(r)
        assert buy > sell

    def test_bearish_result_bias(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.0810,
            ema_ribbon="BEARISH",
            rsi_fast=80,
            rsi_signal="OVERBOUGHT",
            macd_hist=-0.001,
            macd_hist_prev=-0.0005,
            macd_momentum="ACCEL_DOWN",
            stoch_k=75, stoch_d=70,
            stoch_cross="BEAR_CROSS",
            vwap_pos="BELOW",
            candle_bias="BEARISH",
            htf_trend="BEARISH",
            micro_supports=[1.0780],
            micro_resistances=[1.0812],
        )
        buy, sell = _score_scalp(r)
        assert sell > buy


# ════════════════════════════════════════════════
#  SCALP SIGNAL GENERATION
# ════════════════════════════════════════════════
class TestScalpSignalGeneration:
    def test_strong_buy_produces_signal(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.08100,
            ema_ribbon="BULLISH",
            rsi_fast=28,
            rsi_signal="OVERSOLD",
            macd_hist=0.001,
            macd_hist_prev=0.0005,
            macd_momentum="ACCEL_UP",
            stoch_k=20, stoch_d=25,
            stoch_cross="BULL_CROSS",
            bb_bounce="BOUNCE_UP",
            vwap_pos="ABOVE",
            candle_bias="BULLISH",
            candle_pattern="BULL_PIN",
            vol_ratio=2.0,
            vol_spike=True,
            htf_trend="BULLISH",
            atr=0.0010,
            micro_supports=[1.08050],
            micro_resistances=[1.08200, 1.08300],
        )
        sig = generate_scalp_signal(r)
        assert sig is not None
        assert sig["direction"] == "BUY"
        assert sig["pair"] == "EURUSD"
        assert float(sig["sl"]) < float(sig["entry"])
        assert float(sig["tp1"]) > float(sig["entry"])

    def test_strong_sell_produces_signal(self):
        r = ScalpResult(
            pair="GBPUSD",
            bid=1.30000,
            ema_ribbon="BEARISH",
            rsi_fast=78,
            rsi_signal="OVERBOUGHT",
            macd_hist=-0.001,
            macd_hist_prev=-0.0005,
            macd_momentum="ACCEL_DOWN",
            stoch_k=80, stoch_d=75,
            stoch_cross="BEAR_CROSS",
            bb_bounce="BOUNCE_DOWN",
            vwap_pos="BELOW",
            candle_bias="BEARISH",
            candle_pattern="BEAR_PIN",
            vol_ratio=2.0,
            vol_spike=True,
            htf_trend="BEARISH",
            atr=0.0012,
            micro_supports=[1.29800, 1.29700],
            micro_resistances=[1.30050],
        )
        sig = generate_scalp_signal(r)
        assert sig is not None
        assert sig["direction"] == "SELL"
        assert float(sig["sl"]) > float(sig["entry"])
        assert float(sig["tp1"]) < float(sig["entry"])

    def test_weak_score_returns_none(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.08100,
            ema_ribbon="NEUTRAL",
            rsi_fast=50,
            rsi_signal="NEUTRAL",
            macd_momentum="NONE",
            stoch_cross="NONE",
            vwap_pos="AT",
            candle_bias="NEUTRAL",
            htf_trend="NEUTRAL",
        )
        sig = generate_scalp_signal(r)
        assert sig is None

    def test_price_precision(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.08123,
            ema_ribbon="BULLISH",
            rsi_fast=25,
            rsi_signal="OVERSOLD",
            macd_hist=0.001,
            macd_hist_prev=0.0005,
            macd_momentum="ACCEL_UP",
            stoch_k=20, stoch_d=25,
            stoch_cross="BULL_CROSS",
            bb_bounce="BOUNCE_UP",
            vwap_pos="ABOVE",
            candle_bias="BULLISH",
            vol_spike=True,
            vol_ratio=2.0,
            htf_trend="BULLISH",
            atr=0.0010,
            micro_supports=[1.08080],
            micro_resistances=[1.08250],
        )
        sig = generate_scalp_signal(r)
        assert sig is not None
        # EURUSD has 5 decimal places
        assert len(sig["entry"].split(".")[-1]) == 5

    def test_sl_within_max_pips(self):
        r = ScalpResult(
            pair="EURUSD",
            bid=1.08100,
            ema_ribbon="BULLISH",
            rsi_fast=25,
            rsi_signal="OVERSOLD",
            macd_hist=0.001,
            macd_hist_prev=0.0005,
            macd_momentum="ACCEL_UP",
            stoch_k=20, stoch_d=25,
            stoch_cross="BULL_CROSS",
            bb_bounce="BOUNCE_UP",
            vwap_pos="ABOVE",
            candle_bias="BULLISH",
            vol_spike=True,
            vol_ratio=2.0,
            htf_trend="BULLISH",
            atr=0.0010,
            micro_supports=[1.08050],
            micro_resistances=[1.08200],
        )
        sig = generate_scalp_signal(r)
        assert sig is not None
        sl_dist = abs(float(sig["entry"]) - float(sig["sl"]))
        max_sl = config.PAIR_CONFIG["EURUSD"]["pip"] * config.SCALPING_MAX_SL_PIPS
        assert sl_dist <= max_sl * 1.5  # allow micro S/R snap margin


# ════════════════════════════════════════════════
#  FORMAT HELPER TEST
# ════════════════════════════════════════════════
class TestFmt:
    def test_eurusd_5_decimals(self):
        assert _fmt(1.08123, "EURUSD") == "1.08123"

    def test_usdjpy_3_decimals(self):
        assert _fmt(149.123, "USDJPY") == "149.123"

    def test_rounding(self):
        assert _fmt(1.081236789, "EURUSD") == "1.08124"
