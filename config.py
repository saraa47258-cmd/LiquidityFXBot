"""
Gold Market Analysis Bot - Configuration
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Configuration
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "7126785106:AAGPye4l-B2z3JBSW-N4fHBlNpSNuWho0LA")

# Gold Symbol
GOLD_SYMBOL = "GC=F"  # Gold Futures on Yahoo Finance
GOLD_SYMBOL_CFD = "XAUUSD=X"  # XAU/USD

# Analysis Intervals
INTERVALS = {
    "1h": "1h",
    "4h": "4h",  # Will be resampled from 1h
    "1d": "1d",
    "1w": "1wk",
}

# Technical Analysis Parameters
RSI_PERIOD = 14
RSI_OVERBOUGHT = 70
RSI_OVERSOLD = 30

MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

BB_PERIOD = 20
BB_STD = 2

SMA_SHORT = 20
SMA_MEDIUM = 50
SMA_LONG = 200

EMA_SHORT = 9
EMA_MEDIUM = 21
EMA_LONG = 55

ATR_PERIOD = 14
STOCH_K = 14
STOCH_D = 3
ADX_PERIOD = 14

# Volume Analysis
VOLUME_MA_PERIOD = 20

# Fibonacci Levels
FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]

# Analysis Schedule (minutes)
ANALYSIS_INTERVAL_MINUTES = 60  # Run analysis every 60 minutes

# Signal Strength Thresholds
STRONG_SIGNAL_THRESHOLD = 7  # Out of 10
MODERATE_SIGNAL_THRESHOLD = 5

# ──────────────────────────────────────────────
#  TRADE TYPES CONFIGURATION
# ──────────────────────────────────────────────
TRADE_TYPES = {
    "scalping": {
        "name_ar": "سكالبنج ⚡",
        "name_en": "Scalping",
        "icon": "⚡",
        "description_ar": "صفقات سريعة (دقائق) - أرباح صغيرة متكررة",
        "timeframes": ["5m", "15m", "1h"],           # أطر زمنية قصيرة
        "primary_tf": "15m",
        "sl_multiplier": 0.5,                         # وقف خسارة ضيق (0.5x ATR)
        "tp1_multiplier": 0.4,                        # أهداف قريبة
        "tp2_multiplier": 0.8,
        "tp3_multiplier": 1.2,
        "rsi_period": 7,                              # RSI أسرع
        "rsi_overbought": 75,
        "rsi_oversold": 25,
        "ema_fast": 5,
        "ema_slow": 13,
        "bb_period": 10,
        "bb_std": 1.5,
        "stoch_k": 5,
        "stoch_d": 3,
        "min_adx": 20,                               # يحتاج ترند أقل
        "data_period": "5d",
        "data_interval_main": "5m",
    },
    "day_trading": {
        "name_ar": "تداول يومي 📊",
        "name_en": "Day Trading",
        "icon": "📊",
        "description_ar": "صفقات خلال اليوم (ساعات) - أرباح متوسطة",
        "timeframes": ["15m", "1h", "4h"],
        "primary_tf": "1h",
        "sl_multiplier": 1.5,
        "tp1_multiplier": 1.0,
        "tp2_multiplier": 2.0,
        "tp3_multiplier": 3.0,
        "rsi_period": 14,
        "rsi_overbought": 70,
        "rsi_oversold": 30,
        "ema_fast": 9,
        "ema_slow": 21,
        "bb_period": 20,
        "bb_std": 2,
        "stoch_k": 14,
        "stoch_d": 3,
        "min_adx": 25,
        "data_period": "30d",
        "data_interval_main": "1h",
    },
    "swing": {
        "name_ar": "سوينج 📈",
        "name_en": "Swing Trading",
        "icon": "📈",
        "description_ar": "صفقات متوسطة المدى (أيام-أسابيع) - أرباح كبيرة",
        "timeframes": ["4h", "1d", "1w"],
        "primary_tf": "1d",
        "sl_multiplier": 2.5,
        "tp1_multiplier": 2.0,
        "tp2_multiplier": 4.0,
        "tp3_multiplier": 6.0,
        "rsi_period": 14,
        "rsi_overbought": 70,
        "rsi_oversold": 30,
        "ema_fast": 9,
        "ema_slow": 21,
        "bb_period": 20,
        "bb_std": 2,
        "stoch_k": 14,
        "stoch_d": 3,
        "min_adx": 25,
        "data_period": "1y",
        "data_interval_main": "1d",
    },
    "long_term": {
        "name_ar": "طويل المدى 🏦",
        "name_en": "Position/Long-Term",
        "icon": "🏦",
        "description_ar": "صفقات طويلة المدى (أسابيع-أشهر) - استثمار",
        "timeframes": ["1d", "1w"],
        "primary_tf": "1w",
        "sl_multiplier": 4.0,
        "tp1_multiplier": 3.0,
        "tp2_multiplier": 6.0,
        "tp3_multiplier": 10.0,
        "rsi_period": 14,
        "rsi_overbought": 70,
        "rsi_oversold": 30,
        "ema_fast": 9,
        "ema_slow": 21,
        "bb_period": 20,
        "bb_std": 2,
        "stoch_k": 14,
        "stoch_d": 3,
        "min_adx": 25,
        "data_period": "2y",
        "data_interval_main": "1wk",
    },
}

# Default trade type
DEFAULT_TRADE_TYPE = "day_trading"

# Chart Settings
CHART_STYLE = "dark_background"
CHART_DPI = 150
CHART_FIGSIZE = (16, 12)
