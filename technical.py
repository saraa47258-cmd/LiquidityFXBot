"""
Forex Signal Bot - Technical Analysis Engine
Computes indicators, support/resistance, trendlines, liquidity zones,
candlestick patterns, market structure and multi-timeframe confluence.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
#  DATA CLASSES
# ════════════════════════════════════════════════════════════════
@dataclass
class TimeframeResult:
    """Analysis output for ONE timeframe."""
    tf: str = ""
    price: float = 0.0

    # --- Moving Averages ---
    ema9: float = 0.0
    ema21: float = 0.0
    ema55: float = 0.0
    sma50: float = 0.0
    sma200: float = 0.0
    ma_trend: str = "NEUTRAL"          # BULLISH / BEARISH / NEUTRAL

    # --- RSI ---
    rsi: float = 50.0
    rsi_signal: str = "NEUTRAL"        # OVERSOLD / OVERBOUGHT / NEUTRAL

    # --- MACD ---
    macd_line: float = 0.0
    macd_signal: float = 0.0
    macd_hist: float = 0.0
    macd_cross: str = "NONE"           # BULLISH_CROSS / BEARISH_CROSS / NONE

    # --- Bollinger Bands ---
    bb_upper: float = 0.0
    bb_mid: float = 0.0
    bb_lower: float = 0.0
    bb_width: float = 0.0
    bb_pos: str = "MIDDLE"             # ABOVE / NEAR_UPPER / MIDDLE / NEAR_LOWER / BELOW
    bb_squeeze: bool = False

    # --- Stochastic ---
    stoch_k: float = 50.0
    stoch_d: float = 50.0
    stoch_signal: str = "NEUTRAL"

    # --- ADX ---
    adx: float = 0.0
    plus_di: float = 0.0
    minus_di: float = 0.0
    adx_label: str = "WEAK"            # STRONG / MODERATE / WEAK

    # --- ATR ---
    atr: float = 0.0

    # --- Ichimoku ---
    ichi_tenkan: float = 0.0
    ichi_kijun: float = 0.0
    ichi_senkou_a: float = 0.0
    ichi_senkou_b: float = 0.0
    ichi_signal: str = "NEUTRAL"

    # --- Support / Resistance ---
    supports: List[float] = field(default_factory=list)
    resistances: List[float] = field(default_factory=list)

    # --- Trendline ---
    tl_direction: str = "NONE"         # UP / DOWN / NONE
    tl_slope: float = 0.0
    tl_current_value: float = 0.0

    # --- Liquidity ---
    liquidity_zones: List[Tuple[float, float]] = field(default_factory=list)

    # --- Market Structure ---
    structure: str = "NEUTRAL"         # HH_HL / LH_LL / RANGE / NEUTRAL

    # --- Candlestick ---
    candle_pattern: str = "NONE"
    candle_bias: str = "NEUTRAL"       # BULLISH / BEARISH / NEUTRAL


@dataclass
class PairAnalysis:
    """Multi-timeframe analysis for one pair."""
    pair: str = ""
    timestamp: str = ""
    tf_results: Dict[str, TimeframeResult] = field(default_factory=dict)

    # Overall confluence
    overall_trend: str = "NEUTRAL"
    trend_alignment: float = 0.0       # 0-100
    session: str = ""                  # TOKYO / LONDON / NEW_YORK / OFF


# ════════════════════════════════════════════════════════════════
#  INDICATOR CALCULATIONS
# ════════════════════════════════════════════════════════════════
def _ema(s: pd.Series, span: int) -> pd.Series:
    return s.ewm(span=span, adjust=False).mean()


def _sma(s: pd.Series, window: int) -> pd.Series:
    return s.rolling(window=window).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_g = gain.rolling(window=period).mean()
    avg_l = loss.rolling(window=period).mean()
    rs = avg_g / avg_l.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def _macd(close: pd.Series) -> Tuple[pd.Series, pd.Series, pd.Series]:
    fast = _ema(close, 12)
    slow = _ema(close, 26)
    line = fast - slow
    sig = _ema(line, 9)
    hist = line - sig
    return line, sig, hist


def _bollinger(close: pd.Series, period: int = 20, n_std: float = 2.0):
    mid = _sma(close, period)
    std = close.rolling(window=period).std()
    upper = mid + n_std * std
    lower = mid - n_std * std
    width = ((upper - lower) / mid) * 100
    return upper, mid, lower, width


def _stochastic(df: pd.DataFrame, k: int = 14, d: int = 3):
    low_min = df["Low"].rolling(k).min()
    high_max = df["High"].rolling(k).max()
    denom = high_max - low_min
    stoch_k = 100 * (df["Close"] - low_min) / denom.replace(0, np.nan)
    stoch_d = stoch_k.rolling(d).mean()
    return stoch_k, stoch_d


def _adx(df: pd.DataFrame, period: int = 14):
    high, low, close = df["High"], df["Low"], df["Close"]
    plus_dm = high.diff().clip(lower=0)
    minus_dm = (-low.diff()).clip(lower=0)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(period).mean()
    plus_di = 100 * plus_dm.rolling(period).mean() / atr.replace(0, np.nan)
    minus_di = 100 * minus_dm.rolling(period).mean() / atr.replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx_val = dx.rolling(period).mean()
    return adx_val, plus_di, minus_di


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"].shift(1)
    tr = pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _ichimoku(df: pd.DataFrame):
    h, l = df["High"], df["Low"]
    tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
    return tenkan, kijun, senkou_a, senkou_b


# ════════════════════════════════════════════════════════════════
#  SUPPORT / RESISTANCE
# ════════════════════════════════════════════════════════════════
def _swing_points(df: pd.DataFrame, window: int = 5):
    """Detect local swing highs/lows using a rolling window."""
    highs, lows = [], []
    h, l = df["High"].values, df["Low"].values
    for i in range(window, len(df) - window):
        if h[i] == np.max(h[i - window: i + window + 1]):
            highs.append(float(h[i]))
        if l[i] == np.min(l[i - window: i + window + 1]):
            lows.append(float(l[i]))
    return highs, lows


def _cluster_levels(levels: List[float], threshold: float) -> List[float]:
    """Merge nearby price levels into clusters, return cluster centres."""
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


def _pivot_points(df: pd.DataFrame):
    """Classic pivot points from last completed candle."""
    h = float(df["High"].iloc[-2])
    l = float(df["Low"].iloc[-2])
    c = float(df["Close"].iloc[-2])
    pivot = (h + l + c) / 3
    r1 = 2 * pivot - l
    r2 = pivot + (h - l)
    r3 = h + 2 * (pivot - l)
    s1 = 2 * pivot - h
    s2 = pivot - (h - l)
    s3 = l - 2 * (h - pivot)
    return [s3, s2, s1], [r1, r2, r3]


def _calc_sr(df: pd.DataFrame, pip: float):
    """Combine swing-based and pivot-based S/R into sorted lists."""
    swing_highs, swing_lows = _swing_points(df, window=5)
    threshold = pip * 20  # cluster within 20 pips
    supports = _cluster_levels(swing_lows, threshold)
    resistances = _cluster_levels(swing_highs, threshold)

    try:
        piv_s, piv_r = _pivot_points(df)
        supports = _cluster_levels(supports + piv_s, threshold)
        resistances = _cluster_levels(resistances + piv_r, threshold)
    except Exception:
        pass

    price = float(df["Close"].iloc[-1])
    supports = sorted([s for s in supports if s < price], reverse=True)[:5]
    resistances = sorted([r for r in resistances if r > price])[:5]
    return supports, resistances


# ════════════════════════════════════════════════════════════════
#  TRENDLINE
# ════════════════════════════════════════════════════════════════
def _detect_trendline(df: pd.DataFrame, pip: float):
    """
    Fit a linear trend through recent swing lows (ascending) or
    swing highs (descending).  Returns (direction, slope, current_value).
    """
    highs_vals, lows_vals = [], []
    window = 5
    h_arr, l_arr = df["High"].values, df["Low"].values
    for i in range(window, len(df) - window):
        if h_arr[i] == np.max(h_arr[i - window: i + window + 1]):
            highs_vals.append((i, float(h_arr[i])))
        if l_arr[i] == np.min(l_arr[i - window: i + window + 1]):
            lows_vals.append((i, float(l_arr[i])))

    last_idx = len(df) - 1
    direction, slope, cur_val = "NONE", 0.0, 0.0

    # Try ascending trendline (through lows)
    if len(lows_vals) >= 3:
        pts = lows_vals[-5:]
        xs = np.array([p[0] for p in pts], dtype=float)
        ys = np.array([p[1] for p in pts])
        coeffs = np.polyfit(xs, ys, 1)
        s = coeffs[0]
        v = np.polyval(coeffs, last_idx)
        if s > pip:  # positive slope
            direction, slope, cur_val = "UP", float(s), float(v)

    # Try descending trendline (through highs) if no uptrend found
    if direction == "NONE" and len(highs_vals) >= 3:
        pts = highs_vals[-5:]
        xs = np.array([p[0] for p in pts], dtype=float)
        ys = np.array([p[1] for p in pts])
        coeffs = np.polyfit(xs, ys, 1)
        s = coeffs[0]
        v = np.polyval(coeffs, last_idx)
        if s < -pip:
            direction, slope, cur_val = "DOWN", float(s), float(v)

    return direction, slope, cur_val


# ════════════════════════════════════════════════════════════════
#  LIQUIDITY ZONES
# ════════════════════════════════════════════════════════════════
def _liquidity_zones(df: pd.DataFrame, pip: float) -> List[Tuple[float, float]]:
    """
    Detect liquidity / consolidation zones where price spent significant time.
    Returns list of (low, high) tuples.
    """
    zones: List[Tuple[float, float]] = []
    closes = df["Close"].values
    window = 20
    threshold = pip * 30  # narrow range = consolidation

    for i in range(window, len(df)):
        chunk = closes[i - window: i]
        rng = float(np.max(chunk) - np.min(chunk))
        if rng <= threshold:
            lo = float(np.min(chunk))
            hi = float(np.max(chunk))
            zones.append((round(lo, 6), round(hi, 6)))

    # Deduplicate overlapping zones
    if not zones:
        return []
    zones.sort()
    merged: List[Tuple[float, float]] = [zones[0]]
    for lo, hi in zones[1:]:
        if lo <= merged[-1][1] + pip * 5:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged[-5:]  # keep most recent


# ════════════════════════════════════════════════════════════════
#  MARKET STRUCTURE  (HH/HL vs LH/LL)
# ════════════════════════════════════════════════════════════════
def _market_structure(df: pd.DataFrame) -> str:
    highs_vals, lows_vals = [], []
    window = 5
    h_arr, l_arr = df["High"].values, df["Low"].values
    for i in range(window, len(df) - window):
        if h_arr[i] == np.max(h_arr[i - window: i + window + 1]):
            highs_vals.append(float(h_arr[i]))
        if l_arr[i] == np.min(l_arr[i - window: i + window + 1]):
            lows_vals.append(float(l_arr[i]))

    if len(highs_vals) < 3 or len(lows_vals) < 3:
        return "NEUTRAL"

    rh = highs_vals[-3:]
    rl = lows_vals[-3:]

    hh = rh[-1] > rh[-2] > rh[-3]
    hl = rl[-1] > rl[-2] > rl[-3]
    lh = rh[-1] < rh[-2] < rh[-3]
    ll = rl[-1] < rl[-2] < rl[-3]

    if hh and hl:
        return "HH_HL"
    if lh and ll:
        return "LH_LL"
    if not hh and not lh:
        return "RANGE"
    return "NEUTRAL"


# ════════════════════════════════════════════════════════════════
#  CANDLESTICK PATTERNS
# ════════════════════════════════════════════════════════════════
def _candle_patterns(df: pd.DataFrame) -> Tuple[str, str]:
    """Detect the most recent candlestick pattern on the last 3 bars."""
    if len(df) < 3:
        return "NONE", "NEUTRAL"

    o = df["Open"].values
    h = df["High"].values
    l = df["Low"].values
    c = df["Close"].values

    # Last bar
    body = abs(c[-1] - o[-1])
    rng = h[-1] - l[-1]
    if rng == 0:
        return "NONE", "NEUTRAL"
    body_ratio = body / rng

    upper_wick = h[-1] - max(o[-1], c[-1])
    lower_wick = min(o[-1], c[-1]) - l[-1]

    # --- Pin Bar / Hammer / Shooting Star ---
    if body_ratio < 0.35:
        if lower_wick > body * 2 and upper_wick < body:
            return "HAMMER", "BULLISH"
        if upper_wick > body * 2 and lower_wick < body:
            return "SHOOTING_STAR", "BEARISH"
        if upper_wick > body * 1.5 and lower_wick > body * 1.5:
            return "DOJI", "NEUTRAL"

    # --- Engulfing ---
    prev_body = abs(c[-2] - o[-2])
    if body > prev_body * 1.2:
        if c[-2] < o[-2] and c[-1] > o[-1] and c[-1] > o[-2] and o[-1] < c[-2]:
            return "BULLISH_ENGULFING", "BULLISH"
        if c[-2] > o[-2] and c[-1] < o[-1] and c[-1] < o[-2] and o[-1] > c[-2]:
            return "BEARISH_ENGULFING", "BEARISH"

    # --- Morning / Evening Star (3-bar) ---
    mid_body = abs(c[-2] - o[-2])
    mid_range = h[-2] - l[-2]
    if mid_range > 0 and mid_body / mid_range < 0.3:
        if c[-3] < o[-3] and c[-1] > o[-1] and c[-1] > (o[-3] + c[-3]) / 2:
            return "MORNING_STAR", "BULLISH"
        if c[-3] > o[-3] and c[-1] < o[-1] and c[-1] < (o[-3] + c[-3]) / 2:
            return "EVENING_STAR", "BEARISH"

    # --- Three White Soldiers / Three Black Crows ---
    if all(c[i] > o[i] for i in (-1, -2, -3)) and c[-1] > c[-2] > c[-3]:
        return "THREE_WHITE_SOLDIERS", "BULLISH"
    if all(c[i] < o[i] for i in (-1, -2, -3)) and c[-1] < c[-2] < c[-3]:
        return "THREE_BLACK_CROWS", "BEARISH"

    return "NONE", "NEUTRAL"


# ════════════════════════════════════════════════════════════════
#  SESSION DETECTION
# ════════════════════════════════════════════════════════════════
def _current_session() -> str:
    hour = datetime.now(timezone.utc).hour
    if 0 <= hour < 9:
        return "TOKYO"
    if 7 <= hour < 16:
        return "LONDON"
    if 12 <= hour < 21:
        return "NEW_YORK"
    return "OFF"


# ════════════════════════════════════════════════════════════════
#  SINGLE TIMEFRAME ANALYSIS
# ════════════════════════════════════════════════════════════════
def analyze_timeframe(df: pd.DataFrame, tf: str, pip: float) -> Optional[TimeframeResult]:
    """Run every indicator on one timeframe DataFrame."""
    if df is None or len(df) < 55:
        return None

    r = TimeframeResult(tf=tf)
    close = df["Close"]
    r.price = float(close.iloc[-1])

    # --- Moving Averages ---
    r.ema9 = float(_ema(close, 9).iloc[-1])
    r.ema21 = float(_ema(close, 21).iloc[-1])
    r.ema55 = float(_ema(close, 55).iloc[-1])
    r.sma50 = float(_sma(close, 50).iloc[-1])
    sma200 = _sma(close, 200)
    r.sma200 = float(sma200.iloc[-1]) if len(close) >= 200 else r.sma50

    if r.price > r.ema9 > r.ema21 > r.sma50:
        r.ma_trend = "BULLISH"
    elif r.price < r.ema9 < r.ema21 < r.sma50:
        r.ma_trend = "BEARISH"
    else:
        r.ma_trend = "NEUTRAL"

    # --- RSI ---
    rsi_s = _rsi(close)
    r.rsi = float(rsi_s.iloc[-1]) if not np.isnan(rsi_s.iloc[-1]) else 50.0
    if r.rsi < 30:
        r.rsi_signal = "OVERSOLD"
    elif r.rsi > 70:
        r.rsi_signal = "OVERBOUGHT"
    else:
        r.rsi_signal = "NEUTRAL"

    # --- MACD ---
    ml, ms, mh = _macd(close)
    r.macd_line = float(ml.iloc[-1])
    r.macd_signal = float(ms.iloc[-1])
    r.macd_hist = float(mh.iloc[-1])
    if len(mh) >= 2:
        prev_hist = float(mh.iloc[-2])
        if prev_hist <= 0 < r.macd_hist:
            r.macd_cross = "BULLISH_CROSS"
        elif prev_hist >= 0 > r.macd_hist:
            r.macd_cross = "BEARISH_CROSS"

    # --- Bollinger Bands ---
    bu, bm, bl, bw = _bollinger(close)
    r.bb_upper = float(bu.iloc[-1])
    r.bb_mid = float(bm.iloc[-1])
    r.bb_lower = float(bl.iloc[-1])
    r.bb_width = float(bw.iloc[-1]) if not np.isnan(bw.iloc[-1]) else 0.0
    # Squeeze: width in bottom 20% of its own 120-bar range
    if len(bw.dropna()) > 120:
        pct = bw.dropna().rolling(120).apply(lambda x: (x.iloc[-1] - x.min()) / (x.max() - x.min() + 1e-10), raw=False)
        if not pct.empty and not np.isnan(pct.iloc[-1]):
            r.bb_squeeze = float(pct.iloc[-1]) < 0.20

    bb_range = r.bb_upper - r.bb_lower
    if bb_range > 0:
        pos_pct = (r.price - r.bb_lower) / bb_range
        if pos_pct > 1.0:
            r.bb_pos = "ABOVE"
        elif pos_pct > 0.80:
            r.bb_pos = "NEAR_UPPER"
        elif pos_pct < 0.0:
            r.bb_pos = "BELOW"
        elif pos_pct < 0.20:
            r.bb_pos = "NEAR_LOWER"
        else:
            r.bb_pos = "MIDDLE"

    # --- Stochastic ---
    sk, sd = _stochastic(df)
    r.stoch_k = float(sk.iloc[-1]) if not np.isnan(sk.iloc[-1]) else 50.0
    r.stoch_d = float(sd.iloc[-1]) if not np.isnan(sd.iloc[-1]) else 50.0
    if r.stoch_k < 20 and r.stoch_d < 20:
        r.stoch_signal = "OVERSOLD"
    elif r.stoch_k > 80 and r.stoch_d > 80:
        r.stoch_signal = "OVERBOUGHT"
    else:
        r.stoch_signal = "NEUTRAL"

    # --- ADX ---
    adx_s, pdi, mdi = _adx(df)
    r.adx = float(adx_s.iloc[-1]) if not np.isnan(adx_s.iloc[-1]) else 0.0
    r.plus_di = float(pdi.iloc[-1]) if not np.isnan(pdi.iloc[-1]) else 0.0
    r.minus_di = float(mdi.iloc[-1]) if not np.isnan(mdi.iloc[-1]) else 0.0
    if r.adx > 40:
        r.adx_label = "STRONG"
    elif r.adx > 25:
        r.adx_label = "MODERATE"
    else:
        r.adx_label = "WEAK"

    # --- ATR ---
    atr_s = _atr(df)
    r.atr = float(atr_s.iloc[-1]) if not np.isnan(atr_s.iloc[-1]) else 0.0

    # --- Ichimoku ---
    if len(df) >= 80:
        tenkan, kijun, sa, sb = _ichimoku(df)
        r.ichi_tenkan = float(tenkan.iloc[-1]) if not np.isnan(tenkan.iloc[-1]) else 0.0
        r.ichi_kijun = float(kijun.iloc[-1]) if not np.isnan(kijun.iloc[-1]) else 0.0
        idx_sa = min(len(sa) - 1, len(df) - 1)
        idx_sb = min(len(sb) - 1, len(df) - 1)
        r.ichi_senkou_a = float(sa.iloc[idx_sa]) if not np.isnan(sa.iloc[idx_sa]) else 0.0
        r.ichi_senkou_b = float(sb.iloc[idx_sb]) if not np.isnan(sb.iloc[idx_sb]) else 0.0
        cloud_top = max(r.ichi_senkou_a, r.ichi_senkou_b)
        cloud_bot = min(r.ichi_senkou_a, r.ichi_senkou_b)
        if r.price > cloud_top and r.ichi_tenkan > r.ichi_kijun:
            r.ichi_signal = "BULLISH"
        elif r.price < cloud_bot and r.ichi_tenkan < r.ichi_kijun:
            r.ichi_signal = "BEARISH"
        else:
            r.ichi_signal = "NEUTRAL"

    # --- Support / Resistance ---
    r.supports, r.resistances = _calc_sr(df, pip)

    # --- Trendline ---
    r.tl_direction, r.tl_slope, r.tl_current_value = _detect_trendline(df, pip)

    # --- Liquidity ---
    r.liquidity_zones = _liquidity_zones(df, pip)

    # --- Market Structure ---
    r.structure = _market_structure(df)

    # --- Candle Patterns ---
    r.candle_pattern, r.candle_bias = _candle_patterns(df)

    return r


# ════════════════════════════════════════════════════════════════
#  MULTI-TIMEFRAME CONFLUENCE
# ════════════════════════════════════════════════════════════════
def analyze_pair(pair: str, data: Dict[str, pd.DataFrame], pip: float) -> Optional[PairAnalysis]:
    """
    Run analysis on every available timeframe for *pair* and compute
    overall confluence.
    """
    pa = PairAnalysis(
        pair=pair,
        timestamp=datetime.now(timezone.utc).isoformat(),
        session=_current_session(),
    )

    for tf_name, df in data.items():
        result = analyze_timeframe(df, tf_name, pip)
        if result:
            pa.tf_results[tf_name] = result

    if not pa.tf_results:
        return None

    # Trend alignment across timeframes (weight: 1D > 4H > 1H > 15m)
    weights = {"1d": 4, "4h": 3, "1h": 2, "15m": 1}
    bull_score, bear_score, total_w = 0.0, 0.0, 0.0
    for tf, w in weights.items():
        r = pa.tf_results.get(tf)
        if not r:
            continue
        total_w += w
        if r.ma_trend == "BULLISH":
            bull_score += w
        elif r.ma_trend == "BEARISH":
            bear_score += w

    if total_w > 0:
        alignment = max(bull_score, bear_score) / total_w * 100
        pa.trend_alignment = round(alignment, 1)
        if bull_score > bear_score:
            pa.overall_trend = "BULLISH"
        elif bear_score > bull_score:
            pa.overall_trend = "BEARISH"
        else:
            pa.overall_trend = "NEUTRAL"

    logger.info(
        "%s  trend=%s  alignment=%.0f%%  session=%s  TFs=%s",
        pair, pa.overall_trend, pa.trend_alignment, pa.session,
        list(pa.tf_results.keys()),
    )
    return pa
