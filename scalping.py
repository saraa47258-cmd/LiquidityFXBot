"""
Forex Signal Bot - Scalping Engine
Dedicated fast-timeframe analysis for scalping signals (1m, 5m, 15m).

Uses faster indicator periods, tighter SL/TP, and additional micro-structure
detection. Prices are output at maximum decimal precision.

Scoring system (max 10 pts):
    1. EMA ribbon (5/8/13/21)      2.0
    2. Fast RSI (5)                1.0
    3. MACD histogram momentum     1.0
    4. Stochastic %K/%D cross      1.0
    5. Bollinger squeeze/bounce    0.75
    6. VWAP position               0.75
    7. Micro S/R proximity         1.0
    8. Candle pattern (last 2-3)   0.75
    9. Volume spike confirmation   0.75
   10. Higher-TF trend alignment   1.0
       TOTAL                      10.0
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

import config

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
#  SCALP DATA CLASS
# ════════════════════════════════════════════════════════════════
@dataclass
class ScalpResult:
    """Scalping analysis for a single pair."""
    pair: str = ""
    timestamp: str = ""

    # Precise price from fastest available candle
    bid: float = 0.0       # last close on 1m (or 5m if 1m unavailable)
    spread: float = 0.0    # estimated spread in price units

    # Fast indicators (5m trigger)
    ema5: float = 0.0
    ema8: float = 0.0
    ema13: float = 0.0
    ema21: float = 0.0
    ema_ribbon: str = "NEUTRAL"      # BULLISH / BEARISH / NEUTRAL

    rsi_fast: float = 50.0           # RSI(5) on 5m
    rsi_signal: str = "NEUTRAL"

    macd_hist: float = 0.0
    macd_hist_prev: float = 0.0
    macd_momentum: str = "NONE"      # ACCEL_UP / ACCEL_DOWN / DECEL / NONE

    stoch_k: float = 50.0
    stoch_d: float = 50.0
    stoch_cross: str = "NONE"        # BULL_CROSS / BEAR_CROSS / NONE

    bb_upper: float = 0.0
    bb_lower: float = 0.0
    bb_mid: float = 0.0
    bb_squeeze: bool = False
    bb_bounce: str = "NONE"          # BOUNCE_UP / BOUNCE_DOWN / NONE

    vwap: float = 0.0
    vwap_pos: str = "ABOVE"          # ABOVE / BELOW / AT

    atr: float = 0.0

    # Micro S/R from 5m swings
    micro_supports: List[float] = field(default_factory=list)
    micro_resistances: List[float] = field(default_factory=list)

    # Candle pattern
    candle_pattern: str = "NONE"
    candle_bias: str = "NEUTRAL"

    # Volume
    vol_ratio: float = 1.0           # current / MA(20)
    vol_spike: bool = False

    # Higher-TF (15m / 1h) trend
    htf_trend: str = "NEUTRAL"


# ════════════════════════════════════════════════════════════════
#  FAST INDICATORS
# ════════════════════════════════════════════════════════════════
def _ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False).mean()


def _fast_rsi(close: pd.Series, period: int = 5) -> pd.Series:
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_g = gain.rolling(period).mean()
    avg_l = loss.rolling(period).mean()
    rs = avg_g / avg_l.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def _fast_macd(close: pd.Series):
    """MACD with faster settings: 8/17/9."""
    fast = _ema(close, 8)
    slow = _ema(close, 17)
    line = fast - slow
    sig = _ema(line, 9)
    hist = line - sig
    return line, sig, hist


def _fast_stochastic(df: pd.DataFrame, k: int = 5, d: int = 3):
    low_min = df["Low"].rolling(k).min()
    high_max = df["High"].rolling(k).max()
    denom = high_max - low_min
    sk = 100 * (df["Close"] - low_min) / denom.replace(0, np.nan)
    sd = sk.rolling(d).mean()
    return sk, sd


def _fast_bollinger(close: pd.Series, period: int = 10, n_std: float = 1.8):
    mid = close.rolling(period).mean()
    std = close.rolling(period).std()
    upper = mid + n_std * std
    lower = mid - n_std * std
    return upper, mid, lower


def _atr(df: pd.DataFrame, period: int = 7) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"].shift(1)
    tr = pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _vwap(df: pd.DataFrame) -> pd.Series:
    """Session VWAP — resets daily."""
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    vol = df["Volume"].replace(0, np.nan)
    cum_tp_vol = (tp * vol).cumsum()
    cum_vol = vol.cumsum()
    return cum_tp_vol / cum_vol


def _micro_sr(df: pd.DataFrame, window: int = 3, pip: float = 0.0001):
    """Detect very short-range swing points on 5m data."""
    highs, lows = [], []
    h, l = df["High"].values, df["Low"].values
    for i in range(window, len(df) - window):
        if h[i] == np.max(h[i - window: i + window + 1]):
            highs.append(float(h[i]))
        if l[i] == np.min(l[i - window: i + window + 1]):
            lows.append(float(l[i]))

    # Cluster within 10 pips
    threshold = pip * 10
    supports = _cluster(lows, threshold)
    resistances = _cluster(highs, threshold)

    price = float(df["Close"].iloc[-1])
    supports = sorted([s for s in supports if s < price], reverse=True)[:4]
    resistances = sorted([r for r in resistances if r > price])[:4]
    return supports, resistances


def _cluster(levels: List[float], threshold: float) -> List[float]:
    if not levels:
        return []
    sl = sorted(levels)
    clusters: List[List[float]] = [[sl[0]]]
    for v in sl[1:]:
        if v - clusters[-1][-1] <= threshold:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return [round(sum(c) / len(c), 6) for c in clusters]


def _fast_candle(df: pd.DataFrame) -> Tuple[str, str]:
    """Detect quick reversal patterns on last 2-3 bars."""
    if len(df) < 3:
        return "NONE", "NEUTRAL"

    o, h, l, c = df["Open"].values, df["High"].values, df["Low"].values, df["Close"].values
    body = abs(c[-1] - o[-1])
    rng = h[-1] - l[-1]
    if rng == 0:
        return "NONE", "NEUTRAL"
    body_ratio = body / rng

    upper_wick = h[-1] - max(o[-1], c[-1])
    lower_wick = min(o[-1], c[-1]) - l[-1]

    # Pin bar (long wick)
    if body_ratio < 0.30:
        if lower_wick > body * 2.5 and upper_wick < body * 0.8:
            return "BULL_PIN", "BULLISH"
        if upper_wick > body * 2.5 and lower_wick < body * 0.8:
            return "BEAR_PIN", "BEARISH"

    # Engulfing
    prev_body = abs(c[-2] - o[-2])
    if body > prev_body * 1.3:
        if c[-2] < o[-2] and c[-1] > o[-1] and c[-1] > o[-2] and o[-1] < c[-2]:
            return "BULL_ENGULF", "BULLISH"
        if c[-2] > o[-2] and c[-1] < o[-1] and c[-1] < o[-2] and o[-1] > c[-2]:
            return "BEAR_ENGULF", "BEARISH"

    # Two-bar reversal
    if c[-2] < o[-2] and c[-1] > o[-1] and c[-1] > h[-2]:
        return "BULL_REVERSAL", "BULLISH"
    if c[-2] > o[-2] and c[-1] < o[-1] and c[-1] < l[-2]:
        return "BEAR_REVERSAL", "BEARISH"

    return "NONE", "NEUTRAL"


# ════════════════════════════════════════════════════════════════
#  HTF TREND (15m / 1h EMA alignment)
# ════════════════════════════════════════════════════════════════
def _htf_trend(data: Dict[str, pd.DataFrame]) -> str:
    """Check 15m and 1h for trend agreement."""
    bull, bear = 0, 0
    for tf in ("15m", "1h"):
        df = data.get(tf)
        if df is None or len(df) < 50:
            continue
        close = df["Close"]
        e9 = float(_ema(close, 9).iloc[-1])
        e21 = float(_ema(close, 21).iloc[-1])
        s50 = float(close.rolling(50).mean().iloc[-1])
        price = float(close.iloc[-1])
        if price > e9 > e21 > s50:
            bull += 1
        elif price < e9 < e21 < s50:
            bear += 1
    if bull >= 1:
        return "BULLISH"
    if bear >= 1:
        return "BEARISH"
    return "NEUTRAL"


# ════════════════════════════════════════════════════════════════
#  MAIN SCALP ANALYSIS
# ════════════════════════════════════════════════════════════════
def analyze_scalp(pair: str, data: Dict[str, pd.DataFrame]) -> Optional[ScalpResult]:
    """
    Run the full scalping analysis.  Trigger timeframe = 5m.
    Falls back to 15m if 5m is unavailable.
    """
    trigger = data.get("5m")
    if trigger is None or len(trigger) < 30:
        trigger = data.get("15m")
    if trigger is None or len(trigger) < 30:
        return None

    pc = config.PAIR_CONFIG[pair]
    pip = pc["pip"]

    r = ScalpResult(pair=pair, timestamp=datetime.now(timezone.utc).isoformat())

    # --- Precise price from fastest candle ---
    fastest = data.get("1m")
    if fastest is not None and not fastest.empty:
        r.bid = float(fastest["Close"].iloc[-1])
    else:
        r.bid = float(trigger["Close"].iloc[-1])

    r.spread = pip * pc.get("spread_pips", 1.0)

    close = trigger["Close"]

    # --- EMA Ribbon 5/8/13/21 ---
    r.ema5 = float(_ema(close, 5).iloc[-1])
    r.ema8 = float(_ema(close, 8).iloc[-1])
    r.ema13 = float(_ema(close, 13).iloc[-1])
    r.ema21 = float(_ema(close, 21).iloc[-1])

    if r.bid > r.ema5 > r.ema8 > r.ema13 > r.ema21:
        r.ema_ribbon = "BULLISH"
    elif r.bid < r.ema5 < r.ema8 < r.ema13 < r.ema21:
        r.ema_ribbon = "BEARISH"
    else:
        r.ema_ribbon = "NEUTRAL"

    # --- Fast RSI(5) ---
    rsi_s = _fast_rsi(close, 5)
    r.rsi_fast = float(rsi_s.iloc[-1]) if not np.isnan(rsi_s.iloc[-1]) else 50.0
    if r.rsi_fast < 25:
        r.rsi_signal = "OVERSOLD"
    elif r.rsi_fast > 75:
        r.rsi_signal = "OVERBOUGHT"
    else:
        r.rsi_signal = "NEUTRAL"

    # --- Fast MACD (8/17/9) ---
    _, _, mh = _fast_macd(close)
    r.macd_hist = float(mh.iloc[-1]) if not np.isnan(mh.iloc[-1]) else 0.0
    r.macd_hist_prev = float(mh.iloc[-2]) if len(mh) >= 2 and not np.isnan(mh.iloc[-2]) else 0.0

    if r.macd_hist > 0 and r.macd_hist > r.macd_hist_prev:
        r.macd_momentum = "ACCEL_UP"
    elif r.macd_hist < 0 and r.macd_hist < r.macd_hist_prev:
        r.macd_momentum = "ACCEL_DOWN"
    elif abs(r.macd_hist) < abs(r.macd_hist_prev):
        r.macd_momentum = "DECEL"
    else:
        r.macd_momentum = "NONE"

    # --- Fast Stochastic (5,3) ---
    sk, sd = _fast_stochastic(trigger, k=5, d=3)
    r.stoch_k = float(sk.iloc[-1]) if not np.isnan(sk.iloc[-1]) else 50.0
    r.stoch_d = float(sd.iloc[-1]) if not np.isnan(sd.iloc[-1]) else 50.0

    if len(sk) >= 2 and len(sd) >= 2:
        prev_k = float(sk.iloc[-2]) if not np.isnan(sk.iloc[-2]) else 50.0
        prev_d = float(sd.iloc[-2]) if not np.isnan(sd.iloc[-2]) else 50.0
        if prev_k <= prev_d and r.stoch_k > r.stoch_d and r.stoch_k < 30:
            r.stoch_cross = "BULL_CROSS"
        elif prev_k >= prev_d and r.stoch_k < r.stoch_d and r.stoch_k > 70:
            r.stoch_cross = "BEAR_CROSS"

    # --- Bollinger Bands (10, 1.8) ---
    bu, bm, bl = _fast_bollinger(close, 10, 1.8)
    r.bb_upper = float(bu.iloc[-1]) if not np.isnan(bu.iloc[-1]) else 0.0
    r.bb_mid = float(bm.iloc[-1]) if not np.isnan(bm.iloc[-1]) else 0.0
    r.bb_lower = float(bl.iloc[-1]) if not np.isnan(bl.iloc[-1]) else 0.0

    # Squeeze detection
    if r.bb_upper > 0 and r.bb_lower > 0:
        bb_width = (r.bb_upper - r.bb_lower) / r.bb_mid * 100
        bb_widths = ((bu - bl) / bm * 100).dropna()
        if len(bb_widths) > 30:
            pctl = bb_widths.rank(pct=True).iloc[-1]
            r.bb_squeeze = pctl < 0.20

        # Bounce
        if r.bid <= r.bb_lower + pip * 3:
            r.bb_bounce = "BOUNCE_UP"
        elif r.bid >= r.bb_upper - pip * 3:
            r.bb_bounce = "BOUNCE_DOWN"

    # --- ATR (7-period, fast) ---
    atr_s = _atr(trigger, 7)
    r.atr = float(atr_s.iloc[-1]) if not np.isnan(atr_s.iloc[-1]) else pip * 10

    # --- VWAP ---
    vwap_s = _vwap(trigger)
    r.vwap = float(vwap_s.iloc[-1]) if not np.isnan(vwap_s.iloc[-1]) else r.bid
    if r.bid > r.vwap + pip * 3:
        r.vwap_pos = "ABOVE"
    elif r.bid < r.vwap - pip * 3:
        r.vwap_pos = "BELOW"
    else:
        r.vwap_pos = "AT"

    # --- Micro S/R ---
    r.micro_supports, r.micro_resistances = _micro_sr(trigger, window=3, pip=pip)

    # --- Candle pattern ---
    r.candle_pattern, r.candle_bias = _fast_candle(trigger)

    # --- Volume ---
    vol = trigger["Volume"]
    vol_ma = vol.rolling(20).mean()
    if not vol_ma.empty and not np.isnan(vol_ma.iloc[-1]) and vol_ma.iloc[-1] > 0:
        r.vol_ratio = float(vol.iloc[-1] / vol_ma.iloc[-1])
    r.vol_spike = r.vol_ratio > 1.8

    # --- HTF trend ---
    r.htf_trend = _htf_trend(data)

    logger.info(
        "SCALP %s  bid=%.5f  ribbon=%s  RSI=%.1f  MACD=%s  stoch=%s  HTF=%s",
        pair, r.bid, r.ema_ribbon, r.rsi_fast, r.macd_momentum, r.stoch_cross, r.htf_trend,
    )
    return r


# ════════════════════════════════════════════════════════════════
#  SCALP SCORING  (max 10 pts)
# ════════════════════════════════════════════════════════════════
def _score_scalp(r: ScalpResult) -> Tuple[float, float]:
    """Return (buy_score, sell_score) for scalping context."""
    buy, sell = 0.0, 0.0

    # 1. EMA ribbon (0-2.0)
    if r.ema_ribbon == "BULLISH":
        buy += 2.0
    elif r.ema_ribbon == "BEARISH":
        sell += 2.0
    else:
        # Partial: bid above or below ema13
        if r.bid > r.ema13:
            buy += 0.6
        elif r.bid < r.ema13:
            sell += 0.6

    # 2. Fast RSI (0-1.0)
    if r.rsi_signal == "OVERSOLD":
        buy += 1.0
    elif r.rsi_signal == "OVERBOUGHT":
        sell += 1.0
    elif r.rsi_fast < 45:
        sell += 0.3
    elif r.rsi_fast > 55:
        buy += 0.3

    # 3. MACD momentum (0-1.0)
    if r.macd_momentum == "ACCEL_UP":
        buy += 1.0
    elif r.macd_momentum == "ACCEL_DOWN":
        sell += 1.0
    elif r.macd_hist > 0:
        buy += 0.3
    elif r.macd_hist < 0:
        sell += 0.3

    # 4. Stochastic cross (0-1.0)
    if r.stoch_cross == "BULL_CROSS":
        buy += 1.0
    elif r.stoch_cross == "BEAR_CROSS":
        sell += 1.0
    else:
        if r.stoch_k > r.stoch_d and r.stoch_k < 80:
            buy += 0.3
        elif r.stoch_k < r.stoch_d and r.stoch_k > 20:
            sell += 0.3

    # 5. Bollinger (0-0.75)
    if r.bb_bounce == "BOUNCE_UP":
        buy += 0.75
    elif r.bb_bounce == "BOUNCE_DOWN":
        sell += 0.75
    if r.bb_squeeze:
        if buy > sell:
            buy += 0.25
        elif sell > buy:
            sell += 0.25

    # 6. VWAP (0-0.75)
    if r.vwap_pos == "ABOVE":
        buy += 0.75
    elif r.vwap_pos == "BELOW":
        sell += 0.75

    # 7. Micro S/R proximity (0-1.0)
    pip = config.PAIR_CONFIG[r.pair]["pip"]
    near = pip * 10
    if r.micro_supports:
        dist = r.bid - r.micro_supports[0]
        if 0 < dist < near:
            buy += 1.0
        elif 0 < dist < near * 2:
            buy += 0.4
    if r.micro_resistances:
        dist = r.micro_resistances[0] - r.bid
        if 0 < dist < near:
            sell += 1.0
        elif 0 < dist < near * 2:
            sell += 0.4

    # 8. Candle pattern (0-0.75)
    if r.candle_bias == "BULLISH":
        buy += 0.75
    elif r.candle_bias == "BEARISH":
        sell += 0.75

    # 9. Volume spike (0-0.75)
    if r.vol_spike:
        if buy > sell:
            buy += 0.75
        elif sell > buy:
            sell += 0.75
    elif r.vol_ratio > 1.2:
        if buy > sell:
            buy += 0.3
        elif sell > buy:
            sell += 0.3

    # 10. HTF alignment (0-1.0)
    if r.htf_trend == "BULLISH":
        buy += 1.0
    elif r.htf_trend == "BEARISH":
        sell += 1.0

    return min(buy, 10.0), min(sell, 10.0)


# ════════════════════════════════════════════════════════════════
#  SCALP SIGNAL GENERATION
# ════════════════════════════════════════════════════════════════
def _fmt(price: float, pair: str) -> str:
    """Format price at maximum precision for the pair."""
    dec = config.PAIR_CONFIG[pair]["decimals"]
    return f"{price:.{dec}f}"


def generate_scalp_signal(r: ScalpResult) -> Optional[Dict[str, str]]:
    """
    Score the scalp analysis and, if strong enough, produce a signal.
    Uses tighter SL/TP than swing signals.
    """
    buy_score, sell_score = _score_scalp(r)
    threshold = config.SCALPING_MIN_SCORE

    logger.info(
        "SCALP SCORE %s  BUY=%.1f  SELL=%.1f  thr=%.1f",
        r.pair, buy_score, sell_score, threshold,
    )

    if buy_score >= threshold and buy_score > sell_score:
        direction = "BUY"
        score = buy_score
    elif sell_score >= threshold and sell_score > buy_score:
        direction = "SELL"
        score = sell_score
    else:
        return None

    pair = r.pair
    pip = config.PAIR_CONFIG[pair]["pip"]
    price = r.bid
    atr = r.atr

    # SL distance: ATR-based, clamped to min/max pips
    sl_dist = atr * config.SCALPING_ATR_SL_MULT
    max_sl = pip * config.SCALPING_MAX_SL_PIPS
    min_sl = pip * config.SCALPING_MIN_SL_PIPS
    sl_dist = max(min(sl_dist, max_sl), min_sl)

    if direction == "BUY":
        entry = price
        sl = price - sl_dist

        # Snap SL below micro support if within range
        if r.micro_supports:
            s0 = r.micro_supports[0]
            if 0 < (price - s0) < sl_dist * 1.3:
                sl = s0 - pip * 2

        risk = entry - sl
        tp1 = entry + risk * config.SCALPING_TP1_RR
        tp2 = entry + risk * config.SCALPING_TP2_RR
        tp3 = entry + risk * config.SCALPING_TP3_RR

        # Cap TPs at micro resistance
        if r.micro_resistances:
            if r.micro_resistances[0] < tp1:
                tp1 = r.micro_resistances[0] - pip
            if len(r.micro_resistances) > 1 and r.micro_resistances[1] < tp2:
                tp2 = r.micro_resistances[1] - pip

    else:  # SELL
        entry = price
        sl = price + sl_dist

        if r.micro_resistances:
            r0 = r.micro_resistances[0]
            if 0 < (r0 - price) < sl_dist * 1.3:
                sl = r0 + pip * 2

        risk = sl - entry
        tp1 = entry - risk * config.SCALPING_TP1_RR
        tp2 = entry - risk * config.SCALPING_TP2_RR
        tp3 = entry - risk * config.SCALPING_TP3_RR

        if r.micro_supports:
            if r.micro_supports[0] > tp1:
                tp1 = r.micro_supports[0] + pip
            if len(r.micro_supports) > 1 and r.micro_supports[1] > tp2:
                tp2 = r.micro_supports[1] + pip

    # Sort TPs
    if direction == "BUY":
        tp1, tp2, tp3 = sorted([tp1, tp2, tp3])
    else:
        tp1, tp2, tp3 = sorted([tp1, tp2, tp3], reverse=True)

    sig = {
        "pair": pair,
        "direction": direction,
        "entry": _fmt(entry, pair),
        "sl": _fmt(sl, pair),
        "tp1": _fmt(tp1, pair),
        "tp2": _fmt(tp2, pair),
        "tp3": _fmt(tp3, pair),
    }

    logger.info(
        "SCALP SIGNAL  %s %s  score=%.1f  entry=%s  sl=%s  tp1=%s tp2=%s tp3=%s",
        pair, direction, score, sig["entry"], sig["sl"], sig["tp1"], sig["tp2"], sig["tp3"],
    )
    return sig
