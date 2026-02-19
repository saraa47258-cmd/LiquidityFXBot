"""
Forex Signal Bot - Signal Generator (Scoring Engine)
Scores a PairAnalysis with a 10-point confluence system and produces
signal parameters ready for process_signal().
"""
from __future__ import annotations

import logging
from typing import Dict, Optional

import config
from technical import PairAnalysis, TimeframeResult

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
#  PRICE FORMATTER
# ════════════════════════════════════════════════════════════════
def _fmt(price: float, pair: str) -> str:
    """Format a float to the pair's decimal precision."""
    dec = config.PAIR_CONFIG[pair]["decimals"]
    return f"{price:.{dec}f}"


# ════════════════════════════════════════════════════════════════
#  SCORING ENGINE  (max 10 pts per direction)
# ════════════════════════════════════════════════════════════════
#
#  Component                 Max pts
#  ─────────────────────────────────
#  1. Trend alignment (MTF)    2.0
#  2. MA alignment (1H)        1.5
#  3. RSI                      1.0
#  4. MACD                     1.0
#  5. Stochastic               0.5
#  6. Bollinger Bands          0.5
#  7. ADX trend strength       0.5
#  8. S/R proximity            1.0
#  9. Trendline respect        1.0
# 10. Market structure         1.0
#     TOTAL                   10.0


def _score_pair(pa: PairAnalysis) -> tuple[float, float]:
    """Return (buy_score, sell_score) in range [0, 10]."""
    buy, sell = 0.0, 0.0

    # Trigger timeframe: prefer 1h, fallback to 4h
    tr: Optional[TimeframeResult] = pa.tf_results.get("1h") or pa.tf_results.get("4h")
    if tr is None:
        return 0.0, 0.0

    # ── 1. Multi-TF trend alignment (0-2) ──
    if pa.overall_trend == "BULLISH":
        buy += min(pa.trend_alignment / 50.0, 2.0)     # 100% → 2.0
    elif pa.overall_trend == "BEARISH":
        sell += min(pa.trend_alignment / 50.0, 2.0)

    # ── 2. MA alignment on trigger TF (0-1.5) ──
    if tr.ma_trend == "BULLISH":
        buy += 1.5
    elif tr.ma_trend == "BEARISH":
        sell += 1.5
    else:
        # Partial credit
        if tr.price > tr.ema21:
            buy += 0.5
        elif tr.price < tr.ema21:
            sell += 0.5

    # ── 3. RSI (0-1.0) ──
    if tr.rsi_signal == "OVERSOLD":
        buy += 1.0
    elif tr.rsi_signal == "OVERBOUGHT":
        sell += 1.0
    elif 40 <= tr.rsi <= 55:
        # Neutral zone, slight benefit to existing trend
        if pa.overall_trend == "BULLISH":
            buy += 0.3
        elif pa.overall_trend == "BEARISH":
            sell += 0.3

    # ── 4. MACD (0-1.0) ──
    if tr.macd_cross == "BULLISH_CROSS":
        buy += 1.0
    elif tr.macd_cross == "BEARISH_CROSS":
        sell += 1.0
    else:
        if tr.macd_hist > 0:
            buy += 0.4
        elif tr.macd_hist < 0:
            sell += 0.4

    # ── 5. Stochastic (0-0.5) ──
    if tr.stoch_signal == "OVERSOLD":
        buy += 0.5
    elif tr.stoch_signal == "OVERBOUGHT":
        sell += 0.5
    else:
        if tr.stoch_k > tr.stoch_d:
            buy += 0.2
        elif tr.stoch_k < tr.stoch_d:
            sell += 0.2

    # ── 6. Bollinger Bands (0-0.5) ──
    if tr.bb_pos in ("BELOW", "NEAR_LOWER"):
        buy += 0.5
    elif tr.bb_pos in ("ABOVE", "NEAR_UPPER"):
        sell += 0.5
    if tr.bb_squeeze:
        # Squeeze amplifies the dominant direction
        if buy > sell:
            buy += 0.25
        elif sell > buy:
            sell += 0.25

    # ── 7. ADX (0-0.5) ──
    if tr.adx_label in ("STRONG", "MODERATE"):
        if tr.plus_di > tr.minus_di:
            buy += 0.5
        elif tr.minus_di > tr.plus_di:
            sell += 0.5

    # ── 8. S/R proximity (0-1.0) ──
    pip = config.PAIR_CONFIG[pa.pair]["pip"]
    near_dist = pip * 30  # within 30 pips
    if tr.supports:
        dist_to_support = tr.price - tr.supports[0]
        if 0 < dist_to_support < near_dist:
            buy += 1.0
        elif dist_to_support < near_dist * 2:
            buy += 0.5
    if tr.resistances:
        dist_to_resist = tr.resistances[0] - tr.price
        if 0 < dist_to_resist < near_dist:
            sell += 1.0
        elif dist_to_resist < near_dist * 2:
            sell += 0.5

    # ── 9. Trendline respect (0-1.0) ──
    if tr.tl_direction == "UP" and tr.tl_current_value > 0:
        dist = tr.price - tr.tl_current_value
        if 0 < dist < near_dist:
            buy += 1.0
        elif 0 < dist < near_dist * 3:
            buy += 0.4
    elif tr.tl_direction == "DOWN" and tr.tl_current_value > 0:
        dist = tr.tl_current_value - tr.price
        if 0 < dist < near_dist:
            sell += 1.0
        elif 0 < dist < near_dist * 3:
            sell += 0.4

    # ── 10. Market structure (0-1.0) ──
    if tr.structure == "HH_HL":
        buy += 1.0
    elif tr.structure == "LH_LL":
        sell += 1.0
    elif tr.structure == "RANGE":
        buy += 0.3
        sell += 0.3

    # ── Bonus: Ichimoku confirmation (0-0.5) ──
    if tr.ichi_signal == "BULLISH":
        buy += 0.5
    elif tr.ichi_signal == "BEARISH":
        sell += 0.5

    # ── Bonus: Candle pattern (0-0.5) ──
    if tr.candle_bias == "BULLISH":
        buy += 0.5
    elif tr.candle_bias == "BEARISH":
        sell += 0.5

    # Cap at 10
    return min(buy, 10.0), min(sell, 10.0)


# ════════════════════════════════════════════════════════════════
#  SIGNAL GENERATION
# ════════════════════════════════════════════════════════════════
def generate_signal(pa: PairAnalysis) -> Optional[Dict[str, str]]:
    """
    Score the analysis and, if strong enough, return signal params:
    ``{"pair", "direction", "entry", "sl", "tp1", "tp2", "tp3"}``
    or ``None`` if score is below threshold.
    """
    buy_score, sell_score = _score_pair(pa)
    threshold = config.MIN_SIGNAL_SCORE

    logger.info(
        "%s  BUY=%.1f  SELL=%.1f  threshold=%.1f",
        pa.pair, buy_score, sell_score, threshold,
    )

    # Determine direction: take whichever score is higher and meets threshold
    if buy_score >= threshold and buy_score > sell_score:
        direction = "BUY"
        score = buy_score
    elif sell_score >= threshold and sell_score > buy_score:
        direction = "SELL"
        score = sell_score
    else:
        logger.info("%s  No actionable signal (scores below threshold)", pa.pair)
        return None

    # Get trigger TF data
    tr = pa.tf_results.get("1h") or pa.tf_results.get("4h")
    if tr is None or tr.atr == 0:
        return None

    pair = pa.pair
    pip = config.PAIR_CONFIG[pair]["pip"]
    price = tr.price
    atr = tr.atr
    sl_dist = atr * config.ATR_SL_MULTIPLIER

    # Ensure minimum SL distance of 15 pips
    min_sl = pip * 15
    sl_dist = max(sl_dist, min_sl)

    if direction == "BUY":
        # If near support, tighten entry to support zone
        entry = price
        sl = price - sl_dist
        # Snap SL below nearest support if one exists within range
        if tr.supports:
            nearest_sup = tr.supports[0]
            if 0 < (price - nearest_sup) < sl_dist * 1.5:
                sl = nearest_sup - pip * 5

        risk = entry - sl
        tp1 = entry + risk * 1.0    # 1:1 RR
        tp2 = entry + risk * 2.0    # 1:2 RR
        tp3 = entry + risk * 3.0    # 1:3 RR

        # If resistance exists, cap TP1 at first resistance
        if tr.resistances:
            if tr.resistances[0] < tp1:
                tp1 = tr.resistances[0] - pip * 2
            if len(tr.resistances) > 1 and tr.resistances[1] < tp2:
                tp2 = tr.resistances[1] - pip * 2

    else:  # SELL
        entry = price
        sl = price + sl_dist
        if tr.resistances:
            nearest_res = tr.resistances[0]
            if 0 < (nearest_res - price) < sl_dist * 1.5:
                sl = nearest_res + pip * 5

        risk = sl - entry
        tp1 = entry - risk * 1.0
        tp2 = entry - risk * 2.0
        tp3 = entry - risk * 3.0

        if tr.supports:
            if tr.supports[0] > tp1:
                tp1 = tr.supports[0] + pip * 2
            if len(tr.supports) > 1 and tr.supports[1] > tp2:
                tp2 = tr.supports[1] + pip * 2

    # Ensure TPs are in correct order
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
        "SIGNAL GENERATED  %s %s  score=%.1f  entry=%s  sl=%s  tp1=%s tp2=%s tp3=%s",
        pair, direction, score, sig["entry"], sig["sl"], sig["tp1"], sig["tp2"], sig["tp3"],
    )
    return sig
