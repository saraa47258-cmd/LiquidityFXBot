"""
Forex Signal Bot - Market Data Provider
Fetches multi-timeframe OHLCV data from Yahoo Finance for all allowed pairs.
Includes high-frequency (1m, 5m) data for scalping.
"""
from __future__ import annotations

import logging
from typing import Dict, Optional

import pandas as pd
import yfinance as yf

import config

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
#  DATA FETCHING
# ──────────────────────────────────────────────
def _resample_4h(df_1h: pd.DataFrame) -> pd.DataFrame:
    """Resample 1-hour candles to 4-hour."""
    return (
        df_1h.resample("4h")
        .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
        .dropna()
    )


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure standard column names and drop rows with NaN close."""
    if df is None or df.empty:
        return pd.DataFrame()
    # yfinance >= 0.2 may add extra columns
    needed = {"Open", "High", "Low", "Close", "Volume"}
    for col in needed:
        if col not in df.columns:
            alt = col.lower()
            if alt in df.columns:
                df = df.rename(columns={alt: col})
    if "Close" not in df.columns:
        return pd.DataFrame()
    return df.dropna(subset=["Close"])


def fetch_pair_data(pair: str) -> Optional[Dict[str, pd.DataFrame]]:
    """
    Return ``{"15m": df, "1h": df, "4h": df, "1d": df}`` for *pair*.
    Returns ``None`` if critical timeframes are unavailable.
    """
    pc = config.PAIR_CONFIG.get(pair)
    if not pc:
        logger.error("No config for pair %s", pair)
        return None

    symbol = pc["yahoo"]
    data: Dict[str, pd.DataFrame] = {}

    try:
        ticker = yf.Ticker(symbol)

        # 15-min  (last 5 trading days)
        df_15m = _normalise(ticker.history(period="5d", interval="15m"))
        if not df_15m.empty:
            data["15m"] = df_15m

        # 1-hour  (last 30 days)
        df_1h = _normalise(ticker.history(period="30d", interval="1h"))
        if not df_1h.empty:
            data["1h"] = df_1h
            # Derive 4-hour from 1-hour
            df_4h = _normalise(_resample_4h(df_1h))
            if not df_4h.empty:
                data["4h"] = df_4h

        # Daily   (last 1 year)
        df_1d = _normalise(ticker.history(period="1y", interval="1d"))
        if not df_1d.empty:
            data["1d"] = df_1d

        # Require at least 1h + 1d
        if "1h" not in data or "1d" not in data:
            logger.warning("Insufficient data for %s (got %s)", pair, list(data.keys()))
            return None

        logger.info("Data OK for %s  TFs=%s", pair, list(data.keys()))
        return data

    except Exception as exc:
        logger.error("Data fetch failed for %s: %s", pair, exc)
        return None


def fetch_all_pairs() -> Dict[str, Dict[str, pd.DataFrame]]:
    """Fetch data for every allowed pair.  Skips pairs that error."""
    result: Dict[str, Dict[str, pd.DataFrame]] = {}
    for pair in config.ALLOWED_PAIRS:
        data = fetch_pair_data(pair)
        if data:
            result[pair] = data
    logger.info("Fetched %d / %d pairs", len(result), len(config.ALLOWED_PAIRS))
    return result


# ──────────────────────────────────────────────
#  SCALPING DATA  (1m + 5m + 15m)
# ──────────────────────────────────────────────
def fetch_scalping_data(pair: str) -> Optional[Dict[str, pd.DataFrame]]:
    """
    Return ``{"1m": df, "5m": df, "15m": df, "1h": df}`` for scalping.
    The 1m data provides maximum price precision.
    Returns ``None`` if critical timeframes are unavailable.
    """
    pc = config.PAIR_CONFIG.get(pair)
    if not pc:
        return None

    symbol = pc["yahoo"]
    data: Dict[str, pd.DataFrame] = {}

    try:
        ticker = yf.Ticker(symbol)

        # 1-min (last 1 day — Yahoo limit for 1m)
        df_1m = _normalise(ticker.history(period="1d", interval="1m"))
        if not df_1m.empty:
            data["1m"] = df_1m

        # 5-min (last 5 days)
        df_5m = _normalise(ticker.history(period="5d", interval="5m"))
        if not df_5m.empty:
            data["5m"] = df_5m

        # 15-min (last 5 days)
        df_15m = _normalise(ticker.history(period="5d", interval="15m"))
        if not df_15m.empty:
            data["15m"] = df_15m

        # 1-hour (trend context for scalping)
        df_1h = _normalise(ticker.history(period="30d", interval="1h"))
        if not df_1h.empty:
            data["1h"] = df_1h

        # Must have at least 5m + 15m
        if "5m" not in data or "15m" not in data:
            logger.warning("Insufficient scalping data for %s (got %s)", pair, list(data.keys()))
            return None

        logger.info("Scalping data OK for %s  TFs=%s", pair, list(data.keys()))
        return data

    except Exception as exc:
        logger.error("Scalping data fetch failed for %s: %s", pair, exc)
        return None


def fetch_all_scalping() -> Dict[str, Dict[str, pd.DataFrame]]:
    """Fetch scalping-grade data for every allowed pair."""
    result: Dict[str, Dict[str, pd.DataFrame]] = {}
    for pair in config.ALLOWED_PAIRS:
        data = fetch_scalping_data(pair)
        if data:
            result[pair] = data
    logger.info("Scalping fetched %d / %d pairs", len(result), len(config.ALLOWED_PAIRS))
    return result
