"""
Forex Signal Bot - Configuration
All settings loaded from environment variables with safe defaults.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────
#  TELEGRAM
# ──────────────────────────────────────────────
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
CHAT_ID: str = os.getenv("CHAT_ID", "")

# ──────────────────────────────────────────────
#  ALLOWED FOREX PAIRS + METADATA
# ──────────────────────────────────────────────
ALLOWED_PAIRS: tuple[str, ...] = (
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "AUDUSD",
    "USDCAD",
    "USDCHF",
)

PAIR_CONFIG: dict = {
    "EURUSD": {"yahoo": "EURUSD=X", "pip": 0.00010, "decimals": 5, "spread_pips": 1.0},
    "GBPUSD": {"yahoo": "GBPUSD=X", "pip": 0.00010, "decimals": 5, "spread_pips": 1.2},
    "USDJPY": {"yahoo": "USDJPY=X", "pip": 0.010,   "decimals": 3, "spread_pips": 1.0},
    "AUDUSD": {"yahoo": "AUDUSD=X", "pip": 0.00010, "decimals": 5, "spread_pips": 1.3},
    "USDCAD": {"yahoo": "USDCAD=X", "pip": 0.00010, "decimals": 5, "spread_pips": 1.5},
    "USDCHF": {"yahoo": "USDCHF=X", "pip": 0.00010, "decimals": 5, "spread_pips": 1.5},
}

# ──────────────────────────────────────────────
#  ANTI-DUPLICATION / RATE LIMITS
# ──────────────────────────────────────────────
MAX_SIGNALS_PER_DAY: int = int(os.getenv("MAX_SIGNALS_PER_DAY", "20"))
PAIR_COOLDOWN_MINUTES: int = int(os.getenv("PAIR_COOLDOWN_MINUTES", "10"))
DUPLICATE_WINDOW_MINUTES: int = int(os.getenv("DUPLICATE_WINDOW_MINUTES", "60"))

# ──────────────────────────────────────────────
#  DATABASE
# ──────────────────────────────────────────────
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "signals.db")

# ──────────────────────────────────────────────
#  MARKET ANALYZER (Swing / Day-Trading)
# ──────────────────────────────────────────────
ANALYSIS_INTERVAL_MINUTES: int = int(os.getenv("ANALYSIS_INTERVAL_MINUTES", "30"))
MIN_SIGNAL_SCORE: float = float(os.getenv("MIN_SIGNAL_SCORE", "6.5"))
ATR_SL_MULTIPLIER: float = float(os.getenv("ATR_SL_MULTIPLIER", "1.5"))

# ──────────────────────────────────────────────
#  SCALPING MODULE
# ──────────────────────────────────────────────
SCALPING_ENABLED: bool = os.getenv("SCALPING_ENABLED", "true").lower() in ("1", "true", "yes")
SCALPING_INTERVAL_MINUTES: int = int(os.getenv("SCALPING_INTERVAL_MINUTES", "5"))
SCALPING_MIN_SCORE: float = float(os.getenv("SCALPING_MIN_SCORE", "7.0"))
SCALPING_ATR_SL_MULT: float = float(os.getenv("SCALPING_ATR_SL_MULT", "0.8"))
SCALPING_TP1_RR: float = float(os.getenv("SCALPING_TP1_RR", "0.8"))
SCALPING_TP2_RR: float = float(os.getenv("SCALPING_TP2_RR", "1.5"))
SCALPING_TP3_RR: float = float(os.getenv("SCALPING_TP3_RR", "2.5"))
SCALPING_MAX_SL_PIPS: float = float(os.getenv("SCALPING_MAX_SL_PIPS", "15"))
SCALPING_MIN_SL_PIPS: float = float(os.getenv("SCALPING_MIN_SL_PIPS", "5"))

# ──────────────────────────────────────────────
#  TRIGGER WATCHER  (event-driven core)
# ──────────────────────────────────────────────
TRIGGER_WATCHER_SECONDS: int = int(os.getenv("TRIGGER_WATCHER_SECONDS", "60"))
TRIGGER_VOLUME_MULT: float = float(os.getenv("TRIGGER_VOLUME_MULT", "2.0"))

# ──────────────────────────────────────────────
#  LOGGING
# ──────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: str = os.getenv("LOG_FILE", "bot.log")
