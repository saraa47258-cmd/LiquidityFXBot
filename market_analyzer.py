"""
Gold Market Analyzer - Comprehensive Technical Analysis Engine
Analyzes: Price Action, Momentum, Liquidity, Volume, Trend, Support/Resistance
"""
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import logging
import config

logger = logging.getLogger(__name__)


class GoldMarketAnalyzer:
    """Comprehensive Gold Market Technical Analysis Engine"""

    def __init__(self):
        self.symbol = config.GOLD_SYMBOL
        self.data = {}
        self.analysis_results = {}
        self.trade_type = config.DEFAULT_TRADE_TYPE
        self.trade_config = config.TRADE_TYPES[self.trade_type]

    def set_trade_type(self, trade_type):
        """Set the active trade type (scalping, day_trading, swing, long_term)"""
        if trade_type in config.TRADE_TYPES:
            self.trade_type = trade_type
            self.trade_config = config.TRADE_TYPES[trade_type]
            logger.info(f"✅ Trade type set to: {trade_type}")
            return True
        logger.warning(f"❌ Unknown trade type: {trade_type}")
        return False

    # ──────────────────────────────────────────────
    #  DATA FETCHING
    # ──────────────────────────────────────────────
    def fetch_data(self):
        """Fetch gold price data based on active trade type"""
        try:
            ticker = yf.Ticker(self.symbol)
            tc = self.trade_config

            if self.trade_type == "scalping":
                # Scalping: 5m, 15m main + 1h for trend confirmation
                self.data["5m"] = ticker.history(period="5d", interval="5m")
                self.data["15m"] = ticker.history(period="5d", interval="15m")
                self.data["1h"] = ticker.history(period="30d", interval="1h")

            elif self.trade_type == "day_trading":
                # Day Trading: 15m, 1h, 4h
                self.data["15m"] = ticker.history(period="5d", interval="15m")
                self.data["1h"] = ticker.history(period="30d", interval="1h")
                self.data["1d"] = ticker.history(period="1y", interval="1d")
                if not self.data["1h"].empty:
                    self.data["4h"] = self._resample_to_4h(self.data["1h"])

            elif self.trade_type == "swing":
                # Swing: 4h, 1d, 1w
                self.data["1h"] = ticker.history(period="30d", interval="1h")
                self.data["1d"] = ticker.history(period="1y", interval="1d")
                self.data["1w"] = ticker.history(period="2y", interval="1wk")
                if not self.data["1h"].empty:
                    self.data["4h"] = self._resample_to_4h(self.data["1h"])

            elif self.trade_type == "long_term":
                # Long-term: 1d, 1w
                self.data["1d"] = ticker.history(period="1y", interval="1d")
                self.data["1w"] = ticker.history(period="2y", interval="1wk")

            else:
                # Fallback: all timeframes
                self.data["1h"] = ticker.history(period="30d", interval="1h")
                self.data["1d"] = ticker.history(period="1y", interval="1d")
                self.data["1w"] = ticker.history(period="2y", interval="1wk")
                if not self.data["1h"].empty:
                    self.data["4h"] = self._resample_to_4h(self.data["1h"])

            # Validate
            for tf, df in self.data.items():
                if df.empty:
                    logger.warning(f"No data for timeframe {tf}")
                    return False

            logger.info(f"✅ Data fetched for [{self.trade_type}]: {list(self.data.keys())}")
            return True
        except Exception as e:
            logger.error(f"❌ Error fetching data: {e}")
            return False

    def _resample_to_4h(self, df_1h):
        """Resample 1-hour data to 4-hour"""
        df = df_1h.copy()
        df_4h = df.resample("4h").agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna()
        return df_4h

    # ──────────────────────────────────────────────
    #  TECHNICAL INDICATORS
    # ──────────────────────────────────────────────
    def calculate_rsi(self, df, period=None):
        """Calculate RSI (Relative Strength Index)"""
        period = period or config.RSI_PERIOD
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def calculate_macd(self, df):
        """Calculate MACD (Moving Average Convergence Divergence)"""
        ema_fast = df["Close"].ewm(span=config.MACD_FAST, adjust=False).mean()
        ema_slow = df["Close"].ewm(span=config.MACD_SLOW, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=config.MACD_SIGNAL, adjust=False).mean()
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram

    def calculate_bollinger_bands(self, df, period=None, std_dev=None):
        """Calculate Bollinger Bands"""
        period = period or config.BB_PERIOD
        std_dev = std_dev or config.BB_STD
        sma = df["Close"].rolling(window=period).mean()
        std = df["Close"].rolling(window=period).std()
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        bandwidth = ((upper - lower) / sma) * 100
        percent_b = (df["Close"] - lower) / (upper - lower)
        return upper, sma, lower, bandwidth, percent_b

    def calculate_moving_averages(self, df):
        """Calculate SMA and EMA"""
        ma = {}
        ma["SMA_20"] = df["Close"].rolling(window=config.SMA_SHORT).mean()
        ma["SMA_50"] = df["Close"].rolling(window=config.SMA_MEDIUM).mean()
        ma["SMA_200"] = df["Close"].rolling(window=config.SMA_LONG).mean()
        ma["EMA_9"] = df["Close"].ewm(span=config.EMA_SHORT, adjust=False).mean()
        ma["EMA_21"] = df["Close"].ewm(span=config.EMA_MEDIUM, adjust=False).mean()
        ma["EMA_55"] = df["Close"].ewm(span=config.EMA_LONG, adjust=False).mean()
        return ma

    def calculate_atr(self, df, period=None):
        """Calculate ATR (Average True Range)"""
        period = period or config.ATR_PERIOD
        high = df["High"]
        low = df["Low"]
        close = df["Close"].shift(1)
        tr1 = high - low
        tr2 = abs(high - close)
        tr3 = abs(low - close)
        tr = pd.DataFrame({"tr1": tr1, "tr2": tr2, "tr3": tr3}).max(axis=1)
        atr = tr.rolling(window=period).mean()
        return atr

    def calculate_stochastic(self, df, k_period=None, d_period=None):
        """Calculate Stochastic Oscillator"""
        k_period = k_period or config.STOCH_K
        d_period = d_period or config.STOCH_D
        low_min = df["Low"].rolling(window=k_period).min()
        high_max = df["High"].rolling(window=k_period).max()
        stoch_k = 100 * ((df["Close"] - low_min) / (high_max - low_min))
        stoch_d = stoch_k.rolling(window=d_period).mean()
        return stoch_k, stoch_d

    def calculate_adx(self, df, period=None):
        """Calculate ADX (Average Directional Index)"""
        period = period or config.ADX_PERIOD
        high = df["High"]
        low = df["Low"]
        close = df["Close"]

        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm < 0] = 0

        tr = self.calculate_atr(df, 1) * 1  # True Range
        atr = self.calculate_atr(df, period)

        plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)

        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(window=period).mean()
        return adx, plus_di, minus_di

    def calculate_vwap(self, df):
        """Calculate VWAP (Volume Weighted Average Price)"""
        typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
        vwap = (typical_price * df["Volume"]).cumsum() / df["Volume"].cumsum()
        return vwap

    def calculate_obv(self, df):
        """Calculate OBV (On Balance Volume)"""
        obv = pd.Series(0.0, index=df.index)
        for i in range(1, len(df)):
            if df["Close"].iloc[i] > df["Close"].iloc[i - 1]:
                obv.iloc[i] = obv.iloc[i - 1] + df["Volume"].iloc[i]
            elif df["Close"].iloc[i] < df["Close"].iloc[i - 1]:
                obv.iloc[i] = obv.iloc[i - 1] - df["Volume"].iloc[i]
            else:
                obv.iloc[i] = obv.iloc[i - 1]
        return obv

    def calculate_ichimoku(self, df):
        """Calculate Ichimoku Cloud"""
        high = df["High"]
        low = df["Low"]

        # Tenkan-sen (Conversion Line) - 9 period
        tenkan = (high.rolling(window=9).max() + low.rolling(window=9).min()) / 2

        # Kijun-sen (Base Line) - 26 period
        kijun = (high.rolling(window=26).max() + low.rolling(window=26).min()) / 2

        # Senkou Span A (Leading Span A) - shifted 26
        senkou_a = ((tenkan + kijun) / 2).shift(26)

        # Senkou Span B (Leading Span B) - 52 period shifted 26
        senkou_b = ((high.rolling(window=52).max() + low.rolling(window=52).min()) / 2).shift(26)

        # Chikou Span (Lagging Span) - shifted back 26
        chikou = df["Close"].shift(-26)

        return tenkan, kijun, senkou_a, senkou_b, chikou

    # ──────────────────────────────────────────────
    #  SUPPORT / RESISTANCE
    # ──────────────────────────────────────────────
    def calculate_support_resistance(self, df, lookback=50):
        """Calculate key Support and Resistance levels"""
        df_recent = df.tail(lookback)
        highs = df_recent["High"].values
        lows = df_recent["Low"].values
        closes = df_recent["Close"].values

        levels = []

        # Pivot Points
        pivot = (df_recent["High"].iloc[-1] + df_recent["Low"].iloc[-1] + df_recent["Close"].iloc[-1]) / 3
        r1 = 2 * pivot - df_recent["Low"].iloc[-1]
        s1 = 2 * pivot - df_recent["High"].iloc[-1]
        r2 = pivot + (df_recent["High"].iloc[-1] - df_recent["Low"].iloc[-1])
        s2 = pivot - (df_recent["High"].iloc[-1] - df_recent["Low"].iloc[-1])
        r3 = df_recent["High"].iloc[-1] + 2 * (pivot - df_recent["Low"].iloc[-1])
        s3 = df_recent["Low"].iloc[-1] - 2 * (df_recent["High"].iloc[-1] - pivot)

        levels = {
            "pivot": round(pivot, 2),
            "R1": round(r1, 2),
            "R2": round(r2, 2),
            "R3": round(r3, 2),
            "S1": round(s1, 2),
            "S2": round(s2, 2),
            "S3": round(s3, 2),
        }

        # Key highs and lows
        levels["recent_high"] = round(df_recent["High"].max(), 2)
        levels["recent_low"] = round(df_recent["Low"].min(), 2)

        return levels

    def calculate_fibonacci(self, df, lookback=100):
        """Calculate Fibonacci Retracement Levels"""
        df_recent = df.tail(lookback)
        high = df_recent["High"].max()
        low = df_recent["Low"].min()
        diff = high - low

        fib_levels = {}
        for level in config.FIB_LEVELS:
            fib_levels[f"fib_{level}"] = round(high - (diff * level), 2)

        return fib_levels

    # ──────────────────────────────────────────────
    #  VOLUME & LIQUIDITY ANALYSIS
    # ──────────────────────────────────────────────
    def analyze_volume_liquidity(self, df):
        """Comprehensive volume and liquidity analysis"""
        volume = df["Volume"]
        close = df["Close"]

        vol_ma = volume.rolling(window=config.VOLUME_MA_PERIOD).mean()
        current_vol = volume.iloc[-1]
        avg_vol = vol_ma.iloc[-1]

        # Volume ratio
        vol_ratio = current_vol / avg_vol if avg_vol > 0 else 1

        # Volume trend
        vol_trend = "increasing" if volume.iloc[-5:].mean() > volume.iloc[-20:].mean() else "decreasing"

        # Price-Volume divergence
        price_change_5 = (close.iloc[-1] - close.iloc[-5]) / close.iloc[-5] * 100
        vol_change_5 = (volume.iloc[-5:].mean() - volume.iloc[-20:-5].mean()) / volume.iloc[-20:-5].mean() * 100 if volume.iloc[-20:-5].mean() > 0 else 0

        divergence = None
        if price_change_5 > 0 and vol_change_5 < -10:
            divergence = "bearish_divergence"
        elif price_change_5 < 0 and vol_change_5 > 10:
            divergence = "bullish_divergence"

        # OBV analysis
        obv = self.calculate_obv(df)
        obv_trend = "up" if obv.iloc[-1] > obv.iloc[-10] else "down"

        return {
            "current_volume": current_vol,
            "avg_volume": avg_vol,
            "volume_ratio": round(vol_ratio, 2),
            "volume_trend": vol_trend,
            "price_volume_divergence": divergence,
            "obv_trend": obv_trend,
            "liquidity": "high" if vol_ratio > 1.2 else ("low" if vol_ratio < 0.8 else "normal"),
        }

    # ──────────────────────────────────────────────
    #  MOMENTUM ANALYSIS
    # ──────────────────────────────────────────────
    def analyze_momentum(self, df):
        """Comprehensive momentum analysis"""
        rsi = self.calculate_rsi(df)
        macd_line, signal_line, histogram = self.calculate_macd(df)
        stoch_k, stoch_d = self.calculate_stochastic(df)
        adx, plus_di, minus_di = self.calculate_adx(df)

        current_rsi = rsi.iloc[-1]
        current_macd = macd_line.iloc[-1]
        current_signal = signal_line.iloc[-1]
        current_histogram = histogram.iloc[-1]
        prev_histogram = histogram.iloc[-2]
        current_stoch_k = stoch_k.iloc[-1]
        current_stoch_d = stoch_d.iloc[-1]
        current_adx = adx.iloc[-1]

        # RSI analysis
        rsi_signal = "neutral"
        if current_rsi > config.RSI_OVERBOUGHT:
            rsi_signal = "overbought"
        elif current_rsi < config.RSI_OVERSOLD:
            rsi_signal = "oversold"
        elif current_rsi > 50:
            rsi_signal = "bullish"
        else:
            rsi_signal = "bearish"

        # MACD analysis
        macd_signal_type = "bullish" if current_macd > current_signal else "bearish"
        macd_crossover = None
        if macd_line.iloc[-2] <= signal_line.iloc[-2] and current_macd > current_signal:
            macd_crossover = "bullish_crossover"
        elif macd_line.iloc[-2] >= signal_line.iloc[-2] and current_macd < current_signal:
            macd_crossover = "bearish_crossover"

        # Histogram momentum
        histogram_momentum = "increasing" if abs(current_histogram) > abs(prev_histogram) else "decreasing"

        # Stochastic analysis
        stoch_signal = "neutral"
        if current_stoch_k > 80:
            stoch_signal = "overbought"
        elif current_stoch_k < 20:
            stoch_signal = "oversold"

        # ADX trend strength
        trend_strength = "no_trend"
        if current_adx > 50:
            trend_strength = "very_strong"
        elif current_adx > 25:
            trend_strength = "strong"
        elif current_adx > 20:
            trend_strength = "moderate"
        else:
            trend_strength = "weak"

        trend_direction = "bullish" if plus_di.iloc[-1] > minus_di.iloc[-1] else "bearish"

        return {
            "rsi": round(current_rsi, 2),
            "rsi_signal": rsi_signal,
            "macd": round(current_macd, 2),
            "macd_signal": round(current_signal, 2),
            "macd_histogram": round(current_histogram, 2),
            "macd_signal_type": macd_signal_type,
            "macd_crossover": macd_crossover,
            "histogram_momentum": histogram_momentum,
            "stoch_k": round(current_stoch_k, 2),
            "stoch_d": round(current_stoch_d, 2),
            "stoch_signal": stoch_signal,
            "adx": round(current_adx, 2),
            "trend_strength": trend_strength,
            "trend_direction": trend_direction,
        }

    # ──────────────────────────────────────────────
    #  TREND ANALYSIS
    # ──────────────────────────────────────────────
    def analyze_trend(self, df):
        """Multi-timeframe trend analysis"""
        ma = self.calculate_moving_averages(df)
        current_price = df["Close"].iloc[-1]

        # MA positions
        above_sma20 = current_price > ma["SMA_20"].iloc[-1]
        above_sma50 = current_price > ma["SMA_50"].iloc[-1]
        above_sma200 = current_price > ma["SMA_200"].iloc[-1] if not pd.isna(ma["SMA_200"].iloc[-1]) else None
        above_ema9 = current_price > ma["EMA_9"].iloc[-1]
        above_ema21 = current_price > ma["EMA_21"].iloc[-1]

        # Golden/Death cross
        cross = None
        if not pd.isna(ma["SMA_50"].iloc[-1]) and not pd.isna(ma["SMA_200"].iloc[-1]):
            if ma["SMA_50"].iloc[-1] > ma["SMA_200"].iloc[-1] and ma["SMA_50"].iloc[-5] <= ma["SMA_200"].iloc[-5]:
                cross = "golden_cross"
            elif ma["SMA_50"].iloc[-1] < ma["SMA_200"].iloc[-1] and ma["SMA_50"].iloc[-5] >= ma["SMA_200"].iloc[-5]:
                cross = "death_cross"

        # Overall trend
        bullish_count = sum([above_sma20, above_sma50, above_ema9, above_ema21])
        if above_sma200 is not None:
            bullish_count += above_sma200
            total = 5
        else:
            total = 4

        if bullish_count >= total * 0.8:
            trend = "strong_bullish"
        elif bullish_count >= total * 0.6:
            trend = "bullish"
        elif bullish_count <= total * 0.2:
            trend = "strong_bearish"
        elif bullish_count <= total * 0.4:
            trend = "bearish"
        else:
            trend = "neutral"

        # Ichimoku Cloud
        tenkan, kijun, senkou_a, senkou_b, _ = self.calculate_ichimoku(df)
        ichimoku_signal = "neutral"
        if not pd.isna(senkou_a.iloc[-1]) and not pd.isna(senkou_b.iloc[-1]):
            cloud_top = max(senkou_a.iloc[-1], senkou_b.iloc[-1])
            cloud_bottom = min(senkou_a.iloc[-1], senkou_b.iloc[-1])
            if current_price > cloud_top:
                ichimoku_signal = "bullish"
            elif current_price < cloud_bottom:
                ichimoku_signal = "bearish"
            else:
                ichimoku_signal = "in_cloud"

        return {
            "current_price": round(current_price, 2),
            "trend": trend,
            "above_sma20": above_sma20,
            "above_sma50": above_sma50,
            "above_sma200": above_sma200,
            "above_ema9": above_ema9,
            "above_ema21": above_ema21,
            "ma_cross": cross,
            "ichimoku": ichimoku_signal,
            "sma_20": round(ma["SMA_20"].iloc[-1], 2) if not pd.isna(ma["SMA_20"].iloc[-1]) else None,
            "sma_50": round(ma["SMA_50"].iloc[-1], 2) if not pd.isna(ma["SMA_50"].iloc[-1]) else None,
            "sma_200": round(ma["SMA_200"].iloc[-1], 2) if not pd.isna(ma["SMA_200"].iloc[-1]) else None,
            "ema_9": round(ma["EMA_9"].iloc[-1], 2),
            "ema_21": round(ma["EMA_21"].iloc[-1], 2),
        }

    # ──────────────────────────────────────────────
    #  VOLATILITY ANALYSIS
    # ──────────────────────────────────────────────
    def analyze_volatility(self, df):
        """Volatility analysis using ATR and Bollinger Bands"""
        atr = self.calculate_atr(df)
        upper, middle, lower, bandwidth, percent_b = self.calculate_bollinger_bands(df)
        current_price = df["Close"].iloc[-1]

        current_atr = atr.iloc[-1]
        atr_percent = (current_atr / current_price) * 100

        bb_position = "middle"
        if current_price >= upper.iloc[-1]:
            bb_position = "above_upper"
        elif current_price <= lower.iloc[-1]:
            bb_position = "below_lower"
        elif current_price > middle.iloc[-1]:
            bb_position = "upper_half"
        else:
            bb_position = "lower_half"

        # Squeeze detection (low bandwidth)
        avg_bandwidth = bandwidth.rolling(window=50).mean().iloc[-1]
        squeeze = bandwidth.iloc[-1] < avg_bandwidth * 0.75

        return {
            "atr": round(current_atr, 2),
            "atr_percent": round(atr_percent, 3),
            "bb_upper": round(upper.iloc[-1], 2),
            "bb_middle": round(middle.iloc[-1], 2),
            "bb_lower": round(lower.iloc[-1], 2),
            "bb_bandwidth": round(bandwidth.iloc[-1], 3),
            "bb_position": bb_position,
            "bb_percent_b": round(percent_b.iloc[-1], 3),
            "squeeze": squeeze,
            "volatility": "high" if atr_percent > 1.5 else ("low" if atr_percent < 0.5 else "normal"),
        }

    # ──────────────────────────────────────────────
    #  CANDLESTICK PATTERNS
    # ──────────────────────────────────────────────
    def detect_candlestick_patterns(self, df):
        """Detect key candlestick patterns"""
        patterns = []
        o, h, l, c = df["Open"].iloc[-1], df["High"].iloc[-1], df["Low"].iloc[-1], df["Close"].iloc[-1]
        o2, h2, l2, c2 = df["Open"].iloc[-2], df["High"].iloc[-2], df["Low"].iloc[-2], df["Close"].iloc[-2]
        body = abs(c - o)
        upper_shadow = h - max(o, c)
        lower_shadow = min(o, c) - l
        total_range = h - l if h - l > 0 else 0.01

        # Doji
        if body / total_range < 0.1:
            patterns.append("Doji ⚖️")

        # Hammer (bullish)
        if lower_shadow > 2 * body and upper_shadow < body * 0.5 and c > o:
            patterns.append("Hammer 🔨 (صعودي)")

        # Shooting Star (bearish)
        if upper_shadow > 2 * body and lower_shadow < body * 0.5 and c < o:
            patterns.append("Shooting Star ⭐ (هبوطي)")

        # Engulfing Bullish
        if c2 < o2 and c > o and c > o2 and o < c2:
            patterns.append("Bullish Engulfing 🟢 (ابتلاع صعودي)")

        # Engulfing Bearish
        if c2 > o2 and c < o and o > c2 and c < o2:
            patterns.append("Bearish Engulfing 🔴 (ابتلاع هبوطي)")

        # Morning Star (3 candle patterns need 3rd candle)
        if len(df) >= 3:
            o3, c3 = df["Open"].iloc[-3], df["Close"].iloc[-3]
            if c3 < o3 and abs(c2 - o2) < abs(c3 - o3) * 0.3 and c > o and c > (o3 + c3) / 2:
                patterns.append("Morning Star 🌅 (نجمة الصباح)")

        # Evening Star
        if len(df) >= 3:
            o3, c3 = df["Open"].iloc[-3], df["Close"].iloc[-3]
            if c3 > o3 and abs(c2 - o2) < abs(c3 - o3) * 0.3 and c < o and c < (o3 + c3) / 2:
                patterns.append("Evening Star 🌆 (نجمة المساء)")

        if not patterns:
            patterns.append("لا توجد أنماط شموع واضحة")

        return patterns

    # ──────────────────────────────────────────────
    #  SIGNAL GENERATION
    # ──────────────────────────────────────────────
    def generate_signal(self, tf="1h"):
        """Generate comprehensive trading signal"""
        df = self.data.get(tf)
        if df is None or df.empty:
            return None

        momentum = self.analyze_momentum(df)
        trend = self.analyze_trend(df)
        volatility = self.analyze_volatility(df)
        volume = self.analyze_volume_liquidity(df)
        sr_levels = self.calculate_support_resistance(df)
        fib_levels = self.calculate_fibonacci(df)
        patterns = self.detect_candlestick_patterns(df)

        # Score calculation (-10 to +10, positive = bullish)
        score = 0

        # RSI scoring
        if momentum["rsi_signal"] == "oversold":
            score += 2
        elif momentum["rsi_signal"] == "overbought":
            score -= 2
        elif momentum["rsi_signal"] == "bullish":
            score += 1
        elif momentum["rsi_signal"] == "bearish":
            score -= 1

        # MACD scoring
        if momentum["macd_signal_type"] == "bullish":
            score += 1
        else:
            score -= 1
        if momentum["macd_crossover"] == "bullish_crossover":
            score += 2
        elif momentum["macd_crossover"] == "bearish_crossover":
            score -= 2

        # Trend scoring
        if trend["trend"] == "strong_bullish":
            score += 2
        elif trend["trend"] == "bullish":
            score += 1
        elif trend["trend"] == "strong_bearish":
            score -= 2
        elif trend["trend"] == "bearish":
            score -= 1

        # Stochastic scoring
        if momentum["stoch_signal"] == "oversold":
            score += 1
        elif momentum["stoch_signal"] == "overbought":
            score -= 1

        # Ichimoku scoring
        if trend["ichimoku"] == "bullish":
            score += 1
        elif trend["ichimoku"] == "bearish":
            score -= 1

        # ADX scoring
        if momentum["trend_strength"] in ["strong", "very_strong"]:
            if momentum["trend_direction"] == "bullish":
                score += 1
            else:
                score -= 1

        # Volume confirmation
        if volume["volume_trend"] == "increasing":
            score = int(score * 1.2) if score != 0 else score

        # Calculate SL/TP based on trade type config
        atr = volatility["atr"]
        current_price = trend["current_price"]
        tc = self.trade_config

        sl_mult = tc["sl_multiplier"]
        tp1_mult = tc["tp1_multiplier"]
        tp2_mult = tc["tp2_multiplier"]
        tp3_mult = tc["tp3_multiplier"]

        if score > 0:
            direction = "BUY 🟢 شراء"
            sl = round(current_price - (atr * sl_mult), 2)
            tp1 = round(current_price + (atr * tp1_mult), 2)
            tp2 = round(current_price + (atr * tp2_mult), 2)
            tp3 = round(current_price + (atr * tp3_mult), 2)
        elif score < 0:
            direction = "SELL 🔴 بيع"
            sl = round(current_price + (atr * sl_mult), 2)
            tp1 = round(current_price - (atr * tp1_mult), 2)
            tp2 = round(current_price - (atr * tp2_mult), 2)
            tp3 = round(current_price - (atr * tp3_mult), 2)
        else:
            direction = "WAIT ⏸️ انتظار"
            sl = tp1 = tp2 = tp3 = None

        # Signal strength
        abs_score = abs(score)
        if abs_score >= 7:
            strength = "قوية جداً 💪💪💪"
            confidence = "عالية جداً"
        elif abs_score >= 5:
            strength = "قوية 💪💪"
            confidence = "عالية"
        elif abs_score >= 3:
            strength = "متوسطة 💪"
            confidence = "متوسطة"
        else:
            strength = "ضعيفة ⚠️"
            confidence = "منخفضة"

        return {
            "timeframe": tf,
            "trade_type": self.trade_type,
            "trade_type_name": self.trade_config["name_ar"],
            "direction": direction,
            "score": score,
            "strength": strength,
            "confidence": confidence,
            "current_price": current_price,
            "sl": sl,
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "risk_reward": round(abs(tp2 - current_price) / abs(sl - current_price), 2) if sl and tp2 and sl != current_price else 0,
            "momentum": momentum,
            "trend": trend,
            "volatility": volatility,
            "volume": volume,
            "support_resistance": sr_levels,
            "fibonacci": fib_levels,
            "patterns": patterns,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    # ──────────────────────────────────────────────
    #  MULTI-TIMEFRAME ANALYSIS
    # ──────────────────────────────────────────────
    def full_analysis(self, trade_type=None):
        """Run complete multi-timeframe analysis for the selected trade type"""
        if trade_type:
            self.set_trade_type(trade_type)

        self.data = {}  # Reset data for fresh fetch

        if not self.fetch_data():
            return None

        tc = self.trade_config
        timeframes = tc["timeframes"]

        results = {}
        for tf in timeframes:
            if tf in self.data and not self.data[tf].empty:
                results[tf] = self.generate_signal(tf)

        # Multi-timeframe consensus
        scores = [r["score"] for r in results.values() if r is not None and isinstance(r, dict)]
        if scores:
            avg_score = sum(scores) / len(scores)
            if avg_score > 2:
                consensus = "صعودي 📈"
            elif avg_score < -2:
                consensus = "هبوطي 📉"
            else:
                consensus = "محايد ↔️"
        else:
            consensus = "غير متوفر"
            avg_score = 0

        results["consensus"] = consensus
        results["avg_score"] = round(avg_score, 1) if scores else 0
        results["trade_type"] = self.trade_type
        results["trade_type_name"] = tc["name_ar"]

        self.analysis_results = results
        return results

    # ──────────────────────────────────────────────
    #  FORMAT MESSAGE
    # ──────────────────────────────────────────────
    def format_analysis_message(self, results=None):
        """Format analysis results into Telegram message"""
        if results is None:
            results = self.analysis_results

        if not results:
            return "❌ لا تتوفر نتائج تحليل"

        trade_name = results.get('trade_type_name', 'تداول يومي 📊')
        trade_type = results.get('trade_type', 'day_trading')

        msg = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"🏆 تحليل سوق الذهب - {trade_name} 🏆\n"
        msg += f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        msg += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"

        # Trade type info
        tc = config.TRADE_TYPES.get(trade_type, {})
        if tc:
            msg += f"📋 نوع الصفقة: {tc.get('name_ar', '')}\n"
            msg += f"📝 {tc.get('description_ar', '')}\n"
            msg += f"⏱️ الأطر الزمنية: {', '.join(tc.get('timeframes', []))}\n\n"

        # Consensus
        msg += f"🎯 الإجماع العام: {results.get('consensus', 'N/A')}\n"
        msg += f"📊 متوسط التقييم: {results.get('avg_score', 0)}/10\n"
        msg += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"

        timeframes = tc.get('timeframes', ['1h', '4h', '1d'])
        for tf in timeframes:
            r = results.get(tf)
            if r is None:
                continue

            tf_labels = {"5m": "5 دقائق ⚡", "15m": "15 دقيقة 🕐", "1h": "ساعة واحدة 🕐", "4h": "4 ساعات 🕓", "1d": "يومي 📅", "1w": "أسبوعي 📅"}
            msg += f"📌 الإطار الزمني: {tf_labels.get(tf, tf)}\n"
            msg += f"─────────────────────────────\n"
            msg += f"💰 السعر الحالي: ${r['current_price']}\n"
            msg += f"🔔 التوصية: {r['direction']}\n"
            msg += f"💪 قوة الإشارة: {r['strength']}\n"
            msg += f"📊 الثقة: {r['confidence']}\n\n"

            if r['sl'] is not None:
                msg += f"🎯 أهداف التداول:\n"
                msg += f"   🛑 وقف الخسارة: ${r['sl']}\n"
                msg += f"   ✅ الهدف 1: ${r['tp1']}\n"
                msg += f"   ✅ الهدف 2: ${r['tp2']}\n"
                msg += f"   ✅ الهدف 3: ${r['tp3']}\n"
                msg += f"   📐 نسبة المخاطرة/العائد: 1:{r.get('risk_reward', 0)}\n\n"

            # Momentum
            m = r["momentum"]
            msg += f"📈 تحليل الزخم:\n"
            msg += f"   • RSI: {m['rsi']} ({m['rsi_signal']})\n"
            msg += f"   • MACD: {m['macd']} | Signal: {m['macd_signal']}\n"
            msg += f"   • MACD Histogram: {m['macd_histogram']} ({m['histogram_momentum']})\n"
            if m['macd_crossover']:
                msg += f"   • ⚡ تقاطع MACD: {m['macd_crossover']}\n"
            msg += f"   • Stochastic: K={m['stoch_k']} D={m['stoch_d']} ({m['stoch_signal']})\n"
            msg += f"   • ADX: {m['adx']} ({m['trend_strength']})\n"
            msg += f"   • اتجاه الترند: {m['trend_direction']}\n\n"

            # Trend
            t = r["trend"]
            msg += f"📊 تحليل الاتجاه:\n"
            msg += f"   • الاتجاه العام: {t['trend']}\n"
            msg += f"   • Ichimoku: {t['ichimoku']}\n"
            msg += f"   • SMA 20: ${t['sma_20']}\n"
            msg += f"   • SMA 50: ${t['sma_50']}\n"
            if t['sma_200']:
                msg += f"   • SMA 200: ${t['sma_200']}\n"
            if t['ma_cross']:
                msg += f"   • ⚡ تقاطع: {t['ma_cross']}\n"
            msg += "\n"

            # Volatility
            v = r["volatility"]
            msg += f"📉 تحليل التقلبات:\n"
            msg += f"   • ATR: ${v['atr']} ({v['atr_percent']}%)\n"
            msg += f"   • Bollinger: Upper=${v['bb_upper']} | Lower=${v['bb_lower']}\n"
            msg += f"   • موقع السعر: {v['bb_position']}\n"
            if v['squeeze']:
                msg += f"   • ⚠️ ضغط بولينجر! (احتمال حركة قوية)\n"
            msg += "\n"

            # Volume
            vol = r["volume"]
            msg += f"📊 تحليل السيولة والحجم:\n"
            msg += f"   • نسبة الحجم: {vol['volume_ratio']}x\n"
            msg += f"   • اتجاه الحجم: {vol['volume_trend']}\n"
            msg += f"   • السيولة: {vol['liquidity']}\n"
            msg += f"   • OBV: {vol['obv_trend']}\n"
            if vol['price_volume_divergence']:
                msg += f"   • ⚠️ تباين: {vol['price_volume_divergence']}\n"
            msg += "\n"

            # Support / Resistance
            sr = r["support_resistance"]
            msg += f"🔒 مستويات الدعم والمقاومة:\n"
            msg += f"   • المحور: ${sr['pivot']}\n"
            msg += f"   • R3: ${sr['R3']} | R2: ${sr['R2']} | R1: ${sr['R1']}\n"
            msg += f"   • S1: ${sr['S1']} | S2: ${sr['S2']} | S3: ${sr['S3']}\n\n"

            # Fibonacci
            fib = r["fibonacci"]
            msg += f"🌀 مستويات فيبوناتشي:\n"
            for key, val in fib.items():
                level = key.replace("fib_", "")
                msg += f"   • {float(level)*100:.1f}%: ${val}\n"
            msg += "\n"

            # Candle Patterns
            msg += f"🕯️ أنماط الشموع:\n"
            for p in r["patterns"]:
                msg += f"   • {p}\n"

            msg += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"

        msg += "⚠️ تنبيه: هذا التحليل للأغراض التعليمية فقط.\n"
        msg += "⚠️ التداول ينطوي على مخاطر عالية.\n"
        msg += "⚠️ تأكد من إدارة المخاطر بشكل صحيح.\n"
        msg += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        msg += "🤖 Gold Analysis Bot v2.0\n"

        return msg

    def format_quick_signal(self, tf=None):
        """Format a quick signal message"""
        if tf is None:
            tf = self.trade_config["primary_tf"]

        r = self.analysis_results.get(tf)
        if r is None:
            # Try to find any available timeframe
            for t in self.trade_config["timeframes"]:
                if t in self.analysis_results and isinstance(self.analysis_results[t], dict):
                    r = self.analysis_results[t]
                    tf = t
                    break
        if r is None:
            return "❌ لا تتوفر إشارة"

        trade_name = self.trade_config["name_ar"]
        msg = f"{self.trade_config['icon']} إشارة {trade_name} - الذهب ({tf})\n"
        msg += f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"💰 السعر: ${r['current_price']}\n"
        msg += f"🔔 {r['direction']}\n"
        msg += f"💪 القوة: {r['strength']}\n"

        if r['sl'] is not None:
            msg += f"🛑 SL: ${r['sl']}\n"
            msg += f"✅ TP1: ${r['tp1']}\n"
            msg += f"✅ TP2: ${r['tp2']}\n"
            msg += f"✅ TP3: ${r['tp3']}\n"
            msg += f"📐 R:R = 1:{r.get('risk_reward', 0)}\n"

        msg += f"⏰ {r['timestamp']}\n"
        return msg
