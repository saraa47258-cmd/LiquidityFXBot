"""
Forex Signal Bot - Setup Trigger Detector
Lightweight 1-minute watcher that detects "setup triggers" on fast data.

A trigger is a *necessary* condition that must fire before the expensive
full scoring pipeline runs.  If no trigger fires, no signal is sent —
eliminating time-based spam.

Supported triggers (any one is sufficient):
    1. VOLUME_SPIKE   — current-bar volume > 2× MA(20)
    2. VWAP_CROSS     — price crossed VWAP on the latest bar
    3. SR_TOUCH       — price touched a micro S/R level (within 3 pips)
    4. BB_BREAKOUT    — price broke above BB-upper or below BB-lower
                        after a squeeze (BB width in bottom 20th pctl)
    5. EMA_CROSS      — EMA(5) crossed EMA(13) on the latest bar

Each function returns a ``Trigger`` dataclass or ``None``.
``detect_triggers()`` runs all detectors and returns the list of active
triggers (may be empty).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

import config

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
#  DATA CLASSES
# ════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Trigger:
    """One detected setup trigger."""
    kind: str          # e.g. "VOLUME_SPIKE", "VWAP_CROSS", …
    pair: str
    price: float       # price at trigger moment
    detail: str = ""   # human–readable extra info


# ════════════════════════════════════════════════════════════════
#  INDIVIDUAL DETECTORS
# ════════════════════════════════════════════════════════════════
def _volume_spike(df: pd.DataFrame, pair: str, mult: float = 2.0) -> Optional[Trigger]:
    """Volume on last closed bar > mult × SMA(20)."""
    if len(df) < 21:
        return None
    vol = df["Volume"]
    ma = vol.rolling(20).mean()
    cur = float(vol.iloc[-1])
    avg = float(ma.iloc[-1])
    if np.isnan(avg) or avg <= 0:
        return None
    ratio = cur / avg
    if ratio >= mult:
        price = float(df["Close"].iloc[-1])
        return Trigger("VOLUME_SPIKE", pair, price, f"vol_ratio={ratio:.1f}")
    return None


def _vwap_cross(df: pd.DataFrame, pair: str) -> Optional[Trigger]:
    """Price crossed VWAP between bar[-2] and bar[-1]."""
    if len(df) < 22:
        return None
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    vol = df["Volume"].replace(0, np.nan)
    cum_tp_vol = (tp * vol).cumsum()
    cum_vol = vol.cumsum()
    vwap = cum_tp_vol / cum_vol

    v_cur = float(vwap.iloc[-1])
    v_prev = float(vwap.iloc[-2])
    c_cur = float(df["Close"].iloc[-1])
    c_prev = float(df["Close"].iloc[-2])

    if np.isnan(v_cur) or np.isnan(v_prev):
        return None

    crossed_up = c_prev < v_prev and c_cur > v_cur
    crossed_down = c_prev > v_prev and c_cur < v_cur

    if crossed_up:
        return Trigger("VWAP_CROSS", pair, c_cur, "cross=UP")
    if crossed_down:
        return Trigger("VWAP_CROSS", pair, c_cur, "cross=DOWN")
    return None


def _sr_touch(
    df: pd.DataFrame, pair: str,
    supports: List[float], resistances: List[float],
    pip: float,
) -> Optional[Trigger]:
    """Price touched a micro S/R level within 3 pips on latest bar."""
    if df.empty:
        return None
    threshold = pip * 3
    price = float(df["Close"].iloc[-1])
    low = float(df["Low"].iloc[-1])
    high = float(df["High"].iloc[-1])

    for s in supports:
        if abs(low - s) <= threshold or abs(price - s) <= threshold:
            return Trigger("SR_TOUCH", pair, price, f"support={s:.5f}")

    for r in resistances:
        if abs(high - r) <= threshold or abs(price - r) <= threshold:
            return Trigger("SR_TOUCH", pair, price, f"resistance={r:.5f}")

    return None


def _bb_breakout(df: pd.DataFrame, pair: str, period: int = 10, n_std: float = 1.8) -> Optional[Trigger]:
    """
    Bollinger squeeze followed by breakout on latest bar.
    Squeeze = BB width in bottom 20th percentile of recent history.
    """
    if len(df) < max(period + 5, 35):
        return None
    close = df["Close"]
    mid = close.rolling(period).mean()
    std = close.rolling(period).std()
    upper = mid + n_std * std
    lower = mid - n_std * std

    bb_width = ((upper - lower) / mid * 100).dropna()
    if len(bb_width) < 30:
        return None

    # Check if the previous bar was in a squeeze
    prev_pctl = bb_width.rank(pct=True).iloc[-2] if len(bb_width) >= 2 else 1.0
    if prev_pctl > 0.25:
        return None     # no squeeze → no breakout trigger

    price = float(close.iloc[-1])
    bb_up = float(upper.iloc[-1])
    bb_lo = float(lower.iloc[-1])

    if np.isnan(bb_up) or np.isnan(bb_lo):
        return None

    if price > bb_up:
        return Trigger("BB_BREAKOUT", pair, price, "break=UP")
    if price < bb_lo:
        return Trigger("BB_BREAKOUT", pair, price, "break=DOWN")
    return None


def _ema_cross(df: pd.DataFrame, pair: str, fast: int = 5, slow: int = 13) -> Optional[Trigger]:
    """EMA(5) crossed EMA(13) on the latest bar."""
    if len(df) < slow + 2:
        return None
    close = df["Close"]
    ema_f = close.ewm(span=fast, adjust=False).mean()
    ema_s = close.ewm(span=slow, adjust=False).mean()

    cur_f, cur_s = float(ema_f.iloc[-1]), float(ema_s.iloc[-1])
    pre_f, pre_s = float(ema_f.iloc[-2]), float(ema_s.iloc[-2])

    if pre_f <= pre_s and cur_f > cur_s:
        return Trigger("EMA_CROSS", pair, float(close.iloc[-1]), "cross=BULL")
    if pre_f >= pre_s and cur_f < cur_s:
        return Trigger("EMA_CROSS", pair, float(close.iloc[-1]), "cross=BEAR")
    return None


# ════════════════════════════════════════════════════════════════
#  MICRO S/R — reused from scalping engine (lightweight copy)
# ════════════════════════════════════════════════════════════════
def _quick_micro_sr(df: pd.DataFrame, pip: float, window: int = 3):
    """Fast micro S/R for trigger detection (returns supports, resistances).
    
    Returns empty lists if the price range is too small to have meaningful
    structure (< 5 pips total range).
    """
    if len(df) < window * 2 + 1:
        return [], []

    # Skip if no meaningful price range
    total_range = float(df["High"].max() - df["Low"].min())
    if total_range < pip * 5:
        return [], []

    highs, lows = [], []
    h, l = df["High"].values, df["Low"].values
    for i in range(window, len(df) - window):
        if h[i] == np.max(h[i - window: i + window + 1]):
            highs.append(float(h[i]))
        if l[i] == np.min(l[i - window: i + window + 1]):
            lows.append(float(l[i]))
    # Simple clustering
    threshold = pip * 10

    def _cluster(vals):
        if not vals:
            return []
        sv = sorted(vals)
        groups = [[sv[0]]]
        for v in sv[1:]:
            if v - groups[-1][-1] <= threshold:
                groups[-1].append(v)
            else:
                groups.append([v])
        return [round(sum(g) / len(g), 6) for g in groups]

    price = float(df["Close"].iloc[-1])
    sups = sorted([s for s in _cluster(lows) if s < price], reverse=True)[:4]
    ress = sorted([r for r in _cluster(highs) if r > price])[:4]
    return sups, ress


# ════════════════════════════════════════════════════════════════
#  MAIN ENTRY POINT
# ════════════════════════════════════════════════════════════════
def detect_triggers(pair: str, df_1m: pd.DataFrame) -> List[Trigger]:
    """
    Run all lightweight detectors on the latest 1-minute (or 5-minute)
    candle data.  Returns a list of active triggers (may be empty).

    If the list is empty, the pair should be *skipped* — no full analysis.
    """
    triggers: List[Trigger] = []
    if df_1m is None or len(df_1m) < 25:
        return triggers

    pip = config.PAIR_CONFIG[pair]["pip"]

    # 1. Volume spike
    t = _volume_spike(df_1m, pair, mult=config.TRIGGER_VOLUME_MULT)
    if t:
        triggers.append(t)

    # 2. VWAP cross
    t = _vwap_cross(df_1m, pair)
    if t:
        triggers.append(t)

    # 3. S/R touch
    sups, ress = _quick_micro_sr(df_1m, pip)
    t = _sr_touch(df_1m, pair, sups, ress, pip)
    if t:
        triggers.append(t)

    # 4. BB breakout
    t = _bb_breakout(df_1m, pair)
    if t:
        triggers.append(t)

    # 5. EMA cross
    t = _ema_cross(df_1m, pair)
    if t:
        triggers.append(t)

    if triggers:
        kinds = [tr.kind for tr in triggers]
        logger.info("TRIGGERS %s: %s", pair, kinds)
    else:
        logger.debug("No triggers for %s", pair)

    return triggers
